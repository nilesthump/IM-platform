"""Exercise the real Chat runner in a fresh API 37 virtual device."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess as sp
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from contextlib import contextmanager
sys.path.insert(0,str(Path.cwd()/'tests/clients/group'))
import surface_runtime as qa

# A fresh Caddy instance generates its leaf certificate after the public root.
# Do not turn handshake failures into successful probes or skip any TLS check.
original_wait=qa.tls.wait_for_startup
def wait_ready(probe,retryable,label):
    if label=='verified TLS Gateway':
        time.sleep(4)
    return original_wait(probe,retryable,label)
qa.tls.wait_for_startup=wait_ready

BASE=Path(__file__).resolve().parent
SDK=Path("H:/Android")
ROOT=Path.cwd()
PORT=5596
ADBPORT=5189
SERIAL=f"emulator-{PORT}"
APP_ID="im.platform.client"
RUNNER=APP_ID+".test/"+APP_ID+".plugin.SurfaceRuntimeInstrumentation"

def note(*args):
    text=" ".join(map(str,args)).strip()
    print(text,flush=True)
    with (out/'events.log').open('a',encoding='utf8') as f:
        print(text,file=f)

@contextmanager
def device():
    for port in (PORT,PORT+1,ADBPORT):
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            s.bind(('127.0.0.1',port))
    with tempfile.TemporaryDirectory(dir=out.parent,prefix='mob') as d:
        root=Path(d)
        for sub in ['a','u','t']:(root/sub).mkdir()
        env=dict(os.environ,ANDROID_AVD_HOME=str(root/'a'),ANDROID_USER_HOME=str(root/'u'),
                 ANDROID_EMULATOR_HOME=str(root/'u'),ANDROID_SDK_ROOT=str(SDK),ANDROID_HOME=str(SDK),
                 JAVA_HOME='H:/jdk-25.0.2',ANDROID_ADB_SERVER_PORT=str(ADBPORT),
                 TEMP=str(root/'t'),TMP=str(root/'t'))
        adb=[SDK/'platform-tools/adb.exe','-P',str(ADBPORT)]
        dev=adb+['-s',SERIAL]
        def run(*cmd,boot_probe=False,timeout=40,stdin=None,binary=False):
            result=sp.run(cmd,cwd=root,env=env,input=stdin,capture_output=True,timeout=timeout,
                          creationflags=sp.CREATE_NO_WINDOW)
            # Services can still be absent during the bounded boot polls.
            # Never infer readiness from partial output of a failed probe.
            if boot_probe and result.returncode==1:
                note('Boot probe not ready',cmd[-1],result.returncode)
                return None
            result.check_returncode()
            if binary:return result.stdout
            return result.stdout.decode(errors='strict').replace('\r','').strip()
        def sh(*cmd,**kw):return run(*dev,'shell',*cmd,**kw)
        name='Chat37'+secrets.token_hex(3)
        run(SDK/'cmdline-tools/latest/bin/avdmanager.bat','create','avd','-n',name,
            '-k','system-images;android-37.0;google_apis_playstore_ps16k;x86_64','-d','pixel_5',stdin=b'no\n')
        conf=root/'a'/f'{name}.avd/config.ini'
        s=conf.read_text()
        for key,val in [('hw.lcd.width','480'),('hw.lcd.height','800'),('hw.lcd.density','213'),
                        ('hw.camera.front','none'),('hw.camera.back','none'),('showDeviceFrame','no'),
                        ('skin.name','480x800'),('skin.path','_no_skin')]:
            s=re.sub('(?m)^'+re.escape(key)+r'\s*=.*\n?', '',s).rstrip()+f'\n{key}={val}\n'
        conf.write_text(s)
        cmd=[SDK/'emulator/emulator.exe','-avd',name,'-port',str(PORT),'-no-snapshot','-no-window',
             '-no-audio','-no-boot-anim','-no-metrics','-memory','3072','-cores','4','-gpu','swiftshader',
             '-feature','-Vulkan']
        note('starting',*cmd)
        run(*adb,'start-server')
        try:
            with (out/'emulator.log').open('wb') as log:
                import ctypes
                ctypes.windll.kernel32.SetErrorMode(0x0001|0x8000)
                proc=sp.Popen(cmd,env=env,cwd=SDK,creationflags=sp.CREATE_NO_WINDOW,stdout=log,stderr=sp.STDOUT)
                owned=False
                try:
                    nav=False
                    for i in range(145):
                        if proc.poll() is not None:raise RuntimeError(f'emulator exited {proc.returncode}')
                        if f'{SERIAL}\tdevice' in run(*adb,'devices'):
                            if not owned:
                                assert name in run(*dev,'emu','avd','name').splitlines()
                                owned=True
                            line=sh('service check overlay; getprop sys.boot_completed; pidof surfaceflinger',boot_probe=True)
                            if not nav and line and 'overlay: found' in line:
                                res=sh('cmd overlay enable-exclusive --category --user 0 com.android.internal.systemui.navbar.threebutton',boot_probe=True)
                                nav=res is not None and (not res or 'Success' in res)
                            if line and '1' in line.splitlines() and nav:
                                break
                        time.sleep(1.5)
                    else:
                        raise RuntimeError('temporary device did not boot')
                    assert name in run(*dev,'emu','avd','name').splitlines()
                    assert sh('getprop ro.build.version.sdk')=='37'
                    record['profile']=sh('getprop ro.build.fingerprint; getprop ro.build.version.sdk; wm size; wm density; cmd overlay list --user 0 | grep navbar')
                    record['webview']=sh('dumpsys webviewupdate | grep -i "Current WebView package"')
                    note('Device',record['profile'],record['webview'])
                    # sys.boot_completed can precede the end of package service restarts.
                    deadline=time.monotonic()+650
                    while True:
                        pids=sh('pidof surfaceflinger; pidof system_server',boot_probe=True)
                        current=sh('dumpsys webviewupdate | grep -i "Current WebView package"',boot_probe=True)
                        if pids and len(pids.splitlines())==2 and current and '(com.google.android.webview,' in current:
                            note('Checking device stability before install',pids.splitlines())
                            for _ in range(8):
                                time.sleep(5)
                                if sh('pidof surfaceflinger; pidof system_server',boot_probe=True)!=pids:
                                    break
                            else:
                                break  # Every stability sample matched.
                        if time.monotonic()>=deadline:
                            raise RuntimeError('WebView and system services unavailable')
                        time.sleep(2)
                    note('WebView and system processes ready',current)
                    before=sh('pidof surfaceflinger; pidof system_server')
                    note('Pre-install PIDs',before.splitlines())
                    prior_crash=run(*dev,'logcat','-b','crash','-d','-t','1200',timeout=10)
                    pre=[a or b for a,b in re.findall(r'Process: ([A-Za-z0-9._:/-]+)|>>> ([A-Za-z0-9._:/-]+) <<<',prior_crash)]
                    record['preInstallCrashProcesses']=pre
                    note('Pre-install crash buffer processes',pre)
                    yield run,dev,sh
                    after=sh('pidof surfaceflinger; pidof system_server')
                    note('Final PIDs',after.splitlines())
                    assert before==after and len(before.splitlines())==2
                    record['stablePids']=before.splitlines()
                finally:
                    if proc.poll() is None:
                        try:
                            if owned:
                                assert name in run(*dev,'emu','avd','name',timeout=10).splitlines()
                                try:
                                    crash=run(*dev,'logcat','-b','crash','-d','-t','1200',timeout=10)
                                    note('system crash record present', 'Fatal signal' in crash or 'FATAL EXCEPTION' in crash)
                                    # Boot can report crashes in preinstalled system packages.
                                    # Preserve process names only and fail on app/renderer crashes.
                                    record['crashProcesses']=re.findall(r'Process: ([A-Za-z0-9._:/-]+)|>>> ([A-Za-z0-9._:/-]+) <<<',crash)
                                    record['crashProcesses']=[a or b for a,b in record['crashProcesses']]
                                    note('Crash buffer processes',record['crashProcesses'])
                                    if APP_ID in record['crashProcesses'] or 'system_server' in record['crashProcesses']:
                                        # Only exception class and code locations, no messages, arguments or user content.
                                        process=APP_ID if APP_ID in record['crashProcesses'] else 'system_server'
                                        trace=crash.rsplit('Process: '+process,1)[-1]
                                        lines=re.findall(r'(?:[a-zA-Z0-9_$.]+(?:Error|Exception)\b|at [a-zA-Z0-9_$.]+\([a-zA-Z0-9_$. :\-]+\))',trace)
                                        note('Crash locations',process,lines[:48])
                                        # Restrict diagnostics to platform crash classes and symbols.
                                        syms=[]
                                        for line in crash.splitlines():
                                            if 'system_server' in line and '>>>' in line:
                                                syms.append('native system_server')
                                            elif 'Process: system_server' in line:
                                                syms.append('java system_server')
                                            elif 'FATAL EXCEPTION' in line:
                                                syms.append('FATAL EXCEPTION')
                                            elif ' signal ' in line:
                                                syms.extend(re.findall(r'signal [0-9]+ \([A-Z]+\)',line))
                                            elif '#0' in line or 'pc ' in line:
                                                syms.extend(re.findall(r'lib[a-zA-Z0-9_.-]+[.]so|[a-zA-Z0-9_.:]+::[a-zA-Z0-9_]+|[a-zA-Z0-9_$.]+[.][a-zA-Z0-9_$.]+[+]\d+',line))
                                            elif 'AndroidRuntime' in line:
                                                syms.extend(re.findall(r'[a-zA-Z0-9_$.]+(?:Error|Exception)\b|at [a-zA-Z0-9_$.]+\([a-zA-Z0-9_$. :\-]+\)',line))
                                        note('Sanitized symbols',syms[-140:])
                                finally:
                                    run(*dev,'emu','kill',timeout=10)
                        finally:
                            proc.wait(timeout=65)
                            time.sleep(8)
        finally:
            run(*adb,'kill-server')
            time.sleep(2)
        note('Closed owned AVD and private ADB server')

def exercise(chat,run,dev,sh):
    assert not run(*dev,'reverse','--list')
    def connect():
        run(*dev,'reverse','--no-rebind','tcp:8443',f'tcp:{chat.port}')
        assert 'tcp:8443 tcp:'+str(chat.port) in run(*dev,'reverse','--list')
    def disconnect():
        assert 'tcp:8443 tcp:'+str(chat.port) in run(*dev,'reverse','--list')
        run(*dev,'reverse','--remove','tcp:8443')
        assert not run(*dev,'reverse','--list')
    ca=chat.compose('exec','-T','tls-go','cat','/data/caddy/pki/authorities/local/intermediate.crt')
    cert=x509.load_pem_x509_certificate(ca)
    assert cert.extensions.get_extension_for_class(x509.BasicConstraints).value.path_length==0
    der=cert.public_bytes(serialization.Encoding.DER)
    # The AVD wall clock can lag during cold boot. Wait for its actual time
    # to enter the fresh certificate chain's validity window without changing it.
    ready=int(time.time())+1
    start=time.monotonic()
    while int(sh('date','+%s'))<ready:
        if time.monotonic()-start>120:raise RuntimeError('AVD clock did not reach TLS start')
        time.sleep(1.5)
    note('Pre-instrumentation PIDs',sh('pidof surfaceflinger; pidof system_server').splitlines())
    record['webview']=sh('dumpsys webviewupdate')
    note('Device time at TLS readiness',sh('date','+%s'),ready,'WebView',record['webview'][:960])
    private=dict(**chat.accounts,conversationId=chat.group,caDer=base64.b64encode(der).decode(),
                 caSha256=qa.digest(der))
    def send(path,data):
        assert re.fullmatch('[a-zA-Z.]+',path)
        sh("run-as im.platform.client sh -c 'mkdir -p files && test ! -e files/"+path+
           " && cat > files/incoming && mv files/incoming files/"+path+"'",stdin=data)
    def private_read(name):
        return sh("run-as im.platform.client sh -c 'if test -f files/"+name+"; then cat files/"+name+"; fi'")
    connect()
    runid='c'+secrets.token_hex(8)
    connected=True
    try:
        send('surface.json',json.dumps(private).encode())
        steps=['declarative','custom','revoke','restore','disconnect','reconnect','reject','customAgain']
        with ThreadPoolExecutor(max_workers=1) as pool:
            task=pool.submit(sh,'am','instrument','-w','-e','runId',runid,'-e','sourceSHA',record['candidate'],
                             RUNNER,timeout=520)
            try:
                for step in steps:
                    end=time.monotonic()+115
                    while not task.done() and time.monotonic()<end:
                        request=private_read(step+'.request')
                        if request:
                            assert request==runid
                            if step=='disconnect':
                                disconnect()
                                connected=False
                            elif step=='reconnect':
                                connect()
                                connected=True
                            else:
                                chat.action(step)
                            if step=='declarative':
                                # This table is confined to the new, disposable app database.
                                # Hold one real read while the device captures the loading state.
                                with ThreadPoolExecutor(max_workers=1) as db:
                                    delay=db.submit(chat.sql,"BEGIN; SET LOCAL lock_timeout = '3s'; LOCK TABLE group_presentations IN ACCESS EXCLUSIVE MODE; SELECT pg_sleep(5); COMMIT;")
                                    try:
                                        deadline=time.monotonic()+3
                                        while chat.sql("SELECT count(*) FROM pg_locks WHERE relation='group_presentations'::regclass AND mode='AccessExclusiveLock' AND granted")!='1':
                                            if delay.done() or time.monotonic()>=deadline:
                                                raise RuntimeError('Loading observation lock not acquired')
                                            time.sleep(.08)
                                        send(step+'.ready',runid.encode())
                                    finally:
                                        assert delay.result().endswith('COMMIT')
                                    note('Released test-only 5s selection delay')
                            else:
                                send(step+'.ready',runid.encode())
                            note('Served',step,chat.revision)
                            break
                        time.sleep(.22)
                    else:
                        if task.done():
                            result=task.result()
                            note('Early runner result',result[:1850] if not re.search('password|token|bearer',result,re.I) else 'redacted')
                        raise RuntimeError('No request for '+step)
                report=task.result()
                note('Immediately after instrumentation PIDs',sh('pidof surfaceflinger; pidof system_server').splitlines())
                assert not re.search('password|bearer|accessToken|refreshToken',report,re.I)
                (out/'instrumentation.txt').write_text(report,encoding='utf8')
                assert 'INSTRUMENTATION_RESULT: result=PASS' in report and 'INSTRUMENTATION_CODE: -1' in report
                assert not private_read('surface.json')
            finally:
                path='/sdcard/Android/data/im.platform.client/files/surface-runtime/'+runid
                if sh('if test -d '+path+'; then echo exists; fi')=='exists':
                    run(*dev,'pull',path,str(out/'captures'),timeout=60)
    finally:
        if connected:disconnect()
    record['steps']=chat.records
    record['packages']={k:v['receipt'] for k,v in chat.packs.items()}
    shots=sorted((out/'captures').glob('**/*.png'))
    assert len(shots)>=10
    record['screenshots']={p.relative_to(out).as_posix():qa.digest(p.read_bytes()) for p in shots}

def main():
    with device() as (run,dev,sh):
        for label,package,file in (('app',APP_ID,apk/'debug/app-debug.apk'),
                                  ('test',APP_ID+'.test',apk/'androidTest/debug/app-debug-androidTest.apk')):
            assert 'Success' in run(*dev,'install','--no-streaming','-t',file,timeout=110)
            installed=sh('pm','path',package)
            assert installed.startswith('package:/data/app/') and '\n' not in installed
            data=run(*dev,'exec-out','cat',installed[8:],binary=True,timeout=60)
            assert qa.digest(data)==qa.digest(file.read_bytes())
            record[label+'Sha256']=qa.digest(data)
        assert RUNNER in sh('pm list instrumentation')
        qa.run(lambda chat:exercise(chat,run,dev,sh), android=True)
    assert not any(APP_ID in process or 'webview' in process for process in record['crashProcesses'])
    assert record['preInstallCrashProcesses']==record['crashProcesses']
    with (out/'verified.json').open('x',encoding='utf8') as f:json.dump(record,f,indent=2)
    note('PASS real Kotlin Chat',len(record['screenshots']),'captures')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('apk',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    out=args.out.resolve()
    apk=args.apk.resolve()
    assert ROOT not in out.parents
    out.mkdir()
    record={'task':'LOOP1-PLUGIN-UI-001','candidate':sp.check_output(['git','rev-parse','HEAD'],text=True).strip()}
    main()
