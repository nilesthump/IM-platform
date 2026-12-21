// Exercise the compiled SDK with real signed vectors. Only in-memory test
// inputs are re-signed so malformed entries reach checks beyond the signature.
const assert = require('node:assert/strict');
const {createHash, generateKeyPairSync, sign} = require('node:crypto');
const {join} = require('node:path');
const compiled = name => require(join(process.argv[2], 'shared', name + '.js'));
const {ConversationSurface} = compiled('plugin-sdk/src/surface');
const {WireFailure, parse} = compiled('protocol-sdk/src/send/wire');
const {positive} = require('../../../contracts/fixtures/registry/surface-v2.1.json');
const [declarative, custom, business] = positive.map(v => v.request);
const actor = crypto.randomUUID(), group = crypto.randomUUID();
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const canonical = value => JSON.stringify(value, (_, v) =>
  v && typeof v === 'object' && !Array.isArray(v)
    ? Object.fromEntries(Object.keys(v).sort().map(key => [key, v[key]])) : v);
const encoded = value => new TextEncoder().encode(JSON.stringify(value));

function resign(input, edit) {
  const {publicKey, privateKey} = generateKeyPairSync('ed25519');
  const pkg = structuredClone(input.package);
  const {manifest, files, payloads} = pkg;
  manifest.signerKey = publicKey.export({type:'spki', format:'der'}).subarray(-32).toString('base64');
  edit(pkg, (path, bytes) => {
    const index = files.findIndex(file => file.path === path);
    files[index].sha256 = digest(bytes);
    payloads[index].base64 = Buffer.from(bytes).toString('base64');
  });
  pkg.signature = sign(null, Buffer.from(canonical({files, manifest})), privateKey).toString('base64');
  return {package: pkg, packageHash: digest(canonical(pkg))};
}

function session(client, input = declarative) {
  const state = {input, revision: 1, snapshots: 0, fetches: 0, requests: new Set()};
  state.host = new ConversationSurface(client, actor, async (account, path, limit, signal) => {
    assert.equal(account, actor);
    assert.equal(signal.aborted, false);
    const url = new URL(path, 'https://host.invalid');
    const requestId = url.searchParams.get('requestId');
    assert.match(requestId, /^[0-9a-f-]{36}$/);
    assert(!state.requests.has(requestId));
    state.requests.add(requestId);
    const {packageHash, package: pkg} = state.input;
    const {pluginId, version} = pkg.manifest;
    if (url.pathname === '/v1/groups/' + group + '/presentation') {
      state.snapshots++;
      assert.equal(limit, 16384);
      assert.deepEqual([...url.searchParams.keys()], ['requestId']);
      const presentation = state.revoked ? null : {pluginId, version, packageHash, purpose:'TEST', permissions:['ui.conversation_surface']};
      const reply = {requestId, conversationId: group, revision: state.revision, presentation};
      return state.snapshot ? state.snapshot(reply, signal) : encoded(reply);
    }
    state.fetches++;
    assert.equal(limit, 8388608);
    assert.equal(url.pathname, '/v1/conversations/' + group + '/registry/' + pluginId + '/' + version);
    assert.deepEqual([...url.searchParams], [['requestId', requestId], ['purpose', 'TEST'], ['expectedHash', packageHash]]);
    const reply = {requestId, packageHash, package: pkg};
    return state.fetch ? state.fetch(reply) : encoded(reply);
  });
  return state;
}

async function refused(input, reason, options = {}) {
  const state = Object.assign(session('WEB', input), options);
  await assert.rejects(state.host.open(group), error =>
    reason === 'wire' ? error instanceof WireFailure : error.reason === reason);
  assert.equal(state.host.current.reason, reason);
  assert.equal(state.host.current.checked, undefined);
}

async function abortReentry(client) {
  const closed = session(client);
  let reopen;
  closed.snapshot = (reply, signal) => {
    signal.addEventListener('abort', () => { reopen = closed.host.open(group); }, {once:true});
    return encoded(reply);
  };
  const opening = closed.host.open(group);
  closed.host.close();
  assert(reopen);
  await Promise.all([opening, reopen]);
  assert.equal(closed.host.current, undefined);
  assert.equal(closed.snapshots, 1);
  assert.equal(closed.fetches, 0);

  for (const stop of ['retire', 'close', 'default']) {
    const state = session(client), host = state.host;
    const held = Promise.withResolvers();
    let nested;
    state.snapshot = async (reply, signal) => {
      if (state.snapshots === 1) {
        signal.addEventListener('abort', () => { nested = host.open(group); }, {once:true});
        await held.promise;
      }
      return encoded(reply);
    };
    const first = host.open(group);
    const next = host.open(group);
    assert(nested);
    if (stop === 'default') host.preferDefault(group, true);
    else host[stop]();
    assert.equal(host.current, undefined);
    held.resolve();
    await Promise.all([first, next, nested]);
    assert.equal(host.current, undefined);
    assert.equal(state.fetches, 0);
    assert.equal(state.snapshots, 2);
    if (stop === 'default') {
      await host.open(group);
      assert.equal(host.current.reason, 'explicit-default');
      assert.equal(state.fetches, 0);
    }
  }
}

async function checks() {
  assert.throws(() => parse('null'), WireFailure);
  assert.equal(parse('1.1e1'), 11n);
  for (const client of ['WEB', 'DESKTOP']) {
    await abortReentry(client);
    const s = session(client), host = s.host;
    await host.open(group);
    assert.deepEqual(host.current.checked, {kind: 'declarative', view: {component:'stack', direction:'column',
      gap:'small', children:[{component:'text', text:'消息', tone:'emphasis'}]}});
    assert.equal(s.snapshots, 2);
    assert.equal(host.current.selection.version, '1.1.0');
    s.revoked = true;
    const refreshing = host.open(group);
    assert(!host.current.checked);
    await refreshing;
    assert.equal(host.current.reason, 'no-selection');
    assert.equal(host.current.revision, 1n);
    assert.equal(s.fetches, 1);
    s.revoked = false;
    s.input = custom;
    s.revision = 2;
    host.preferDefault(group, true);
    await host.open(group);
    assert.equal(host.current.reason, 'explicit-default');
    assert.equal(s.fetches, 1);
    host.preferDefault(group, false);
    await host.open(group);
    assert.deepEqual(host.current.checked, {kind:'custom'});
    const {bundle} = host.current;
    const files = custom.package.files.filter(f => !f.path.endsWith('.txt'));
    assert.equal(bundle.entry, files.find(f => f.path === 'ui/render.bundle.js').sha256);
    assert.equal(bundle.style, files.find(f => f.path === 'ui/render.css')?.sha256 ?? null);
    assert.deepEqual(bundle.images, files.filter(f => f.path.endsWith('.bmp')).map(f => f.sha256));
    assert.deepEqual(bundle.files.map(f => f.path), files.map(f => f.path));
    for (const file of bundle.files) {
      assert.equal(file.sha256, digest(file.bytes));
      assert.equal(Buffer.from(file.bytes).toString('base64'), custom.package.payloads.find(p => p.path === file.path).base64);
    }
    s.revision = 1;
    await assert.rejects(host.open(group), {reason:'stale'});
    assert(!host.current.checked);
    s.revision = 2;
    s.fetch = reply => { s.revoked = true; return encoded(reply); };
    await host.open(group);
    assert.equal(host.current.reason, 'authorization-changed');
    assert(!host.current.checked);

    s.revoked = false;
    const started = Promise.withResolvers(), late = Promise.withResolvers();
    s.fetch = reply => { started.resolve(reply); return late.promise; };
    const pending = host.open(group);
    const reply = await started.promise;
    s.revoked = true;
    await host.open(group);
    late.resolve(encoded(reply));
    await pending;
    assert.equal(host.current.reason, 'no-selection');
    const bug = new Error('transport implementation failure');
    s.snapshot = () => { host.retire(); throw bug; };
    await assert.rejects(host.open(group), e => e === bug);
    assert.equal(host.current, undefined);
    await assert.rejects(host.open(group), {reason:'retired'});
  }

  const zero = session('WEB');
  zero.revoked = true;
  zero.revision = 0;
  await zero.host.open(group);
  assert.equal(zero.host.current.revision, 0n);
  assert.equal(zero.fetches, 0);
  for (const value of ['-0', '1.0', '1e0', '1,"revision":1']) {
    await refused(declarative, 'wire', {snapshot: reply =>
      Buffer.from(JSON.stringify(reply).replace('"revision":1', '"revision":' + value))});
  }
  await refused(declarative, 'revision', {revision:9007199254740992});
  await refused(declarative, 'binding', {snapshot: r => encoded({...r, conversationId: actor})});
  await refused(declarative, 'grant', {snapshot: r => { r.presentation.permissions.push('action.ui'); return encoded(r); }});
  await refused(declarative, 'binding', {fetch: r => encoded({...r, requestId: actor})});
  await refused(declarative, 'hash', {input: {...declarative, packageHash: '0'.repeat(64)}});
  await refused(declarative, 'size', {fetch: () => new Uint8Array(8388609)});
  await refused(declarative, 'utf8', {fetch: () => Uint8Array.of(0xff)});
  // ADR-0022 admits signed BUSINESS pairs under their exact authority.
  // Pure UI with a forged type and unpaired packages remain rejected.
  const poll = require('../../../contracts/fixtures/registry/poll-v2.2.json');
  for (const platform of ['WEB','DESKTOP']) {
    for (const input of [business,poll.withSurface]) {
      const {host} = session(platform,input);
      await host.open(group);
      const {checked,bundle} = host.current;
      assert.equal(checked.kind,'custom');
      assert.deepEqual(bundle.files.map(f=>f.path),input.package.files
        .filter(f=>f.role!=='BACKEND'&&!f.path.endsWith('.txt')).map(f=>f.path));
    }
  }
  await refused(poll.request,'permissions');
  await refused(resign(custom,p=>{p.manifest.executionType='BUSINESS';}),'wire');
  await refused(resign(business,p=>{p.files.shift();p.payloads.shift();}),'backend');
  await refused(resign(business,p=>{p.files[0].role='RESOURCE';}),'role');
  for (const malformed of ['','0000000001000000','0061736d010000000101','0061736d0100000001000100',
      '0061736d010000000d00','0061736d0100000001ffffffff10','0061736d0100000001000c000b000a00']) {
    await refused(resign(business,(_,put)=>put('backend/plugin.wasm',Buffer.from(malformed,'hex'))),'backend');
  }
  await refused(resign(business,p=>{p.manifest.permissions.push('event.poll.vote');}),'manifest');
  await refused(resign(poll.withSurface,p=>{p.manifest.permissions.splice(2,1);}), 'permissions');
  await refused(resign(poll.withSurface,p=>{p.manifest.minimumHostApi='1.1';}), 'compatibility');
  await refused(resign(poll.withSurface,p=>{p.manifest.slots.splice(0,1);}), 'permissions');
  for (const [edit, reason] of [
    [p => {p.signature = Buffer.alloc(64).toString('base64');}, 'signature'],
    [p => {p.payloads[0].base64 = 'AA==';}, 'file-hash'],
    [p => {p.payloads[0].base64 = 'AB==';}, 'base64'],
  ]) {
    const pkg = structuredClone(declarative.package);
    edit(pkg);
    await refused({package:pkg, packageHash:digest(canonical(pkg))}, reason);
  }
  for (const [input, edit, reason] of [
    [custom, p => {p.manifest.csp += ';';}, 'csp'],
    [custom, (_, put) => put('ui/render.css', '@import "outside";'), 'css'],
    [custom, (_, put) => put('ui/render.bundle.js', '  '), 'entry'],
    [declarative, p => {p.manifest.platforms = ['DESKTOP'];}, 'compatibility'],
    [declarative, p => {p.manifest.minimumHostApi = '1.0';}, 'compatibility'],
    [declarative, p => {p.manifest.permissions.pop();}, 'permissions'],
    [declarative, p => {p.manifest.slots.pop();}, 'permissions'],
    [declarative, p => {p.manifest.rendererEntry = '../escape';}, 'entry'],
    [declarative, p => {p.files.reverse(); p.payloads.reverse();}, 'inventory'],
    [declarative, p => {p.files[0].role = 'BACKEND';}, 'role'],
    [declarative, (_, put) => put('ui/assets/icon.bmp', 'BM'), 'bitmap'],
    [declarative, (_, put) => put('ui/assets/title.txt', Buffer.alloc(1048577)), 'size'],
    [declarative, (_, put) => put('ui/view.json', '{"component":"text","text":"x","text":"y"}'), 'wire'],
    [declarative, (_, put) => put('ui/view.json', '{"component":"text","text":"x","html":true}'), 'wire'],
    [declarative, (_, put) => put('ui/view.json', '{"component":"text","text":"\\ud800"}'), 'literal'],
  ]) await refused(resign(input, edit), reason);

  const literal = session('WEB', resign(declarative, (_, put) =>
    put('ui/view.json', '{"component":"text","text":"<script>literal</script>"}')));
  await literal.host.open(group);
  assert.deepEqual(literal.host.current.checked.view, {component:'text', text:'<script>literal</script>', tone:'normal'});
  console.log('PASS Web/Desktop shared signed surface preflight, independent grants, retirement and rejection cases');
}
checks().catch(error => { console.error(error); process.exitCode = 1; });
