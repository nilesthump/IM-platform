from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization as ser, hashes
from cryptography import x509
from cryptography.x509.oid import NameOID
import base64,datetime as dt,hashlib,http.server,ipaddress,json,os,secrets,ssl,subprocess as sp,tempfile,threading,time,sys
if not __debug__:
    raise RuntimeError('The probe requires Python assertions, remove -O or PYTHONOPTIMIZE')
assert Path.cwd().as_posix() == 'H:/.codex/worktrees/u/IM-platform'
here=Path(__file__).parent
browser=Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
assert browser.is_file()
pkg=json.loads(Path("contracts/fixtures/registry/surface-v2.1.json").read_text())["positive"][1]["request"]["package"]
signed=pkg['manifest']['csp']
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
host_src="""<!doctype html><meta charset="utf-8"><body>Local fixture<script>
const origin2='RENDER', results=[], violations=[], errors=[];
for(const type of ['error','unhandledrejection'])addEventListener(type,()=>errors.push('host '+type));
const assert=(ok,label)=>{if(!ok)throw new Error(label)};
addEventListener('securitypolicyviolation',e=>violations.push([e.effectiveDirective,e.blockedURI]));
async function exercise() {
 const frame=document.createElement('iframe'), events=[];
 frame.credentialless=true;
 frame.referrerPolicy="no-referrer";
 frame.sandbox='allow-scripts';
 const n=crypto.randomUUID();
 let activePort;
 await new Promise((resolve,reject)=>{
   const timer=setTimeout(()=>reject(Error("timeout")),10000);
   function receive(event) {
     if(event.source!==frame.contentWindow||event.origin!=='null'||event.data?.nonce!==n||event.ports.length!==1||activePort)return;
     removeEventListener('message',receive);
     const {key}=event.data;
     activePort=event.ports[0];
     activePort.onmessage=async e=>{
       try {
         const {kind,report}=e.data;
         if(kind==='error'||kind==='unhandledrejection')errors.push('frame '+kind);
         events.push({kind,report});
         if(kind==='done'){clearTimeout(timer);resolve();return;}
         assert(["activate","revoke"].includes(kind),'wrong operation');
         const ans=await fetch('/'+kind,{method:'POST',body:key,credentials:"omit",redirect:"error",cache:"no-store"});
         assert(ans.status===204,'synthetic host operation failed');
         activePort.postMessage(kind);
       } catch(err){errors.push('port callback');reject(err)}
     };
   }
   addEventListener('message',receive);
   frame.src=origin2+'/frame#'+n;
   document.body.append(frame);
 });
 results.push(events);
 await new Promise(resolve=>setTimeout(resolve,450));
 activePort.close();
 frame.remove();
}
onload=async()=>{
 try {await exercise();await exercise()} catch(e){errors.push('exercise')}
 await fetch('/outcome',{method:'POST',body:JSON.stringify({agent:navigator.userAgent,supported:'credentialless' in HTMLIFrameElement.prototype,results,violations,errors})});
};
</script>"""
boot_src="""(()=>{
 const meta=document.currentScript.dataset;
 const chan=new MessageChannel();
 const tell=(kind,report)=>chan.port1.postMessage({kind,report});
 for(const type of ['error','unhandledrejection'])addEventListener(type,()=>tell(type));
 const info={credentialless:window.credentialless,origin:window.origin};
 for(const [name,fn] of [['cookie',()=>document.cookie],['storage',()=>localStorage.length],['parent',()=>parent.document.title]]){
  try {fn();info[name]='accessible'} catch(e){if(e.name!=='SecurityError')throw e;info[name]=e.name}
 }
 if(!info.credentialless||info.origin!=='null')throw Error('opaque context missing');
 const key=meta.key;
 const root='/r/'+key+'/';
 const run=(path,tag)=>new Promise(resolve=>{
   let el=document.createElement(tag);
   if(tag==='link'){el.rel='stylesheet';el.href=path}
   else el.src=path;
   el.onload=()=>resolve('loaded');
   el.onerror=()=>resolve('blocked');
   document.head.appendChild(el);
 });
 chan.port1.onmessage=async e=>{
   if(e.data==='activate'){
     const receipt={};
     receipt.wrong=await run(root+'0'.repeat(64),'img');
     if(meta.previous)receipt.cross=await run('/r/'+meta.previous+'/'+meta.after,'img');
     receipt.css=await run(root+meta.css,'link');
     receipt.color=getComputedStyle(document.getElementById('view')).color;
     receipt.bitmap=await run(root+meta.bmp,'img');
     receipt.classic=await run(root+meta.js,'script');
     receipt.text=document.getElementById('view').textContent;
     receipt.replay=await run(root+meta.js,'script');
     receipt.bootReplay=await run('/boot/'+key+'.js','script');
     tell('revoke',receipt);
   }else if(e.data==='revoke'){
     tell('done',{after:await run(root+meta.after,'img')});
     location.replace('HOST/blocked-self');
   }
 };
 parent.postMessage({nonce:location.hash.slice(1),key},'HOST',[chan.port2]);
 run(root+meta.bmp,'img').then(before=>tell('activate',{...info,before}));
})()"""
assets={f['path'].split('/')[-1]:base64.b64decode(f['base64']) for f in pkg['payloads']}
classic=b'document.getElementById("view").textContent="synthetic active";'
after=bytearray(assets['icon.bmp'])
after[-2]^=1
payloads={'css':('text/css',assets['render.css']),'js':('text/javascript',classic),'bmp':('image/bmp',assets['icon.bmp']),'after':('image/bmp',bytes(after))}
hashes_by_name={n:hashlib.sha256(body).hexdigest() for n,(_,body) in payloads.items()}
by_hash={digest:n for n,digest in hashes_by_name.items()}
assert len(by_hash)==4
done=threading.Event()
calls=[]
loads={}
report={}
failures=[]
class ProbeServer(http.server.ThreadingHTTPServer):
    # server_close joins pending requests. Relay worker failures before checking evidence.
    daemon_threads=False
    def handle_error(self,request,client_address):
        failures.append(sys.exception())
        done.set()

class Handler(http.server.BaseHTTPRequestHandler):
    def log_error(self,*args):
        # BaseHTTPRequestHandler otherwise logs a timed-out read/write and continues.
        if isinstance(sys.exception(),TimeoutError): raise
        raise AssertionError('Unexpected HTTP error')
    def log_message(self,*args):pass
    def respond(self,code,mime,payload,headers=(),*,entry=None):
        body=payload if isinstance(payload,bytes) else payload.encode()
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        for k,v in headers:self.send_header(k,v)
        self.end_headers()
        if self.wfile.write(body)!=len(body):
            raise OSError('Incomplete response write')
        self.wfile.flush()
        if entry is not None:
            calls.append(dict(entry,status=code))
    def do_POST(self):
        assert self.headers['Host']==host[8:]
        length=int(self.headers['Content-Length'])
        assert 0<length<65536
        data=self.rfile.read(length)
        if self.path=='/outcome':
            report.update(json.loads(data))
            self.respond(204,"text/plain","")
            done.set()
            return
        assert not self.headers.get("Cookie")
        g=loads[data.decode()]
        if self.path=='/activate' and g['state']=='pending':g['state']='active'
        elif self.path=='/revoke' and g['state']=='active':g['state']='retired'
        else:raise AssertionError("synthetic operation out of order")
        self.respond(204,"text/plain","")
    def do_GET(self):
        hdr=self.headers
        auth=hdr.get('Cookie','')
        if hdr['Host']==host[8:] and self.path=='/':
            return self.respond(200,'text/html',host_src.replace('RENDER',render),[
              ('Content-Security-Policy','frame-src '+render+'/frame'),
              ('Set-Cookie','__Host-synthetic=hostonly; Path=/; Secure; HttpOnly; SameSite=Strict')])
        if self.path=='/favicon.ico':return self.respond(204,'text/plain','')
        data={'hostCookie':'hostonly' in auth,'cookie':bool(auth),'auth':bool(hdr.get("Authorization")),'referer':bool(hdr.get("Referer")),'dest':hdr.get("Sec-Fetch-Dest"),'mode':hdr.get('Sec-Fetch-Mode')}
        ok=hdr['Host']==render[8:]
        if ok and self.path=='/frame':
            key=secrets.token_hex(16)
            previous=next(reversed(loads),'')
            loads[key]={'state':'fresh','used':set(),'n':len(loads)+1}
            data.update(request='frame',n=len(loads))
            attrs=''.join(' data-'+n+'="'+d+'"' for n,d in hashes_by_name.items())
            html='<!doctype html><meta charset="utf-8"><main class="title" id="view">Synthetic</main><script src="/boot/'+key+'.js" data-key="'+key+'" data-previous="'+previous+'"'+attrs+'></script>'
            return self.respond(200,'text/html',html,[
               ('Content-Security-Policy',signed),
               ('Content-Security-Policy',"frame-ancestors "+host+"; worker-src 'none'; frame-src 'none'; object-src 'none'")],entry=data)
        if ok and self.path.startswith('/boot/') and self.path.endswith('.js'):
            key=self.path[6:-3]
            g=loads[key]
            data.update(request='boot',n=g['n'])
            if g['state']=='fresh':
                g.update(secret=secrets.token_hex(32),state='pending')
                return self.respond(200,'text/javascript',boot_src.replace('HOST',host),[
                 ('Set-Cookie','__Secure-render='+g['secret']+'; Secure; HttpOnly; SameSite=None; Partitioned; Path=/r/'+key+'/')],entry=data)
        parts=self.path.split('/')
        if ok and len(parts)==4 and parts[1]=='r' and parts[2] in loads:
            key,digest=parts[2:]
            g=loads[key]
            name=by_hash.get(digest,'unknown')
            data.update(request=name,n=g['n'],state=g['state'],bound=auth=='__Secure-render='+g['secret'])
            if data['bound'] and g['state']=='active' and name in payloads and digest not in g['used']:
                mime,content=payloads[name]
                assert hashlib.sha256(content).hexdigest()==digest
                g['used'].add(digest)
                return self.respond(200,mime,content,entry=data)
        self.respond(403,'text/plain','denied',entry=data)
def verify():
    assert report['errors']==[], report['errors']
    assert report['supported'] and len(report['results'])==2
    assert len(report['violations'])==2 and all(v==['frame-src',host+'/blocked-self'] for v in report['violations'])
    assert not any(c['hostCookie'] or c['auth'] or c['referer'] for c in calls)
    assert all(c.get('request') in ['frame','boot','unknown','css','bmp','js','after'] for c in calls)
    assert all(c['bound'] for c in calls if c['status']==200 and c['request'] in payloads)
    assert sum(1 for c in calls if c['status']==200)==10
    expected=[]
    for n in [1,2]:
        expected.extend([(n,'frame',200,None),(n,'boot',200,None),(n,'bmp',403,True),(n,'unknown',403,True)])
        if n==2:expected.append((1,'after',403,False))
        expected.extend([(n,'css',200,True),(n,'bmp',200,True),(n,'js',200,True),(n,'js',403,True),(n,'boot',403,None),(n,'after',403,True)])
    assert [(c['n'],c['request'],c['status'],c.get('bound')) for c in calls]==expected
    for index,items in enumerate(report['results']):
        assert [i['kind'] for i in items]==['activate','revoke','done']
        before,active,closed=[i['report'] for i in items]
        assert before=={'credentialless':True,'origin':'null','cookie':'SecurityError','storage':'SecurityError','parent':'SecurityError','before':'blocked'}
        want={'wrong':'blocked','css':'loaded','color':'rgb(34, 85, 136)','bitmap':'loaded','classic':'loaded','text':'synthetic active','replay':'blocked','bootReplay':'blocked'}
        if index==1: want['cross']='blocked'
        assert active==want
        assert closed=={'after':'blocked'}
with tempfile.TemporaryDirectory(prefix='render-',dir=here) as t:
    root=Path(t)
    ctx,spki=cert(root)
    with ProbeServer(('127.0.0.1',0),Handler) as srv:
        srv.socket=ctx.wrap_socket(srv.socket,server_side=True)
        srv.timeout=0.2
        port=str(srv.server_address[1])
        host,render='https://127.0.0.1:'+port,'https://localhost:'+port
        cmd=[str(browser),'--headless=new','--enable-logging=stderr','--no-first-run','--disable-gpu','--disable-background-networking','--no-proxy-server','--ignore-certificate-errors-spki-list='+spki,'--user-data-dir='+str(root/'profile'),host+'/']
        proc=sp.Popen(cmd,stdout=sp.DEVNULL,stderr=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW)
        # Opaque frames can suppress unhandledrejection. Drain Edge diagnostics in memory only.
        with ThreadPoolExecutor(max_workers=1) as reader:
            output=reader.submit(proc.communicate,timeout=40)
            try:
                deadline=time.monotonic()+28
                while not done.is_set() and time.monotonic()<deadline:
                    srv.handle_request()
            finally:
                if proc.poll() is None:proc.terminate()
                _,diagnostics=output.result()
                time.sleep(4)
    if failures:
        raise BaseExceptionGroup('Probe request failures',failures)
    if not done.is_set():
        raise TimeoutError('No browser outcome')
    verify()
    console=[line for line in diagnostics.splitlines() if b':CONSOLE:' in line]
    # Both known CSP denials must be observable on this Edge build.
    blocked=sum((host+'/blocked-self').encode() in line for line in console)
    uncaught=sum(b'Uncaught' in line for line in console)
    if blocked!=2 or uncaught:
        raise AssertionError(f'Edge console: {blocked} expected CSP blocks observed, {uncaught} uncaught exceptions')
    report.update(consoleBlocks=blocked,consoleUncaught=uncaught)

receipt={'host':host,'render':render,'csp':signed,'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'time':dt.datetime.now(dt.timezone.utc).isoformat(),'observed':report,'requests':calls,'digest':hashes_by_name}
path=here/(sys.argv[1]+'.json')
with path.open('x',encoding='utf-8') as f: json.dump(receipt,f,indent=2)
print('PASS: two synthetic loads, 21 renderer-origin HTTPS requests, temporary bootstrap cookie, signed policy, single-use consumption and revocation',flush=True)
