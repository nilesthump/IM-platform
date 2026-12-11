// Local, synthetic two-window grant test with a fresh browser profile.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {spawn} from 'node:child_process';
import {mkdtemp, writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {randomUUID} from 'node:crypto';
const [browser, policyFile, output] = process.argv.slice(2);
if (!browser || !policyFile || !output) throw Error('Expected browser executable, registry-v2.schema.json, and receipt path');
const {readFile}=await import('node:fs/promises');
const schema = JSON.parse(await readFile(policyFile, 'utf8'));
function findCsp(o) {
  if (o?.properties?.csp?.const) return o.properties.csp.const;
  if (o && typeof o === 'object') for (const v of Object.values(o)) {const c=findCsp(v); if(c) return c;}
}
const csp=findCsp(schema); assert.ok(csp);
const nonce=randomUUID(), guestRequests=[], hostRequests=[];
const profile=await mkdtemp(join(tmpdir(),'im-ui-web-'));
let child,host,guest,timer,report,terminate;
const done=new Promise((resolve,reject)=>{report=resolve;terminate=reject;});
async function listen(server,ip){ await new Promise((res,rej)=>{server.once('error',rej);server.listen(0,ip,res);});return server.address().port;}
const agent=String.raw`
  const region=document.getElementById('region'); region.textContent='Fixed renderer';
  const channel=new MessageChannel(); channel.port1.onmessage=e=>{
    if(e.data.type==='projection'){region.textContent=e.data.text; channel.port1.postMessage({type:'rendered',text:region.textContent});}
    if(e.data.type==='revision'){channel.port1.postMessage({type:'read'});}
  };
  let parentTitleAccess;
  try { parentTitleAccess=window.parent.document.title; }
  catch (error) { if(error.name!=='SecurityError') throw error; parentTitleAccess='denied by browser'; }
  window.parent.postMessage({ready:true, nonce:location.hash.slice(1), parentTitleAccess}, PARENT, [channel.port2]);
`;
try {
let hostOrigin;
guest=createServer((req,res)=>{
  guestRequests.push(req.url);res.setHeader('Cache-Control','no-store');res.setHeader('Content-Security-Policy',csp);
  if(req.url==='/document'){res.setHeader('Content-Type','text/html; charset=utf-8');return res.end('<main id="region"></main><script src="/renderer.js"></script>');}
  if(req.url==='/renderer.js'){res.setHeader('Content-Type','text/javascript');return res.end(agent.replace('PARENT',JSON.stringify(hostOrigin)));}
  res.writeHead(404);res.end();
});
const guestPort=await listen(guest,'127.0.0.1');
const guestOrigin='http://localhost:'+guestPort;
host=createServer(async(req,res)=>{
  hostRequests.push(req.url);res.setHeader('Cache-Control','no-store');
  if(req.url==='/receipt'&&req.method==='POST'){
    let body='';for await(const chunk of req)body+=chunk;
    res.end();try{report(JSON.parse(body));}catch(e){terminate(e);}return;
  }
  if(req.url!=='/'){res.writeHead(404);return res.end();}
  res.setHeader('Content-Type','text/html; charset=utf-8');
  res.end(`<!doctype html><meta charset="utf-8"><main id="area">Default</main><script>
    const area=document.getElementById('area'),frame=document.createElement('iframe');
    const sibling=document.createElement('iframe');
    sibling.sandbox=frame.sandbox='allow-scripts';
    let denied=0;
    const nonce=${JSON.stringify(nonce)}; let active=true,bound=false,projections=0,stopped=0,observed;
    addEventListener('message',e=>{
      if(e.origin!=='null' || e.data?.ready!==true || e.ports.length!==1)return;
      if(e.source!==frame.contentWindow){
        if(e.source===sibling.contentWindow && e.data.nonce==='unassigned'){
          denied++; e.ports[0].close(); sibling.remove();
          frame.src=${JSON.stringify(guestOrigin)}+'/document#'+nonce;
          area.replaceChildren(frame);
        }
        return;
      }
      if(bound || e.data.nonce!==nonce)return;
      bound=true;
      const port=e.ports[0];
      port.onmessage=event=>{
        if(event.data.type==='rendered' && active){
          observed=event.data.text;
          active=false;
          port.postMessage({type:'revision'});
        }else if(event.data.type==='read' && !active){
          stopped++;port.close();frame.remove();area.textContent='Default';
          fetch('/receipt',{method:'POST',body:JSON.stringify({ua:navigator.userAgent,origin:e.origin,unassignedWindowsRejected:denied,parentTitleAccess:e.data.parentTitleAccess,windowMatched:true,rendered:observed,projections,requestsStoppedAfterRevocation:stopped,restored:area.textContent,framesAfter:document.querySelectorAll('iframe').length})});
        }
      };
      projections++;port.postMessage({type:'projection',text:'Approved projection'});
    });
    sibling.src=${JSON.stringify(guestOrigin)}+'/document#unassigned';
    document.body.append(sibling);
  </script>`);
});
const port=await listen(host,'127.0.0.1');hostOrigin='http://127.0.0.1:'+port;
child=spawn(browser,['--headless=new','--disable-gpu','--disable-background-networking','--no-first-run','--user-data-dir='+profile,hostOrigin],{stdio:'ignore',windowsHide:true});
child.on('error',terminate);child.once('exit',(code)=>terminate(Error('Browser exited '+code)));
timer=setTimeout(()=>terminate(Error('Renderer did not complete. Guest requests '+JSON.stringify(guestRequests))),40000);
const result=await done;
assert.equal(result.rendered,'Approved projection');assert.equal(result.origin,'null');assert.equal(result.projections,1);
assert.equal(result.requestsStoppedAfterRevocation,1);assert.equal(result.framesAfter,0);assert.equal(result.restored,'Default');
assert.equal(result.unassignedWindowsRejected,1);assert.equal(result.parentTitleAccess,'denied by browser');
assert.deepEqual(guestRequests,['/document','/renderer.js','/document','/renderer.js']);
await writeFile(output,JSON.stringify({kind:'Web isolated document prototype',browser:result.ua,guestCsp:csp,sandbox:'allow-scripts',origins:['127.0.0.1','localhost'],guestRequests,...result,scope:'Trusted synthetic projection. No Registry fetching, signature verification, product host, persistent preference, adversarial tests or Gate claim.'},null,2)+'\n');
console.log('PASS',output);
}finally{clearTimeout(timer);child?.kill();guest?.closeAllConnections();guest?.close();host?.closeAllConnections();host?.close();}
