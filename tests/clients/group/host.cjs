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

(async()=>{
  for (const android of [false, true]) {
    await fixedLoader(android, false);
    await fixedLoader(android, true);
  }
  console.log('PASS Web and Android network capabilities locked before entry or load rejected');
  for (const client of ['WEB','DESKTOP']) await exercise(client);
  await history();
  console.log('PASS signed host selection, live revalidation, retirement, failure and bound historical references');
})();
