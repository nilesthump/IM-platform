const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {runInNewContext} = require('node:vm');
const compiled = file => require(join(process.argv[2], 'shared/plugin-sdk/src', file+'.js'));
const {ConversationSurface} = compiled('surface');
const {SurfaceHost} = compiled('host');
const {SurfaceFailure} = compiled('preflight');
const {readHistory} = compiled('history');
const {positive} = require('../../../contracts/fixtures/registry/surface-v2.1.json');
const {reads, actorId} = require('../../../contracts/fixtures/sync-plugin/history.json');
const encode = data => new TextEncoder().encode(JSON.stringify(data));
const group = crypto.randomUUID();

// Run the two fixed loaders verbatim. An inert entry observes the window
// at insertion time. No browser networking or guest bundle is involved.
async function fixedLoader(android, blocked) {
  const source = file => readFileSync(join(__dirname, '../../../clients', file), 'utf8');
  const boot = android
    ? source('mobile/app/src/main/kotlin/im/platform/client/ui/components/SurfaceWebView.kt')
        .match(/private const val BOOT = """([\s\S]*?)"""/)[1]
    : source('web/src/plugin/bootstrap.ts');
  const names = ['RTCPeerConnection', 'webkitRTCPeerConnection', 'WebTransport'];
  const digest = 'a'.repeat(64), messages = [];
  let attach, inserted = false, closed = false;
  const window = {
    origin:'null', credentialless:true,
    parent:{postMessage(message) { messages.push(message.type); }},
    addEventListener(type, listener) { if (type === 'message') attach = listener; },
  };
  for (const name of names) window[name] = Object.freeze({});
  if (blocked) Object.defineProperty(window, 'WebTransport', {writable:false, configurable:false});
  const insert = entry => {
    inserted = true;
    for (const name of names) {
      const property = Object.getOwnPropertyDescriptor(window, name);
      assert.equal(property.value, undefined);
      assert.equal(property.writable, false);
      assert.equal(property.configurable, false);
    }
    entry.onload();
  };
  class HTMLScriptElement {
    dataset = {parent:'https://host.invalid'};
    src = 'https://render.invalid/boot/' + digest + '.js';
  }
  const port = {close() { closed = true; }, postMessage(value) { messages.push(value); }};
  runInNewContext(boot, {
    window, URL, HTMLScriptElement, location:{hash:'#' + digest}, addEventListener:window.addEventListener,
    MessageChannel:class { port1 = port; port2 = {}; },
    document:{currentScript:new HTMLScriptElement(), getElementById:()=>({}), images:[], querySelectorAll:()=>[],
      createElement:()=>({}), head:{append:insert}, body:{appendChild:insert}},
  });
  const start = async () => android
    ? attach({data:'attach', ports:[port]})
    : port.onmessage({data:{confirmation:digest, entry:digest, style:null, images:[]}});
  if (blocked) await assert.rejects(start, {name:'TypeError'});
  else await start();
  assert.equal(inserted, !blocked);
  const result = blocked ? 'failed' : 'loaded';
  assert.deepEqual(messages, android ? [result] : ['surface.ready', 'surface.' + result]);
  if (!android) assert.ok(closed);
}

async function exercise(platform) {
  const views = [], mounts = [];
  let allow = true, read, request = positive.find(x => x.name === 'custom').request;
  const surface = new ConversationSurface(platform, actorId, async (actor,path) => {
    assert.equal(actor,actorId);
    const url = new URL(path,'https://fixture.invalid'), requestId = url.searchParams.get('requestId');
    const {packageHash, package:pkg} = request, {pluginId,version} = pkg.manifest;
    if (url.pathname.endsWith('/presentation')) {
      if (read) await read();
      const presentation = allow ? {pluginId,version,purpose:'TEST',packageHash,permissions:['ui.conversation_surface']} : null;
      return encode({requestId,conversationId:group,revision:4,presentation});
    }
    return encode({requestId,packageHash,package:pkg});
  });
  const host = new SurfaceHost(surface,v=>views.push(v),(binding,signal,loaded,failed)=>{
    assert(mounts.every(prior=>prior.signal.aborted));
    mounts.push({binding,signal,loaded,failed});
  });
  await host.open(group);
  assert.equal(views.at(-1).reason,'loading');
  mounts[0].loaded();
  await host.refresh();
  assert.equal(mounts.length,1);
  assert.equal(views.at(-1).reason,'custom');
  allow=false;
  await host.refresh();
  assert(mounts[0].signal.aborted);
  assert.equal(views.at(-1).reason,'no-selection');
  assert.equal(views.at(-1).revision,4n);
  allow=true;
  await host.preferDefault(group,true);
  host.close();
  await host.open(group);
  assert.equal(views.at(-1).reason,'explicit-default');
  assert.equal(mounts.length,1);
  await host.preferDefault(group,false);
  mounts[0].loaded();
  mounts[0].failed('late');
  assert.equal(views.at(-1).reason,'loading');
  mounts[1].loaded();
  mounts[1].failed('renderer');
  assert(mounts[1].signal.aborted);
  assert.equal(views.at(-1).reason,'renderer');
  assert(!views.at(-1).checked);
  request=positive[0].request;
  await host.open(group);
  assert.equal(views.at(-1).reason,'declarative');
  read=()=>{throw new SurfaceFailure('http-403');};
  await host.refresh();
  assert.equal(views.at(-1).reason,'http-403');
  assert(!views.at(-1).checked);
  const bug = new Error('late transport bug'), held = Promise.withResolvers();
  read=()=>held.promise;
  const pending=host.open(group);
  host.retire();
  held.reject(bug);
  await assert.rejects(pending,e=>e===bug);
  assert.equal(surface.current,undefined);
}

async function history() {
  for (const {response} of reads.filter(x=>x.response?.seq)) {
    const {conversationId,messageId,seq,plugin}=response;
    const row={conversationId,messageId,seq,text:plugin?.fallbackText??'old fixture'};
    const get = patch => async (actor,path) => {
      const url=new URL(path,'https://fixture.invalid');
      assert.equal(actor,actorId);
      assert.equal(url.pathname,'/v1/conversations/'+conversationId+'/messages/'+messageId+'/plugin-history');
      return encode({...response,requestId:url.searchParams.get('requestId'),...patch});
    };
    const read = patch=>readHistory(get(patch),actorId,row,new AbortController().signal);
    assert.deepEqual(await read(),plugin);
    for (const key of ['conversationId','messageId','requestId']) {
      await assert.rejects(read({[key]:crypto.randomUUID()}),{reason:'binding'});
    }
    await assert.rejects(read({seq:seq+1}),{reason:'binding'});
    if (plugin) {
      for (const patch of [{fallbackText:'changed'}, {rendererRef:''}, {pluginVersion:''}, {pluginId:0}]) {
        await assert.rejects(read({plugin:{...plugin,...patch}}),{reason:'reference'});
      }
    }
    const cancelled = new AbortController();
    const pending = readHistory(get(),actorId,row,cancelled.signal);
    cancelled.abort();
    await assert.rejects(pending,{name:'AbortError'});
  }
}

async function adapters() {
  const {ChatSurface}=require(join(process.argv[2],'web/src/application/surface.js'));
  const {DesktopSurface}=require(join(process.argv[2],'desktop/src/application/ui/surface.js'));
  const {presentationReader}=require(join(process.argv[2],'desktop/src/application/ui/native.js'));
  const {before}=require('../../../contracts/fixtures/group/poll.json');
  const {conversationId:group,messageId,pluginId,version,purpose,packageHash,rendererHash}=before;
  const selection={pluginId,version,purpose,packageHash};
  const endpoint='https://fixture.invalid',path='/v1/groups/'+group+'/messages/'+messageId+'/poll';
  const signal=new AbortController().signal,loadId='a'.repeat(64);
  const web=new ChatSurface(actorId,{
    async resource(url,token,limit,scope,method,raw){
      assert.equal(url,path+'/loads');
      assert.equal(token,'token');
      assert.equal(scope,signal);
      assert.equal(method,'POST');
      const {requestId,...rest}=JSON.parse(raw);
      assert.deepEqual(rest,{...selection,loadId,revision:before.revision,rendererHash});
      return encode({requestId,loadId});
    }
  },()=>'token',assert.fail,assert.fail);
  web.host.authorize=async scope=>scope===signal;
  const binding={group,messageId,revision:BigInt(before.revision),selection,bundle:{entry:rendererHash}};
  await web.bind(binding,loadId,signal);
  web.host.authorize=async()=>false;
  await assert.rejects(web.bind(binding,loadId,signal),{reason:'authorization-changed'});
  const session={userId:actorId,sessionId:crypto.randomUUID(),sessionEpoch:1n,accessToken:'token'};
  const vote={choice:0,requestId:crypto.randomUUID()};
  const pending=new Map([[path,vote]]);
  const app=new DesktopSurface(endpoint,session,assert.fail,[group],pending);
  for (const changed of [{sessionEpoch:2n},{sessionId:group},{userId:messageId}])
    assert.equal(app.resumeFor(endpoint,{...session,...changed}),undefined);
  assert.equal(app.resumeFor('https://other.invalid',session),undefined);
  const held=app.resumeFor(endpoint,{...session,accessToken:'new'});
  app.retire();
  assert.equal(pending.size,0);
  assert.deepEqual(held.pending.get(path),vote);
  assert.deepEqual(held.defaults,[group]);
  globalThis.window={__TAURI_INTERNALS__:{invoke:async (command,request)=>{
    assert.equal(command,'native_https');
    assert.equal(request.url,endpoint+path);
    assert.equal(request.method,'POST');
    assert.equal(request.headers.authorization,'Bearer token');
    assert.equal(request.headers['content-type'],'application/json');
    assert(!Object.hasOwn(request,'responseLimit'));
    assert.deepEqual(request.body,[...encode(vote)]);
    return [200,{'cache-control':'no-store','content-type':'application/json'},[123,125]];
  }}};
  try {
    const send=presentationReader(endpoint,session);
    assert.deepEqual(await send(actorId,path,16384,signal,JSON.stringify(vote)),encode({}));
    await assert.rejects(send(group,path,16384,signal,JSON.stringify(vote)),{reason:'account'});
  } finally { delete globalThis.window; }
}

// Both gateways return an empty, no-store 502 when the upstream reply is lost.
async function gatewayFailure(client,path,body,signal) {
  const endpoint='https://fixture.invalid',headers={'cache-control':'no-store'};
  if(client==='WEB') {
    const {Http}=require(join(process.argv[2],'web/src/application/http.js'));
    const http=new Http(endpoint,async()=>new Response(null,{status:502,headers}));
    return http.resource(path,'token',16384,signal,'POST',body);
  }
  const {presentationReader}=require(join(process.argv[2],'desktop/src/application/ui/native.js'));
  const send=presentationReader(endpoint,{userId:actorId,accessToken:'token'});
  globalThis.window={__TAURI_INTERNALS__:{invoke:async()=>[502,headers,[]]}};
  try { return await send(actorId,path,16384,signal,body); }
  finally { delete globalThis.window; }
}

async function polls(client) {
  const {Polls,pollPath,pollStatus}=compiled('poll');
  const {translate}=require(join(process.argv[2],client.toLowerCase(),'src/ui/i18n/resources.js'));
  const {timers}=require('node:test').mock;
  const unconfirmed='投票结果未确认', loadFailed='互动视图加载失败', unavailable='互动视图不可用，已保留原文。';
  const {before,sync}=require('../../../contracts/fixtures/group/poll.json');
  const {request}=require('../../../contracts/fixtures/registry/poll-v2.2.json');
  const {conversationId:group,messageId}=before;
  const target={group,messageId,reference:{pluginId:before.pluginId,pluginVersion:before.version,
    fallbackText:sync.content.text,rendererRef:before.rendererHash}};
  const path=pollPath(group,messageId);
  const votes=[],views=[],mounts=[],failures=[];
  let patch={},revoked=false,post,registry=0,reads=0,readDeadline=0,readFailure;
  const get=async (actor,url,limit,signal)=>{
    assert.equal(actor,actorId);
    assert.equal(signal.aborted,false);
    const {pathname,searchParams}=new URL(url,'https://host.invalid');
    const requestId=searchParams.get('requestId');
    if(pathname.endsWith('/presentation')) {
      // A group is allowed to have no configured surface.
      return encode({requestId,conversationId:group,revision:10,presentation:null});
    }
    if(pathname===path){
      reads++;
      if(readDeadline) {
        timers.tick(readDeadline);
        signal.throwIfAborted();
      }
      assert.deepEqual([...searchParams.keys()],['requestId']);
      if(revoked)throw new SurfaceFailure('http-403');
      if(readFailure)throw new SurfaceFailure(readFailure);
      return encode({...before,requestId,...patch});
    }
    registry++;
    assert.equal(pathname,'/v1/conversations/'+group+'/registry/'+before.pluginId+'/'+before.version);
    assert.equal(searchParams.get('purpose'),before.purpose);
    assert.equal(searchParams.get('expectedHash'),before.packageHash);
    return encode({...request,requestId});
  };
  const api=new Polls(client,actorId,get,async (endpoint,body,scope)=>{
    assert.equal(endpoint,path);
    const vote=JSON.parse(body);
    assert.deepEqual(Object.keys(vote).sort(),['choice','requestId']);
    votes.push(vote);
    return post(vote,scope);
  });
  const surface=new ConversationSurface(client,actorId,get);
  const host=new SurfaceHost(surface,v=>views.push(v),(binding,signal,loaded,failed)=>{
    assert(mounts.every(old=>old.signal.aborted));
    assert.equal(binding.messageId,messageId);
    assert.equal(binding.revision,1n);
    assert.equal(binding.bundle.entry,before.rendererHash);
    assert(binding.bundle.files.every(file=>file.path.startsWith('ui/')));
    mounts.push({signal,loaded,failed});
  },api);
  const signal=new AbortController().signal;
  for (patch of [{requestId:group},{messageId:group},{conversationId:messageId},{version:'1.0.0'},
      {rendererHash:'1'.repeat(64)},{pluginId:actorId},{poll:1},{counts:[1,-1]},{counts:[0]},
      {question:'\ud800'},{options:['a','a']},{options:['a','b','c']},{ownVote:'COUNTED'},
      {ownVote:'pending'},{revision:0},{revision:9007199254740992},{canVote:1}]) {
    await assert.rejects(api.load(target,signal));
  }
  assert.equal(registry,0);
  patch={};
  const initialReads=reads;
  await host.preferDefault(group,true);
  const current=()=>views.at(-1).poll;
  const failed=(reason,text)=>{
    const failure=failures.pop();
    assert.equal(failure.reason,reason);
    assert.equal(translate('zh-CN',failure.status),text);
    assert.equal(current(),undefined);
    assert.equal(target.reference.fallbackText,sync.content.text);
    assert(mounts.every(view=>view.signal.aborted));
  };
  const open=async()=>{
    const details=new AbortController();
    await host.inspect(target,details.signal,failure=>failures.push(failure));
    assert.equal(current(),undefined);
    const view=mounts.at(-1);
    assert.equal(view.signal.aborted,false);
    assert.equal(await host.authorize(signal),false);
    assert(await host.authorize(view.signal));
    view.loaded();
    return details;
  };
  let details=await open();
  assert.equal(reads-initialReads,3);
  assert.equal(pollStatus(current()),'poll.choose');
  await host.confirm(current());
  host.choose(current(),1);
  assert.equal(votes.length,0);
  assert.equal(pollStatus(current()),'poll.selected');
  const chosen=current();
  const lost=(vote,scope)=>gatewayFailure(client,path,JSON.stringify(vote),scope);
  post=()=>{throw new SurfaceFailure('http-503');};
  await Promise.all([host.confirm(chosen),host.confirm(chosen)]);
  assert.equal(current(),undefined);
  assert(mounts.at(-1).signal.aborted);
  failed('http-503',unconfirmed);
  assert.equal(votes.length,1);
  details.abort();
  assert(mounts.at(-1).signal.aborted);
  assert.equal(current(),undefined);
  await host.confirm(chosen);
  details=await open();
  assert.equal(current().state,'unconfirmed');
  host.choose(current(),0);
  assert.equal(current().choice,1);
  post=({requestId})=>{
    patch={ownVote:'ACCEPTED',canVote:false};
    return encode({requestId,conversationId:group,messageId,status:'ACCEPTED'});
  };
  await host.confirm(current());
  assert.equal(votes.length,2);
  assert.deepEqual(votes[0],votes[1]);
  assert.equal(pollStatus(current()),'poll.accepted');
  assert.deepEqual(current().data.counts,[0,0]);
  patch={ownVote:'COUNTED',canVote:false,counts:[0,1]};
  await host.refresh();
  assert.equal(pollStatus(current()),'poll.counted');
  assert.deepEqual(current().data.counts,[0,1]);
  assert.equal(api.pending.size,0);
  revoked=true;
  await host.notify(group);
  assert.equal(current(),undefined);
  assert(mounts.at(-1).signal.aborted);
  failed('http-403',unavailable);
  mounts.at(-1).loaded();
  assert.equal(current(),undefined);
  assert(surface.isDefault(group));
  revoked=false;
  patch={};
  await open();
  host.choose(current(),0);
  patch={canVote:false};
  await host.confirm(current());
  assert.equal(votes.length,2);
  assert.equal(pollStatus(current()),'poll.readOnly');
  patch={revision:2};
  await host.refresh();
  failed('authorization-changed',loadFailed);
  assert.equal(current(),undefined);
  patch={};
  await open();
  host.choose(current(),0);
  post=()=>encode({requestId:group,conversationId:group,messageId,status:'ACCEPTED'});
  await host.confirm(current());
  failed('vote-receipt',unconfirmed);
  assert(mounts.at(-1).signal.aborted);
  assert.equal(current(),undefined);
  await open();
  assert.equal(current().state,'unconfirmed');

  // A retained request is not evidence that a new POST has started.
  readFailure='http-502';
  await host.confirm(current());
  failed('http-502',loadFailed);
  assert.equal(votes.length,3);
  readFailure=undefined;
  await open();
  timers.enable({apis:['setTimeout']});
  try {
    readDeadline=20000;
    await host.confirm(current());
    failed('timeout',loadFailed);
    readDeadline=15000;
    await host.inspect(target,signal,failure=>failures.push(failure));
    failed('timeout',loadFailed);
    assert.equal(votes.length,3);
    readDeadline=0;
    await open();
    post=()=>timers.tick(20000);
    await host.confirm(current());
    failed('timeout',unconfirmed);
  } finally { timers.reset(); }

  for(const [reason,text,reply] of [
    ['http-502',unconfirmed,lost],
    ['http-504',unconfirmed,()=>{throw new SurfaceFailure('http-504');}],
    ['http-204',unconfirmed,()=>{throw new SurfaceFailure('http-204');}],
    ['http-502',unconfirmed,({requestId})=>{
      readFailure='http-502';
      return encode({requestId,conversationId:group,messageId,status:'ACCEPTED'});
    }],
    ['poll-count',unconfirmed,({requestId})=>{
      patch={counts:[0,9007199254740992]};
      return encode({requestId,conversationId:group,messageId,status:'ACCEPTED'});
    }],
    ['http-500',loadFailed,()=>{throw new SurfaceFailure('http-500');}],
    ['wire',unconfirmed,()=>encode({})],
    ['transport',unconfirmed,()=>{throw new SurfaceFailure('transport');}],
    ['vote-progress',unconfirmed,({requestId})=>encode({requestId,conversationId:group,messageId,status:'ACCEPTED'})],
    ['http-400',loadFailed,()=>{throw new SurfaceFailure('http-400');}],
    ['http-403',unavailable,()=>{throw new SurfaceFailure('http-403');}]
  ]){
    await open();
    assert.equal(current().state,'unconfirmed');
    post=reply;
    await host.confirm(current());
    failed(reason,text);
    readFailure=undefined;
    patch={};
  }
  await open();
  const bug=new Error('unexpected control failure');
  post=()=>{throw bug;};
  await assert.rejects(host.confirm(current()),error=>error===bug);
  failed('failed',loadFailed);
  assert.equal(current(),undefined);
  assert(mounts.at(-1).signal.aborted);
  await open();
  post=()=>{throw new SurfaceFailure('http-409');};
  await host.confirm(current());
  await host.refresh();
  assert.equal(pollStatus(current()),'poll.conflict');
  await host.confirm(current());
  assert.equal(translate('zh-CN',pollStatus(current())),'投票与先前的请求冲突');
  assert.equal(votes.length,17);
  for (const vote of votes.slice(3)) assert.deepEqual(vote,votes[2]);
  // An authorized read can settle the ballot without any further POST.
  patch={ownVote:'COUNTED',canVote:false,counts:[1,0]};
  await open();
  assert.equal(api.pending.size,0);
  patch={};
  await open();
  host.choose(current(),1);
  post=lost;
  await host.confirm(current());
  failed('http-502',unconfirmed);
  assert.equal(api.pending.size,1);
  patch={ownVote:'COUNTED',canVote:false,counts:[0,1]};
  await open();
  assert.equal(pollStatus(current()),'poll.counted');
  assert.equal(api.pending.size,0);
  await host.confirm(current());
  assert.equal(votes.length,18);
  assert.equal(failures.length,0);
  host.retire();
}

(async()=>{
  for (const android of [false, true]) {
    await fixedLoader(android, false);
    await fixedLoader(android, true);
  }
  console.log('PASS Web and Android network capabilities locked before entry or load rejected');
  for (const client of ['WEB','DESKTOP']) await exercise(client);
  await history();
  await adapters();
  for (const client of ['WEB','DESKTOP']) await polls(client);
  console.log('PASS signed poll identity, single guest, trusted confirmation, replay, live grant change and revocation');
  console.log('PASS signed host selection, live revalidation, retirement, failure and bound historical references');
})();
