"""Isolated release Tauri Chat, owned window only. Run once per profile from repository root."""
import argparse
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import platform
import re
import ssl
import subprocess as sp
import sys
import tempfile
import time
from urllib.request import urlopen

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
OLD = ROOT/'spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/desktop/driver'
sys.path.insert(0, str(ROOT/'tests/clients/group'))
from poll_runtime import digest, run, tls

# A new Caddy container exposes the CA before the first localhost leaf.
# Delay only the initial probe as in UI-001. Every handshake must still pass.
probe = tls.wait_for_startup


def wait_for_tls(check, transient, label):
    if label == 'verified TLS Gateway':
        time.sleep(4)
    return probe(check, transient, label)


tls.wait_for_startup = wait_for_tls


@contextmanager
def localhost(chat, listen):
    # Use the same trusted Windows localhost certificate and ephemeral Caddy CA
    # as UI-001. Its Python health assertion was specific to the Go profile.
    with tempfile.TemporaryDirectory(prefix='poll-loop-') as temp:
        ca = Path(temp)/'server-ca.pem'
        ca.write_bytes(chat.compose('exec', '-T', 'tls-'+chat.profile, 'cat',
                                    '/data/caddy/pki/authorities/local/root.crt'))
        assert ca.read_bytes().startswith(b'-----BEGIN CERTIFICATE-----') and b'PRIVATE' not in ca.read_bytes()
        args = ['pwsh', '-NoProfile', '-NonInteractive', '-File', str(OLD/'devhost.ps1'),
                '-Listen', str(listen), '-Port', str(chat.port), '-Authority', str(ca)]
        with sp.Popen(args, stdin=sp.PIPE, stdout=sp.PIPE, creationflags=sp.CREATE_NO_WINDOW) as proc:
            state = proc.stdout.readline().strip().split()
            assert len(state) == 2 and state[0] == b'READY', 'loopback TLS listener'
            try:
                context = ssl.create_default_context(cadata=base64.b64decode(state[1], validate=True))
                with urlopen(f'https://localhost:{listen}/__infra/health', context=context, timeout=8) as res:
                    assert res.status == 200 and res.read().strip() == f'profile={chat.profile} role=gateway'.encode()
                yield
            finally:
                stdout, _ = proc.communicate(input=b'STOP\n', timeout=32)
                assert proc.returncode == 0, proc.returncode
                print(stdout.decode().strip(), flush=True)


def sample(chat, exe, prefs, out, frames):
    app = sp.Popen([str(exe)], cwd=exe.parent, creationflags=sp.CREATE_NO_WINDOW)
    print('Started isolated Chat', chat.profile, app.pid, flush=True)
    ps = ['powershell.exe', '-NoProfile', '-NonInteractive', '-File']
    owner = ['-Owner', str(app.pid), '-Exe', str(exe)]

    def profiles():
        return list(Path(tempfile.gettempdir()).glob(f'im-surface-{app.pid}-*'))

    def settle(count):
        end = time.monotonic()+15
        while len(profiles()) != count and time.monotonic() < end:
            time.sleep(.2)
        paths = profiles()
        assert len(paths) == count, 'guest directory count'
        return [p.name for p in paths]

    def extra(action, value=None):
        args = ps+[str(HERE/'poll_controls.ps1')]+owner+['-Action', action]
        if value is not None:
            args.extend(['-Value', value])
        data = sp.check_output(args, creationflags=sp.CREATE_NO_WINDOW, timeout=30)
        if action == 'read':
            return json.loads(data.decode('utf-8-sig'))

    def command(action, **kw):
        ctl.stdin.write((json.dumps(dict(action=action, **kw))+'\n').encode())
        ctl.stdin.flush()
        line = ctl.stdout.readline()
        if not line:
            raise RuntimeError('Window controller failed in '+action)
        response = json.loads(line)
        assert response.pop('ok') is True
        return response

    def wait(name, kind='Text'):
        command('until', name=name, type=kind)

    def press(name, index=0):
        command('press', name=name, index=index)
        time.sleep(.36)

    def send(text):
        extra('send', text)
        press('Send ↑')
        wait(text)

    fallback = '午餐 · 米饭 / 面条'
    denied = 'Interactive view unavailable. Original text retained.'
    counted = 'Your vote was counted'
    renderer = chat.packages['poll']['rendererHash']

    def inspect():
        press('Message details', 4)
        wait('Message poll')
        wait(renderer)
        wait('Custom')

    def capture(label, state, guest=None, *, details=False):
        wait(state, 'Button' if state == 'Follow group' else 'Text')
        if guest:
            wait(guest)
        if details:
            wait(renderer)
            wait(fallback)
        dirs = settle(int(bool(guest)))
        observation = extra('read')
        shot = command('capture', name=state, label=label, fast=False)
        assert shot['guest'] == len(dirs)
        labels = observation['labels']
        rev = 1 if guest == 'Poll' else chat.revision
        if state != 'Follow group':
            assert 'Revision '+str(rev) in ' '.join(labels), labels
        if details:
            assert observation['rows'] == 5 and renderer in labels and fallback in labels and '1.0.0' in labels
        if guest == 'Poll':
            options = observation['options']
            assert len(options) == 2 and '面条' in options[1]['name'], options
            assert all(opt['enabled'] == (state != counted) for opt in options)
            assert observation['confirm'] == int(label == '10-selected')
            if state == counted:
                assert options[1]['name'].endswith('1 vote')
        else:
            assert not observation['options'] and not observation['confirm']
        path = out/(label+'.png')
        frame = dict(file=path.name, sha256=digest(path.read_bytes()), state=state, view=guest,
                     step=chat.records[-1]['step'] if chat.records else None, groupRevision=chat.revision,
                     guestDirectories=dirs, appearance=json.loads(prefs.read_bytes()) if prefs.exists()
                     else ['cold', 16, 1], language='en', observation=observation, window=shot)
        frames.append(frame)
        print('Captured', label, frame['appearance'], observation['rows'], flush=True)

    def theme(label, theme, font, density):
        if theme == 'warm' and json.loads(prefs.read_bytes())[0] == 'cold':
            press('Cold AI')
        press('Settings')
        settle(0)
        command('sliders', values=[font, density])
        assert json.loads(prefs.read_bytes()) == [theme, font, density]
        press('Chat')
        wait('Echo')
        inspect()
        capture(label, counted, 'Poll', details=True)

    try:
        with sp.Popen(ps+[str(OLD/'desktop_window.ps1')]+owner+['-Folder', str(out)],
                      stdin=sp.PIPE, stdout=sp.PIPE, creationflags=sp.CREATE_NO_WINDOW) as ctl:
            assert ctl.stdout.readline().strip() == b'READY'
            account = chat.accounts['A']
            command('login', username=account['username'], password=account['password'])
            wait('Online')
            wait('Rowan')
            press('Chat')
            command('group', name=chat.group[:8])
            capture('01-empty', 'Inactive')
            chat.action('declarative')
            wait('Morning walk')
            capture('02-declarative', 'Declarative')
            chat.action('custom')
            capture('03-custom', 'Custom', 'Trail journal')
            press('Default view')
            capture('04-default', 'Follow group')
            press('Follow group')
            wait('Trail journal')
            chat.action('revoke')
            capture('05-revoked', 'Inactive')
            chat.action('restore')
            wait('Trail journal')
            send('Morning walk.')
            wait('Message details', 'Button')
            capture('06-restored', 'Custom', 'Trail journal')
            chat.action('echo')
            wait('Echo')
            send('/echo Hello')
            capture('07-echo', 'Echo: Hello', 'Echo')
            chat.action('poll')
            send('/poll 午餐')
            capture('08-fallback', fallback, 'Echo')
            inspect()
            capture('09-poll', 'Choose one option', 'Poll', details=True)
            extra('choose', '面条')
            wait('Confirm vote', 'Button')
            chat.action('selected')
            capture('10-selected', 'Message poll', 'Poll', details=True)
            press('Confirm vote')
            if chat.damage_receipt:
                capture('10b-unconfirmed', 'Vote unconfirmed', 'Echo', details=True)
                assert 'Vote unconfirmed' in frames[-1]['observation']['labels']
                assert frames[-1]['observation']['retry'] == 0
                assert frames[-1]['guestDirectories'] != frames[-2]['guestDirectories']
                chat.action('counted')
                press('Message details', 4)
                inspect()
            else:
                wait(counted)
                chat.action('counted')
            capture('11-counted', counted, 'Poll', details=True)
            chat.action('withdraw')
            capture('12-withdrawn', denied, 'Echo', details=True)
            chat.action('restoreVote')
            press('Message details', 4)
            inspect()
            capture('13-vote-restored', counted, 'Poll', details=True)
            theme('14-cold-min', 'cold', 14, .8)
            theme('15-warm-max', 'warm', 22, 1.2)
            theme('16-warm', 'warm', 16, 1)
            chat.action('upgrade')
            capture('17-upgraded', denied, 'Echo', details=True)
            press('Settings')
            settle(0)
            press('Sign out')
            wait('Username', 'Edit')
            ctl.stdin.close()
            assert ctl.wait(timeout=25) == 0
    finally:
        assert app.wait(timeout=35) == 0, 'Tauri process failed'
        settle(0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('profile', choices=('go', 'java'))
    parser.add_argument('build', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--damage-receipt', action='store_true')
    args = parser.parse_args()
    profile, build, out = args.profile, args.build.resolve(), args.out.resolve()
    assert ROOT != out and ROOT not in out.parents
    assert not {'WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS', 'WEBVIEW2_USER_DATA_FOLDER'} & os.environ.keys()
    spec = json.loads((build/'build.json').read_bytes())
    exe = build/'im-client-storage.exe'
    name, port = spec['identifier'], spec['port']
    assert re.fullmatch(r'im\.platform\.chatqa[0-9a-f]{12}', name)
    assert json.loads((build/'profile.json').read_bytes())['identifier'] == name
    assert 1024 < port < 65536 and port != 8443
    prefs = Path(os.environ['APPDATA'])/name/'appearance.json'
    for folder in ('APPDATA', 'LOCALAPPDATA'):
        assert not (Path(os.environ[folder])/name).exists(), 'use a fresh isolated profile'
    source = sp.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()

    def clean():
        assert not sp.check_output(['git', 'status', '--porcelain'])
        assert source == sp.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
        sp.run(['git', 'diff', '--exit-code', spec['candidate'], '--', 'clients/desktop', 'clients/shared'],
               check=True)
        assert digest(exe.read_bytes()) == spec['sha256']
        slot = f'https://localhost:{port}/current.im.platform.desktop'
        listed = sp.check_output(['cmdkey.exe', '/list:'+slot], creationflags=sp.CREATE_NO_WINDOW)
        assert listed.strip().endswith((b'* NONE *', '* 无 *'.encode('gbk'), '* 无 *'.encode()))

    frames = []

    def observe(chat):
        with localhost(chat, port):
            sample(chat, exe, prefs, out, frames)

    clean()
    out.mkdir(exist_ok=False)
    try:
        summary = run(profile, observe, damage_receipt=args.damage_receipt)
    finally:
        clean()
    assert summary['source'] == source and len(frames) == (18 if args.damage_receipt else 17)
    for f in frames:
        assert digest((out/f['file']).read_bytes()) == f['sha256']
    summary.update(build=spec, platform=platform.platform(), python=platform.python_version(),
                   captures=frames, released=True)
    with (out/'verified.json').open('x', encoding='utf8', newline='\n') as receipt:
        json.dump(summary, receipt, indent=2, ensure_ascii=False)
        receipt.write('\n')
    print('PASS Windows Chat', profile, len(frames), 'frames', flush=True)


if __name__ == '__main__':
    main()
