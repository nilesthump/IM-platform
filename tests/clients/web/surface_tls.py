"""Build Web and run a real Chat scenario on the isolated Go TLS harness."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import base64
import hashlib
import json
import os
import runpy
import socket
import subprocess as sp
import sys
import tempfile
import time

from cryptography import x509
from cryptography.hazmat.primitives import serialization as ser

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
GROUP = ROOT/'tests/clients/group' if (ROOT/'tests/clients/group/surface_runtime.py').exists() else HERE
sys.path.insert(0, str(GROUP))
import surface_runtime as qa
from parity import artifact_hash

def pin(chat, host):
    with socket.create_connection(('127.0.0.1',chat.port),timeout=8) as sock:
        with chat.context.wrap_socket(sock,server_hostname=host) as conn:
            cert = x509.load_der_x509_certificate(conn.getpeercert(binary_form=True))
    key = cert.public_key().public_bytes(ser.Encoding.DER,ser.PublicFormat.SubjectPublicKeyInfo)
    return base64.b64encode(hashlib.sha256(key).digest()).decode()

def install(chat, build):
    # Only serve the built client files on the app site. Preserve both original TLS sites.
    service = 'tls-'+chat.profile
    chat.compose('cp', str(build), service+':/srv/ui')
    settings=json.loads(chat.compose('exec','-T',service,'wget','-qO-','http://127.0.0.1:2019/config/'))
    server, = [s for s in settings['apps']['http']['servers'].values() if ':443' in s['listen']]
    paths=['/'+f.relative_to(build).as_posix() for f in build.rglob('*') if f.is_file()]
    assert '/index.html' in paths and not any(p.startswith('/v1/') for p in paths)
    server['routes'].insert(0,dict(match=[dict(host=['localhost'],path=['/',*paths])],
                                   handle=[dict(handler='file_server',root='/srv/ui')],terminal=True))
    chat.pipe(['exec','-T',service,'wget','-qO-','--header=Content-Type: application/json',
               '--post-file=/dev/stdin','http://127.0.0.1:2019/load'],data=json.dumps(settings).encode())
    from urllib.request import urlopen
    with urlopen(chat.site+'/',context=chat.context,timeout=10) as f:
        assert f.read()==(build/'index.html').read_bytes()

def scenario(chat, build, out, commit, mode):
    install(chat,build)
    observer = HERE/'surface_browser.mjs'
    spec=dict(host=chat.site,group=chat.group,accounts=chat.accounts,mode=mode,
              pins=[pin(chat,h) for h in ['localhost','render.localhost']],out=str(out))
    with tempfile.TemporaryDirectory(prefix='private-chat-') as folder:
        spec['control']=folder
        expected=['declarative','custom','revoke','restore','reject','customAgain']
        with ThreadPoolExecutor(max_workers=1) as pool:
            runner=pool.submit(sp.run,['node',str(observer)],input=json.dumps(spec).encode(),timeout=400,
                               creationflags=sp.CREATE_NO_WINDOW,check=True)
            for index,step in enumerate(expected):
                request=Path(folder)/(str(index)+'.request')
                limit=time.monotonic()+98
                while not request.exists() and not runner.done() and time.monotonic()<limit:
                    time.sleep(.1)
                if runner.done(): runner.result()
                assert request.read_text()==step, step
                rev=chat.action(step)
                marker=request.with_suffix('.writing')
                marker.write_text(str(rev))
                marker.rename(request.with_suffix('.ready'))
            runner.result()
    result=json.loads((out/'browser.json').read_bytes())
    assert len(result['screenshots'])>=10 and result['status']=='PASS'
    for shot in result['screenshots']:
        assert qa.digest((out/shot['file']).read_bytes())==shot['sha256']
    assert chat.sql(f"SELECT count(*) FROM messages WHERE conversation_id='{chat.group}' AND sender_id='{chat.actor}' AND text_body='Meet at the footbridge.'")=='1'
    return dict(task='LOOP1-PLUGIN-UI-001',candidate=commit,build=artifact_hash(build),
                steps=chat.records,validPackages={k:v['receipt'] for k,v in chat.packs.items()},
                observer=qa.digest(observer.read_bytes()),accounts='Controlled members A and B',
                browserReceipt=qa.digest((out/'browser.json').read_bytes()))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--mode',choices=['full','smoke'],default='full')
    args=p.parse_args()
    output=args.out.resolve()
    assert ROOT not in output.parents
    output.mkdir(exist_ok=False,parents=True)
    commit=sp.check_output(['git','rev-parse','HEAD'],text=True).strip()
    paths=['clients/web','clients/shared']
    def verify_sources():
        if args.mode=='smoke': return
        assert not sp.check_output(['git','status','--porcelain','--',*paths])
        assert not sp.check_output(['git','diff','--name-only',commit,'--',*paths])
    verify_sources()
    with tempfile.TemporaryDirectory(prefix='chat-web-') as temp:
        product=runpy.run_path(str(ROOT/'tests/clients/web/verify.py'))['build_web'](ROOT,Path(temp))
        digest=artifact_hash(product)
        report={}
        qa.run(lambda chat: report.update(scenario(chat,product,output,commit,args.mode)))
        assert digest==report['build']
        verify_sources()
    if args.mode=='smoke':
        print('Diagnostic only, no verified source receipt')
        return
    with (output/'verified.json').open('x',encoding='utf8') as f:
        json.dump(report,f,indent=2)
    print('PASS Web Chat',commit,digest)

if __name__=='__main__':
    main()
