"""Run the actual TLS role setup and the two signed packages on a fresh Edge profile."""
import base64
from concurrent.futures import ThreadPoolExecutor
import datetime as dt
import hashlib
import http.server
import os
import re
import secrets
import socket
import ssl
import subprocess as sp
import tempfile
import threading
import time

from cryptography import x509
from cryptography.hazmat.primitives import serialization as ser

if not __debug__:
    raise RuntimeError("Assertions required for this check")
from pathlib import Path
import sys, json
assert Path.cwd().as_posix() == 'H:/.codex/worktrees/u/IM-platform'
sys.path.insert(0,str(Path.cwd()/'tests/e2e'))
import go_tls_messaging as tls, registry_tls as registry, render_tls as render
from functools import partial

class Checked(Exception):
    pass

def setup(profile,port,context,sql,users,tokens,conv,compose,pipe,change_core):
    call=partial(registry.exchange,port,context)
    custom=next(x for x in registry.SURFACE['positive'] if x['name']=='custom')
    manifest=custom['request']['package']['manifest']
    plugin=manifest['pluginId']
    key=f"decode('{manifest['signerKey']}','base64')"
    sql(f"""INSERT INTO registry_keys(public_key) VALUES ({key});
            INSERT INTO registry_publishers(plugin_id,publisher_id,public_key) VALUES ('{plugin}','{users[1]}',{key})""")
    smoke(profile,port,context,call,sql,users,tokens,compose,pipe,change_core,custom)
    raise Checked

def run(profile):
    registry.exercise=setup
    try:
        tls.run_profile(profile)
    except Checked:
        print("PASS targeted HTTPS checks",profile,flush=True)
    else:
        raise AssertionError('Did not run targeted checks')

from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import hashes
from cryptography.x509.oid import NameOID
import ipaddress
from presentation_tls import PERMISSION, grants, snapshot, request_id, create_group, update

here=Path(__file__).resolve().parent
browser=Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
assert browser.is_file()
page="""<!doctype html><meta charset="utf-8"><title>Isolated delivery check</title><body><script>
const events=[], errors=[], renderer="RENDER", key="LOCALKEY";
for(const name of ["error","unhandledrejection","securitypolicyviolation"])
  addEventListener(name,()=>errors.push(name));
function random(){
  return Array.from(crypto.getRandomValues(new Uint8Array(32)),n=>n.toString(16).padStart(2,'0')).join('');
}
async function host(url,value){
  const res=await fetch('/'+url,{method:'POST',cache:'no-store',credentials:'omit',redirect:'error',
    headers:{'X-Probe':key,'Content-Type':'application/json'},body:JSON.stringify(value)});
  if(res.status!==200)throw Error("test relay failed");
  return res.json();
}
async function run(mode){
  let load, port;
  const nonce=random(), confirmation=random(), frame=document.createElement("iframe");
  frame.credentialless=true;
  frame.referrerPolicy='no-referrer';
  frame.sandbox='allow-scripts';
  const seen=[];
  events.push(seen);
  let done, fail;
  const result=new Promise((ok,no)=>{done=ok; fail=no});
  const timer=setTimeout(()=>fail(Error("timeout")),12000);
  async function message(e){
    if(e.source!==frame.contentWindow || e.origin!=='null')return;
    try {
      const v=e.data;
      if(v.type==='surface.ready'){
        if(load || v.nonce!==nonce || !/^[a-f0-9]{64}$/.test(v.loadId) || e.ports.length!==1)throw Error("identity");
        port=e.ports[0];
        load=v.loadId;
        seen.push(v.type);
        const plan=await host('bind',{mode,load});
        if(!frame.isConnected)return;
        port.postMessage({...plan,confirmation});
        port.close();
        return;
      }
      if(!load) throw Error("early notice");
      if(v.type!=='probe.replayRejected' && v.confirmation!==confirmation)throw Error("uncorrelated");
      seen.push(v.type);
      if(mode==='classic' && seen.includes('surface.loaded') && seen.includes('probe.replayRejected'))done();
      if(mode==='module' && v.type==='surface.failed')done();
      if(mode==='classic' && v.type==='surface.failed')throw Error("unexpected refusal");
    } catch(err){fail(err)}
  }
  addEventListener("message",message);
  frame.src=renderer+'/frame#'+nonce;
  document.body.append(frame);
  try {
    await result;
    await new Promise(ok=>setTimeout(ok,380));
  } finally {
    clearTimeout(timer);
    removeEventListener('message',message);
    port?.close();
    frame.remove();
    if(load)await host('release',{mode,load});
  }
}
onload=async()=>{
  try {
    await run('classic');
    await run('module');
  } catch(e){errors.push(e.message)}
  await host("result",{agent:navigator.userAgent,events,errors});
};
</script>"""

def sha(data):
    return base64.b64encode(hashlib.sha256(data).digest()).decode()
def cert(directory):
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    common=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"localhost")])
    now=dt.datetime.now(dt.timezone.utc)
    c=(x509.CertificateBuilder().issuer_name(common).subject_name(common).public_key(key.public_key())
       .serial_number(x509.random_serial_number()).not_valid_before(now-dt.timedelta(minutes=1)).not_valid_after(now+dt.timedelta(minutes=10))
       .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost"),x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),critical=False)
       .sign(key,hashes.SHA256()))
    path=directory/'ephemeral.pem'
    path.write_bytes(c.public_bytes(ser.Encoding.PEM)+key.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(path)
    return context,sha(key.public_key().public_bytes(ser.Encoding.DER,ser.PublicFormat.SubjectPublicKeyInfo))
failures=[]
done=threading.Event()
result={}
modes={}
active={}
order=[]
secret=secrets.token_hex(32)

class ProbeServer(http.server.ThreadingHTTPServer):
    daemon_threads=False

    def handle_error(self,request,client_address):
        failures.append(sys.exception())
        done.set()

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):
        # Never copy test request data into diagnostics.
        pass

    def send(self, data, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; "
                         "connect-src 'self'; frame-src "+origin+"/frame")
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_GET(self):
        if self.path=="/favicon.ico":
            return self.send(b"",status=204)
        assert self.headers["Host"]==host[8:] and self.path=="/"
        self.send(page.replace("RENDER",origin).replace("LOCALKEY",secret).encode(),"text/html")

    def do_POST(self):
        assert self.headers["Host"]==host[8:] and self.headers['Origin']==host
        assert self.headers['X-Probe']==secret and not self.headers.get('Cookie')
        n=int(self.headers['Content-Length'])
        assert 1<=n<=4096
        data=json.loads(self.rfile.read(n))
        if self.path=="/result":
            result.update(data)
            self.send(b"{}")
            done.set()
            return
        mode,load=data["mode"],data["load"]
        assert re.fullmatch("[0-9a-f]{64}",load)
        group,view,req=modes[mode]
        path=f"/v1/groups/{group}/presentation/loads"
        if self.path=="/bind":
            assert mode not in active and load not in active.values()
            snapshot(call,group,owner,1,view)
            registry.public_read(call,group,owner,req)
            digests={f['path']:f['sha256'] for f in req["package"]["files"]}
            rid=request_id()
            payload=dict(requestId=rid,loadId=load,presentation=view,revision=1,rendererHash=digests[render.ENTRY])
            assert call('POST',path,owner,payload)==(200,dict(requestId=rid,loadId=load))
            active[mode]=load
            snapshot(call,group,owner,1,view)
            plan=dict(entry=digests[render.ENTRY],style=digests[render.CSS],images=[digests[render.BMP]])
            order.append([mode,'bind'])
            return self.send(json.dumps(plan).encode())
        assert self.path=="/release" and active.pop(mode)==load
        render.release(port,context,path,owner,load)
        order.append([mode,'release'])
        self.send(b"{}")

def smoke(profile,tls_port,trust,exchange,sql,users,tokens,compose,pipe,change_core,custom):
    global call,owner,port,context,origin
    port,context,call,owner=tls_port,trust,exchange,tokens[0]
    modes['classic']=render.install(call,sql,users,tokens,change_core)
    change_core(False,writes21=True)
    req,receipt=custom['request'],custom['receipt']
    assert call('POST',registry.POST,tokens[1],req)==(201,receipt)
    change_core(False)
    plugin,ver=receipt['pluginId'],receipt['version']
    group=create_group(call,owner,users[1])
    sql(f"""INSERT INTO registry_version_access VALUES ('{plugin}','{ver}','{users[1]}','{users[2]}');
            INSERT INTO registry_grants VALUES ('{users[0]}','{group}','{plugin}','{ver}','PUBLIC',true,false,false);
            INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status,grants)
            VALUES ('{group}','{plugin}','{ver}','ENABLED','{grants(ver)}')""")
    target={"pluginId":plugin,"version":ver}
    put=update(0,target)
    assert call('PUT',f"/v1/groups/{group}/presentation",owner,put)==(
        200,dict(requestId=put["requestId"],conversationId=group,revision=1))
    modes['module']=(group,dict(**target,purpose='PUBLIC',packageHash=req['packageHash'],
                                permissions=[PERMISSION]),req)
    origin='https://render.localhost:'+str(port)
    with socket.create_connection(('127.0.0.1',port),timeout=5) as sock:
        with trust.wrap_socket(sock,server_hostname='render.localhost') as conn:
            leaf=x509.load_der_x509_certificate(conn.getpeercert(binary_form=True))
    pub=leaf.public_key().public_bytes(ser.Encoding.DER,ser.PublicFormat.SubjectPublicKeyInfo)
    pin=base64.b64encode(hashlib.sha256(pub).digest()).decode()
    cmd=[str(browser),'--headless=new','--enable-logging=stderr','--no-first-run','--disable-gpu',
         '--disable-background-networking','--no-proxy-server','--host-resolver-rules=MAP render.localhost 127.0.0.1',
         '--ignore-certificate-errors-spki-list='+spki+','+pin,'--user-data-dir='+str(root/'profile'),host+'/']
    proc=sp.Popen(cmd,stdout=sp.DEVNULL,stderr=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW)
    with ThreadPoolExecutor(max_workers=1) as reader:
        output=reader.submit(proc.communicate,timeout=55)
        try:
            end=time.monotonic()+38
            while not done.is_set() and time.monotonic()<end:
                srv.handle_request()
        finally:
            if proc.poll() is None:
                proc.terminate()
            _,diagnostics=output.result()
            time.sleep(4)
    srv.server_close()
    if failures:
        raise BaseExceptionGroup('Browser relay failed',failures)
    console=[line for line in diagnostics.splitlines() if b':CONSOLE:' in line]
    summary={'syntax':sum(b'SyntaxError' in x for x in console),'uncaught':sum(b'Uncaught' in x for x in console)}
    print(profile,summary,result,order,flush=True)
    assert done.is_set() and result['errors']==[] and not active
    classic,module=result['events']
    assert classic[0]=='surface.ready' and sorted(classic[1:])==['probe.replayRejected','surface.loaded']
    assert module==['surface.ready','surface.failed']
    assert order==[[k,op] for k in ('classic','module') for op in ('bind','release')]
    assert summary['uncaught']==summary['syntax']==1
    result.update(console=summary,operations=order,
                  signed={k:v[2]['packageHash'] for k,v in modes.items()},
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  profile=profile,when=dt.datetime.now(dt.timezone.utc).isoformat())

profile=sys.argv[1]
assert profile in ("go","java")
with tempfile.TemporaryDirectory(prefix="edge-surface-") as t:
    root=Path(t)
    ctx,spki=cert(root)
    with ProbeServer(('127.0.0.1',0),Handler) as srv:
        srv.socket=ctx.wrap_socket(srv.socket,server_side=True)
        srv.timeout=0.3
        host='https://localhost:'+str(srv.server_address[1])
        os.environ['IM_RENDER_PARENT']=host
        run(profile)
with (here/(sys.argv[2]+'.json')).open('x',encoding='utf8') as f:
    json.dump(result,f,indent=2)
