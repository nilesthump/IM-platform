"""Real Chat, one disposable API 37 emulator and one isolated backend per run."""
import argparse
import base64
import json
import platform
import re
import secrets
import subprocess as sp
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import serialization

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT/'spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/mobile/driver'))
sys.path.insert(0, str(ROOT/'tests/clients/group'))
import mobile_capture_cause as device
import poll_runtime as qa


def save(path, data):
    with path.open('x', encoding='utf8', newline='\n') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write('\n')


def exercise(chat, source, run, dev, sh):
    ca = chat.compose('exec', '-T', 'tls-'+chat.profile, 'cat',
                      '/data/caddy/pki/authorities/local/intermediate.crt')
    cert = x509.load_pem_x509_certificate(ca)
    assert cert.extensions.get_extension_for_class(x509.BasicConstraints).value.path_length == 0
    der = cert.public_bytes(serialization.Encoding.DER)
    ready = int(time.time()) + 1
    end = time.monotonic() + 120
    while int(sh('date', '+%s')) < ready:
        assert time.monotonic() < end, 'AVD clock did not reach TLS start'
        time.sleep(1.5)

    def send(path, data):
        assert re.fullmatch('[a-zA-Z.]+', path)
        sh("run-as im.platform.client sh -c 'mkdir -p files && test ! -e files/"+path+
           " && cat > files/incoming && mv files/incoming files/"+path+"'", stdin=data)

    def read(name):
        return sh("run-as im.platform.client sh -c 'if test -f files/"+name+"; then cat files/"+name+"; fi'")

    runid = 'c'+secrets.token_hex(8)
    assert not run(*dev, 'reverse', '--list')
    run(*dev, 'reverse', '--no-rebind', 'tcp:8443', f'tcp:{chat.port}')
    try:
        assert 'tcp:8443 tcp:'+str(chat.port) in run(*dev, 'reverse', '--list')
        private = dict(A=chat.accounts['A'], conversationId=chat.group, packages=chat.packages,
                       damageReceipt=chat.damage_receipt,
                       caDer=base64.b64encode(der).decode(), caSha256=qa.digest(der))
        send('surface.json', json.dumps(private).encode())
        step = 'start'
        with ThreadPoolExecutor(max_workers=1) as pool:
            task = pool.submit(sh, 'am', 'instrument', '-w', '-e', 'mode', 'fix', '-e', 'runId', runid,
                               '-e', 'sourceSHA', source, device.RUNNER, timeout=540)
            try:
                for step in qa.STEPS:
                    end = time.monotonic()+115
                    while not task.done() and time.monotonic() < end:
                        request = read(step+'.request')
                        if request:
                            assert request == runid
                            chat.action(step)
                            send(step+'.ready', runid.encode())
                            device.note('Served', step, chat.revision)
                            break
                        time.sleep(.22)
                    else:
                        raise RuntimeError('No request for '+step)
                step = 'finish'
                report = task.result()
                assert 'INSTRUMENTATION_RESULT: result=PASS' in report and 'INSTRUMENTATION_CODE: -1' in report
                assert 'INSTRUMENTATION_RESULT: ed25519=verified' in report and not read('surface.json')
            except BaseException:
                # Collect only public instance totals and assertion locations before teardown.
                outcomes = chat.sql(f"""SELECT plugin_id, version, outcome, count(*) FROM wasm_execution_results
                                        WHERE {chat.scope} GROUP BY 1,2,3 ORDER BY 1,2,3""")
                device.record.update(steps=chat.records, waitingFor=step, outcomes=outcomes.splitlines())
                if step == 'selected':
                    device.record['atSelection'] = qa.fixtures.counts(chat.sql, chat.group, chat.samples)
                if task.done():
                    result = task.result()
                    device.record['locations'] = re.findall(r'SurfaceRuntimeInstrumentation.kt:[0-9]+', result)
                    device.note('Locations', device.record['locations'], 'outcomes', outcomes)
                    for line in result.splitlines():
                        if re.match(r'^INSTRUMENTATION_RESULT: failure=java\.lang\.IllegalStateException: '
                                    r'(Timed out at|Control not visible|Check failed|Required value)', line):
                            device.note(line[:250])
                raise
            finally:
                path = '/sdcard/Android/data/im.platform.client/files/surface-runtime/'+runid
                if sh('if test -d '+path+'; then echo exists; fi') == 'exists':
                    run(*dev, 'pull', path, str(device.out/'captures'), timeout=60)
    finally:
        run(*dev, 'reverse', '--remove', 'tcp:8443')
        assert not run(*dev, 'reverse', '--list')


def verify(out, summary, damage_receipt):
    manifest = json.loads((out/'captures/manifest.json').read_bytes())
    assert manifest['sourceSHA'] == summary['source'] and manifest['task'] == summary['task']
    assert manifest['api'] == 37 and manifest['trustRestored'] and manifest['webView']
    assert [t['control'] for t in manifest['touches']] == ['面条', 'Confirm vote']
    frames = manifest['screenshots']
    expected = [f'{n:02}' for n in (*range(1, 13), 12, *range(13, 18), 17)]
    fault = summary['observer'].get('receiptFault')
    if damage_receipt:
        expected.insert(10, '10b')
        assert fault['group'] == summary['group'] and fault['method'] == 'POST'
        assert fault['upstreamStatus'] == 200 and fault['body'] == '{}'
        assert summary['observer']['vote'] == dict(outcomes=['accepted'], counts=[0, 1], observerVote='NONE')
    else:
        assert fault is None
    assert [f['path'].split('-', 1)[0] for f in frames] == expected
    assert len(list((out/'captures').glob('*.png'))) == len(frames)
    for f in frames:
        assert f['sha256'] == qa.digest((out/'captures'/f['path']).read_bytes())
        assert f['conversationId'] == summary['group'] and (f['width'], f['height']) == (480, 800)
        i = int(f['path'][:2])
        if i >= 9:
            assert f['message'] == summary['message'] and f['originalVersion'] == '1.0.0'
            assert f['renderer'] == summary['packages']['poll']['rendererHash']
            if f['path'].startswith('10b-'):
                assert f['path'] == '10b-unconfirmed.png' and f['history'] == 'plugin'
                assert damage_receipt and f['touches'] == 2 and f['awaitingVote'] is True
                assert f['pollFailure'] == 'schema' and 'ownVote' not in f and 'counts' not in f
                assert f['slot'] == 'conversation_surface' and f['revision'] == 3
                assert f['packageHash'] == summary['packages']['echo']['packageHash']
                continue
            assert f['touches'] == min(i-9, 2)
            if i in (12, 17):
                assert f['pollFailure'] == 'poll HTTP 403' and f['packageHash'] == summary['packages']['echo']['packageHash']
            else:
                assert f['slot'] == 'message_renderer' and f['counts'] == [0, int(i >= 11)]
                assert f['ownVote'] == ('COUNTED' if i >= 11 else 'NONE')
    return qa.digest((out/'captures/manifest.json').read_bytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('profile', choices=('go', 'java'))
    parser.add_argument('build', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--damage-receipt', action='store_true')
    args = parser.parse_args()
    profile, build, out = args.profile, args.build.resolve(), args.out.resolve()
    assert ROOT != out and ROOT not in out.parents
    spec = json.loads((build/'build.json').read_bytes())
    source = sp.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()

    def clean():
        assert not sp.check_output(['git', 'status', '--porcelain'])
        assert source == sp.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
        sp.run(['git', 'diff', '--exit-code', spec['candidate'], '--', 'clients/mobile'], check=True)

    clean()
    out.mkdir()
    device.out = out
    device.record = dict(source=source, build=spec, platform=platform.platform(),
                         python=platform.python_version())
    start = time.monotonic()
    try:
        with device.device() as (run, dev, sh):
            # The reusable AVD helper calls its hardware description "profile".
            # Keep the backend requested by the shared Chat runner unambiguous.
            device.record['deviceProfile'] = device.record.pop('profile')
            device.record['bootWebView'] = device.record.pop('webview')
            for label, package, apk in (('app', device.APP_ID, 'debug/app-debug.apk'),
                                        ('test', device.APP_ID+'.test', 'androidTest/debug/app-debug-androidTest.apk')):
                file = build/'apk'/apk
                assert qa.digest(file.read_bytes()) == spec[label+'Sha256']
                assert 'Success' in run(*dev, 'install', '--no-streaming', '-t', file, timeout=110)
                installed = sh('pm', 'path', package)
                assert installed.startswith('package:/data/app/') and '\n' not in installed
                data = run(*dev, 'exec-out', 'cat', installed[8:], binary=True, timeout=60)
                assert data == file.read_bytes()
            assert device.RUNNER in sh('pm list instrumentation')
            device.note('Installed and verified both APKs, starting', profile)
            summary = qa.run(profile, lambda chat: exercise(chat, source, run, dev, sh),
                             damage_receipt=args.damage_receipt)
            assert summary['source'] == source
        assert device.record['preInstallCrashProcesses'] == device.record['crashProcesses']
        assert not any(device.APP_ID in p or 'webview' in p for p in device.record['crashProcesses'])
        clean()
        summary.update(device.record, manifestSha256=verify(out, summary, args.damage_receipt), released=True,
                       seconds=round(time.monotonic()-start, 3))
        assert summary['profile'] == profile
        save(out/'verified.json', summary)
    except BaseException as exc:
        images = {p.relative_to(out).as_posix(): qa.digest(p.read_bytes()) for p in sorted(out.rglob('*.png'))}
        save(out/'failure.json', dict(device.record, backend=profile, screenshots=images, failure=type(exc).__name__,
                                      seconds=round(time.monotonic()-start, 3)))
        raise
    device.note('PASS Android Chat', profile, '20 frames' if args.damage_receipt else '19 frames')


if __name__ == '__main__':
    main()
