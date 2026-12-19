"""Real Windows executable, native UI Automation, owner-only PrintWindow."""
import json, os, platform, re, subprocess as sp, sys, tempfile, time
from pathlib import Path
from desktop_tls import local_https, qa, HERE

# A fresh Caddy instance generates its leaf certificate after the public root.
# Do not turn handshake failures into successful probes or skip any TLS check.
original_wait=qa.tls.wait_for_startup
def wait_ready(probe,retryable,label):
    if label=='verified TLS Gateway':
        time.sleep(4)
    return original_wait(probe,retryable,label)
qa.tls.wait_for_startup=wait_ready

build=Path(sys.argv[1]).resolve()
exe=build/'im-client-storage.exe'
profile=json.loads((build/'build.json').read_bytes())
out=Path(sys.argv[2]).resolve()
out.mkdir(exist_ok=False)
assert qa.digest(exe.read_bytes())==profile['sha256']
assert re.fullmatch('im.platform.chatqa[0-9a-f]{12}',profile['identifier'])
assert profile['port']!=8443 and 1024<profile['port']<65536
assert qa.ROOT not in out.parents and 'WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS' not in os.environ
assert 'WEBVIEW2_USER_DATA_FOLDER' not in os.environ
sp.run(['git','diff','--exit-code',profile['candidate'],'--','clients/desktop','clients/shared'],check=True)
appdata=Path(os.environ['APPDATA'])/profile['identifier']
assert json.loads((build/'profile.json').read_bytes())['identifier']==profile['identifier']
# Only re-use this package's private profile after a signed-out diagnostic run.
slot='https://localhost:'+str(profile['port'])+'/current.im.platform.desktop'
listed=sp.check_output(['cmdkey.exe','/list:'+slot],creationflags=sp.CREATE_NO_WINDOW)
assert listed.strip().endswith((b'* NONE *','* 无 *'.encode('gbk'),'* 无 *'.encode())),'the isolated test slot is occupied'
if appdata.exists():
    assert not appdata.is_symlink() and not appdata.is_junction()
    if (appdata/'appearance.json').exists():
        assert json.loads((appdata/'appearance.json').read_bytes())[0] in ('cold','warm')
log=dict(task='LOOP1-PLUGIN-UI-001',platform=platform.platform(),build=profile,captures={})
def note(*args):print(*args,flush=True)

def scenario(chat):
    profiles=lambda: list(Path(tempfile.gettempdir()).glob(f'im-surface-{app.pid}-*'))
    with local_https(chat,profile['port']):
        app=sp.Popen([str(exe)],cwd=build,creationflags=sp.CREATE_NO_WINDOW)
        log.update(pid=app.pid,group=chat.group,history=chat.history,
                   packages={k:v['receipt'] for k,v in chat.packs.items()})
        note('Started dedicated Chat test app',app.pid,profile['identifier'])
        def cmd(action,**kw):
            ctl.stdin.write((json.dumps(dict(action=action,**kw))+'\n').encode())
            ctl.stdin.flush()
            response=ctl.stdout.readline()
            if not response:
                raise RuntimeError(f'UI Automation failed in {action}')
            result=json.loads(response)
            assert result.pop('ok') is True
            return result
        def press(name,index=0):
            cmd('press',name=name,index=index)
            time.sleep(.34)
        def wait(name,kind='Text'):
            cmd('until',name=name,type=kind)
        def sign_in(actor):
            user=chat.accounts[actor]
            cmd('login',username=user['username'],password=user['password'])
            wait('Online')
            wait('Rowan' if actor=='A' else 'Jamie')
            press('Chat')
            if actor=='A' and (appdata/'appearance.json').exists():
                wait('Online')
                if json.loads((appdata/'appearance.json').read_bytes())[0]=='warm':
                    press('Warm Creative')
                press('Settings')
                cmd('sliders',values=[16,1.0])
                assert json.loads((appdata/'appearance.json').read_bytes())==['cold',16,1]
                press('Chat')
            cmd('group',name=chat.group[:8])
            wait('See you by the river.')
        def sign_out():
            press('Settings')
            press('Sign out')
            wait('Username','Edit')
        def clean():
            end=time.monotonic()+13
            while profiles() and time.monotonic()<end:
                time.sleep(.2)
            assert not profiles(),'guest profile remained'
        def capture(label,state,fast=False):
            result=cmd('capture',name=state,label=label,fast=fast)
            path=out/(label+'.png')
            shot=dict(state=state,revision=chat.revision,sha256=qa.digest(path.read_bytes()),**result)
            if not fast:
                assert shot['guest']==int(state=='Custom'),shot
                rows=' '.join(result['labels'])
                assert 'See you by the river.' in rows and 'Field notes' in rows,shot
                if state=='Custom':
                    assert 'Trail journal' in rows,shot
                    end=time.monotonic()+12
                    while len(profiles())>1 and time.monotonic()<end:
                        time.sleep(.2)
                    assert len(profiles())==1,profiles()
                    shot['profile']=profiles()[0].name
                else:
                    clean()
                if state=='Declarative':assert 'Morning walk' in rows
                if state=='Could not load':assert 'renderer' in rows
                if state!='Paused':assert f'Revision {chat.revision}' in rows,shot
                if state=='Renderer reference':assert chat.packs['reject']['receipt']['pluginId'] in rows
            shot['appearance']=json.loads((appdata/'appearance.json').read_bytes()) if (appdata/'appearance.json').exists() else ['cold',16,1]
            log['captures'][path.name]=shot
            note(label,state,chat.revision,result['guest'],result.get('labels',[]))
        try:
            proc=['powershell.exe','-NoProfile','-NonInteractive','-File',
                  str(HERE/'desktop_window.ps1'),'-Owner',str(app.pid),'-Exe',str(exe),'-Folder',str(out)]
            with sp.Popen(proc,stdin=sp.PIPE,stdout=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW) as ctl:
                assert ctl.stdout.readline().strip()==b'READY'
                sign_in('A')
                capture('01-empty','Inactive')
                press('Message details')
                capture('02-history','Renderer reference')
                press('Message details')
                press('Message details',1)
                capture('03-text','Text message')
                press('Message details',1)
                chat.action('declarative')
                capture('04-declarative','Declarative')
                chat.action('custom')
                capture('05-loading','Loading…',True)
                capture('06-custom','Custom')
                press('Default view')
                capture('07-default','Follow group')
                row_sql=("SELECT session_id,session_epoch,extract(epoch from updated_at) FROM sessions WHERE user_id='"+
                         chat.actor+"' AND client_type='DESKTOP' AND status='ACTIVE'")
                old=chat.sql(row_sql).split('|')
                assert len(old)==3
                press('Settings')
                press('Refresh session')
                deadline=time.monotonic()+18
                while True:
                    latest=chat.sql(row_sql).split('|')
                    assert latest[:2]==old[:2] and len(latest)==3
                    if float(latest[2])>float(old[2]):break
                    if time.monotonic()>=deadline:raise TimeoutError('Session did not refresh')
                    time.sleep(.25)
                wait('Online')
                wait('Rowan')
                press('Chat')
                cmd('group',name=chat.group[:8])
                wait('See you by the river.')
                capture('07-refresh','Follow group')
                log['sameSessionRefresh']=True
                press('Follow group')
                capture('08-follow','Custom')
                chat.action('revoke')
                capture('09-revoked','Inactive')
                chat.action('restore')
                capture('10-restored','Custom')
                press('Settings')
                clean()
                press('Go offline')
                press('Chat')
                capture('11-offline','Paused')
                press('Reconnect')
                capture('12-reconnected','Custom')
                press('Cold AI')
                press('Settings')
                clean()
                cmd('sliders',values=[22,1.2])
                assert json.loads((appdata/'appearance.json').read_bytes())==['warm',22,1.2]
                press('Chat')
                capture('13-warm-large','Custom')
                chat.action('reject')
                capture('14-rejected','Could not load')
                press('Settings')
                clean()
                cmd('sliders',values=[14,.8])
                assert json.loads((appdata/'appearance.json').read_bytes())==['warm',14,.8]
                press('Chat')
                chat.action('customAgain')
                capture('15-compact','Custom')
                sign_out()
                clean()
                sign_in('B')
                capture('16-no-access','Inactive')
                sign_out()
                clean()
                ctl.stdin.close()
                assert ctl.wait(timeout=25)==0
                log['steps']=chat.records
        finally:
            note('Waiting for test application exit',app.pid)
            assert app.wait(timeout=30)==0,'Desktop process failed'
            clean()
        assert sp.check_output(['cmdkey.exe','/list:'+slot],creationflags=sp.CREATE_NO_WINDOW).strip().endswith((b'* NONE *','* 无 *'.encode('gbk'),'* 无 *'.encode()))
        log['released']=True

qa.run(scenario)
with (out/'verified.json').open('x',encoding='utf8') as f:json.dump(log,f,indent=2,ensure_ascii=False)
note('PASS Desktop Chat and guest teardown',len(log['captures']))
