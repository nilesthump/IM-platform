"""Loopback TLS forwarding for the native HTTPS and WSS entry on Windows."""
from contextlib import contextmanager
import base64
import ssl
import subprocess as sp
import tempfile
from pathlib import Path
from urllib.request import urlopen
import sys
sys.path.insert(0,str(Path.cwd()/'tests/clients/group'))
import surface_runtime as qa

HERE = Path(__file__).resolve().parent

@contextmanager
def local_https(chat,listen):
    with tempfile.TemporaryDirectory(prefix='chat-loop-') as temp:
        ca = Path(temp)/'server-ca.pem'
        ca.write_bytes(chat.compose('exec','-T','tls-'+chat.profile,'cat',
                                     '/data/caddy/pki/authorities/local/root.crt'))
        assert ca.read_bytes().startswith(b'-----BEGIN CERTIFICATE-----') and b'PRIVATE' not in ca.read_bytes()
        cmd=['pwsh','-NoProfile','-NonInteractive','-File',str(HERE/'devhost.ps1'),
             '-Listen',str(listen),'-Port',str(chat.port),'-Authority',str(ca)]
        with sp.Popen(cmd,stdin=sp.PIPE,stdout=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW) as proc:
            state=proc.stdout.readline().strip().split()
            if len(state)!=2 or state[0]!=b'READY':
                raise RuntimeError('Loopback test listener startup failed')
            try:
                local=ssl.create_default_context(cadata=base64.b64decode(state[1],validate=True))
                with urlopen(f'https://localhost:{listen}/__infra/health',context=local,timeout=8) as res:
                    assert res.status==200 and res.read().strip()==b'profile=go role=gateway'
                print('PASS local HTTPS server with system development certificate and verified upstream')
                yield
            finally:
                stdout,_=proc.communicate(input=b'STOP\n',timeout=32)
                assert proc.returncode==0,proc.returncode
                print(stdout.decode().strip(),flush=True)
