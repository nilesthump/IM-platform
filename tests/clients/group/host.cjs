const assert = require('node:assert/strict');
const {join} = require('node:path');
const compiled = file => require(join(process.argv[2], 'shared/plugin-sdk/src', file+'.js'));
const {ConversationSurface} = compiled('surface');
const {SurfaceHost} = compiled('host');
const {SurfaceFailure} = compiled('preflight');
const {readHistory} = compiled('history');
const {positive} = require('../../../contracts/fixtures/registry/surface-v2.1.json');
const {reads, actorId} = require('../../../contracts/fixtures/sync-plugin/history.json');
const encode = data => new TextEncoder().encode(JSON.stringify(data));
const group = crypto.randomUUID();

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
  for (const client of ['WEB','DESKTOP']) await exercise(client);
  await history();
  console.log('PASS signed host selection, live revalidation, retirement, failure and bound historical references');
})();
