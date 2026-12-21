// Offline contract oracle. Keys and bytes in golden.json are public test data.
import assert from 'node:assert/strict';
import { createHash, createPublicKey, verify } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const read = path => JSON.parse(readFileSync(new URL(path, import.meta.url), 'utf8'));
const schema = read('./registry-v2.schema.json');
const surfaceSchema = read('./registry-v2.1.schema.json');
const surfacePolicy = read('./registry-policy-v2.1.json');
const pollSchema = read('./registry-v2.2.schema.json');
const pollPolicy = read('./registry-policy-v2.2.json');
const grantSchema = read('./instance-grants-v2.schema.json');
const legacySchema = read('./v1.schema.json');
const policy = read('./registry-policy-v2.json');
const fixture = read('../fixtures/registry/golden.json');
const api = read('../http/registry.openapi.json');
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
class Invalid extends Error {}
function requireInput(ok, reason) {
    if (!ok) throw new Invalid(reason);
}

// Every signed property name is ASCII; validated signed values have no numbers.
// JSON.stringify uses ECMAScript string serialization. Never sort array elements.
function canonical(value) {
    if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
    if (value !== null && typeof value === 'object') {
        return '{' + Object.keys(value).sort().map(key =>
            JSON.stringify(key) + ':' + canonical(value[key])).join(',') + '}';
    }
    return JSON.stringify(value);
}

function utf8(bytes) {
    try {
        return new TextDecoder('utf-8', {fatal: true, ignoreBOM: true}).decode(bytes);
    } catch (e) {
        if (e.code === 'ERR_ENCODING_INVALID_ENCODED_DATA') throw new Invalid('utf8', {cause: e});
        throw e;
    }
}

function strictJSON(bytes) {
    const text = utf8(bytes);
    let value;
    try {
        value = JSON.parse(text);
    } catch (e) {
        if (e instanceof SyntaxError) throw new Invalid('json', {cause: e});
        throw e;
    }
    // Parse keys as JSON strings so escaped spellings compare by decoded value.
    // Syntax has already been validated. Braces inside strings are never tokens.
    const objects = [];
    for (const match of text.matchAll(/"(?:\\[\s\S]|[^"\\])*"([ \t\r\n]*:)?|[{}]/g)) {
        const token = match[0];
        if (token === '{') objects.push(new Set());
        else if (token === '}') objects.pop();
        else {
            const string = JSON.parse(match[1] ? token.slice(0, -match[1].length) : token);
            requireInput(!/[\uD800-\uDFFF]/u.test(string), 'unicode');
            if (match[1]) {
                requireInput(!objects.at(-1).has(string), 'duplicate field');
                objects.at(-1).add(string);
            }
        }
    }
    return value;
}

function matches(value, shape, root = schema) {
    if (shape.$ref) {
        const [document, pointer] = shape.$ref.split('#/');
        const roots = {'v1.schema.json':legacySchema,'registry-v2.schema.json':schema,
            'registry-v2.1.schema.json':surfaceSchema,'registry-v2.2.schema.json':pollSchema};
        if (document) root = roots[document.replace(/^\.\//,'')];
        assert.ok(root && pointer, 'unresolved schema reference '+shape.$ref);
        const target = pointer.split('/').reduce((node,key) => node[key],root);
        return matches(value, target, root);
    }
    if (shape.oneOf) return shape.oneOf.filter(s => matches(value, s, root)).length === 1;
    if ('const' in shape && value !== shape.const) return false;
    if (shape.enum && !shape.enum.includes(value)) return false;
    if (shape.type === 'object') {
        if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
        if (shape.required?.some(k => !Object.hasOwn(value, k))) return false;
        return Object.entries(value).every(([k,v]) => shape.properties && Object.hasOwn(shape.properties,k)
            ? matches(v, shape.properties[k], root) : shape.additionalProperties !== false);
    }
    if (shape.type === 'array') {
        return Array.isArray(value) && value.length >= (shape.minItems ?? 0) && value.length <= (shape.maxItems ?? Infinity)
            && (!shape.uniqueItems || new Set(value.map(canonical)).size === value.length)
            && value.every(v => matches(v, shape.items, root));
    }
    if (shape.type === 'string') {
        if (typeof value !== 'string' || /[\uD800-\uDFFF]/u.test(value)) return false;
        if (shape.format === 'uuid' && !matches(value,schema.$defs.Uuid)) return false;
        const n = [...value].length;
        return n >= (shape.minLength ?? 0) && n <= (shape.maxLength ?? Infinity)
            && (!shape.pattern || new RegExp(shape.pattern, 'u').exec(value)?.[0] === value);
    }
    return true;
}

function base64(text) {
    const bytes = Buffer.from(text, 'base64');
    requireInput(bytes.toString('base64') === text, 'base64');
    return bytes;
}

function checkBitmap(bytes) {
    requireInput(bytes.length >= 54 && bytes.toString('latin1', 0, 2) === 'BM', 'bitmap');
    const u32 = offset => bytes.readUInt32LE(offset);
    const w = u32(18), h = u32(22);
    const pixels = h * 4 * Math.ceil(w * 3 / 4);
    requireInput(w >= 1 && w <= 1024 && h >= 1 && h <= 1024
        && u32(2) === bytes.length && u32(6) === 0 && u32(10) === 54 && u32(14) === 40
        && bytes.readUInt16LE(26) === 1 && bytes.readUInt16LE(28) === 24 && u32(30) === 0
        && [0, pixels].includes(u32(34)) && u32(46) === 0 && u32(50) === 0
        && bytes.length === 54 + pixels, 'bitmap');
}

function checkWasm(bytes) {
    requireInput(bytes.subarray(0,8).equals(Buffer.from('0061736d01000000','hex')), 'wasm');
    let offset = 8;
    let lastSection = 0;
    // DataCount precedes Code and Data. Custom sections are repeatable.
    while (offset < bytes.length) {
        const id = bytes[offset++];
        const rank = id === 12 ? 9.5 : id;
        requireInput(id <= 12 && (id === 0 || rank > lastSection), 'wasm section');
        if (id !== 0) lastSection = rank;
        let length = 0;
        for (let i = 0; ; i++) {
            requireInput(offset < bytes.length && i < 5, 'wasm section');
            const octet = bytes[offset++];
            requireInput(i !== 4 || octet <= 15, 'wasm section');
            length += (octet & 127) * 2 ** (7*i);
            if (octet < 128) break;
        }
        requireInput(length <= bytes.length - offset, 'wasm section');
        offset += length;
    }
}

function checkContent(path, bytes, manifest) {
    if (path === manifest.backendEntry) {
        checkWasm(bytes);
        return 'BACKEND';
    }
    if (path.endsWith('.bmp')) {
        checkBitmap(bytes);
        return 'RESOURCE';
    }
    const text = utf8(bytes);
    requireInput(!/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/u.test(text), 'text content');
    if (path === manifest.rendererEntry) {
        if (manifest.executionType === 'DECLARATIVE_UI') {
            requireInput(matches(strictJSON(bytes), schema.$defs.View), 'view');
        } else requireInput(text.trim().length > 0, 'renderer');
        return 'RENDERER';
    }
    if (path === 'ui/render.css') {
        const css = /^[ \t\r\n]*(?:\.[a-z][a-z0-9-]{0,47}[ \t\r\n]*\{[ \t\r\n]*(?:(?:background-color|color)[ \t\r\n]*:[ \t\r\n]*#[a-fA-F0-9]{6}[ \t\r\n]*;[ \t\r\n]*)+\}[ \t\r\n]*)+$/;
        requireInput(manifest.executionType !== 'DECLARATIVE_UI' && css.exec(text)?.[0] === text, 'css');
    } else requireInput(path.startsWith('ui/assets/') && path.endsWith('.txt'), 'extra executable');
    return 'RESOURCE';
}

function parseRegistration(bytes) {
    requireInput(bytes.length <= policy.validation.bodyMaxBytes, 'body size');
    return strictJSON(bytes);
}

function checkRegister(request) {
    const surface = request?.package?.manifest?.apiVersion === surfacePolicy.version;
    const poll = request?.package?.manifest?.apiVersion === pollPolicy.version;
    const registrationSchema = poll ? pollSchema : surface ? surfaceSchema : schema;
    const {validatorVersion} = poll ? pollPolicy : surface ? surfacePolicy : policy;
    requireInput(matches(request, registrationSchema.$defs.Register, registrationSchema), 'schema');
    const pkg = request.package;
    const {manifest, files, payloads} = pkg;
    const classes = {ui:'ui', query:'queries', action:'actions', event:'events'};
    if (poll) requireInput(pollPolicy.requiredDeclarations.every(p => manifest.permissions.includes(p)), 'poll');
    const used = new Set(manifest.permissions.map(p => classes[p.split('.')[0]]));
    requireInput(used.has('ui') && used.size === manifest.capabilities.length
        && manifest.capabilities.every(c => used.has(c)), 'permissions');
    const declaredSlots = manifest.permissions.filter(p => p.startsWith('ui.')).map(p => p.slice(3));
    requireInput(declaredSlots.length === manifest.slots.length
        && declaredSlots.every(s => manifest.slots.includes(s)), 'slots');
    requireInput(files.length === payloads.length, 'inventory');
    let total = 0;
    for (const [i, file] of files.entries()) {
        requireInput((i === 0 || files[i-1].path < file.path) && file.path === payloads[i].path, 'inventory');
        const bytes = base64(payloads[i].base64);
        total += bytes.length;
        requireInput(bytes.length <= policy.validation.maxFileBytes && total <= policy.validation.maxDecodedBytes, 'size');
        requireInput(file.sha256 === sha(bytes), 'file hash');
        requireInput(checkContent(file.path, bytes, manifest) === file.role, 'role');
    }
    const renderer = files.find(f => f.path === manifest.rendererEntry);
    requireInput(renderer && (!manifest.backendEntry || files.some(f => f.path === manifest.backendEntry)), 'entry');
    const key = createPublicKey({format:'der', type:'spki', key:Buffer.concat([
        Buffer.from('302a300506032b6570032100', 'hex'), base64(manifest.signerKey)
    ])});
    const signingInput = canonical({files, manifest});
    requireInput(verify(null, Buffer.from(signingInput), key, base64(pkg.signature)), 'signature');
    requireInput(sha(canonical(pkg)) === request.packageHash, 'package hash');
    return {signingInput, receipt:{requestId:request.requestId, pluginId:manifest.pluginId,
        version:manifest.version, executionType:manifest.executionType, packageHash:request.packageHash,
        rendererHash:renderer.sha256, validatorVersion, result:'VERIFIED'}};
}

function mutate(name, req) {
    const pkg = req.package, m = pkg.manifest;
    function replace(path, bytes) {
        const i = pkg.files.findIndex(f => f.path === path);
        pkg.files[i].sha256 = sha(bytes);
        pkg.payloads[i].base64 = bytes.toString('base64');
    }
    function remove(path) {
        pkg.files = pkg.files.filter(f => f.path !== path);
        pkg.payloads = pkg.payloads.filter(f => f.path !== path);
    }
    switch (name) {
        case 'forged-receipt': req.result = 'VERIFIED'; break;
        case 'wrong-format': m.apiVersion = '1.0'; break;
        case 'ui-backend-entry': m.backendEntry = 'backend/plugin.wasm'; break;
        case 'ui-state': m.permissions.push('action.plugin_state'); break;
        case 'ui-event': m.capabilities.push('events'); break;
        case 'path-escape': pkg.files[0].path = '../ui/assets/icon.bmp'; break;
        case 'path-alias': pkg.files[0].path = 'ui/./assets/icon.bmp'; break;
        case 'hidden-path': pkg.files[0].path = 'ui/assets/extra.js'; break;
        case 'duplicate-file': pkg.files.splice(1,0,pkg.files[0]); pkg.payloads.splice(1,0,pkg.payloads[0]); break;
        case 'reverse-files': pkg.files.reverse(); pkg.payloads.reverse(); break;
        case 'missing-file': pkg.payloads.pop(); break;
        case 'changed-bytes': pkg.payloads[0].base64 = 'eA=='; break;
        case 'file-hash': pkg.files[0].sha256 = '0'.repeat(64); break;
        case 'manifest-change': m.version = '9.0.0'; break;
        case 'package-hash': req.packageHash = '0'.repeat(64); break;
        case 'padding': {
            const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
            const end = alphabet.indexOf(pkg.signature.at(-3));
            pkg.signature = pkg.signature.slice(0,-3) + alphabet[end + 1] + '==';
            break;
        }
        case 'wasm-as-text': replace('ui/assets/title.txt', Buffer.from('0061736d01000000','hex')); break;
        case 'truncated-wasm': replace(m.backendEntry, Buffer.from('0061736d01000000010501','hex')); break;
        case 'missing-backend': remove(m.backendEntry); break;
        case 'missing-renderer': remove(m.rendererEntry); break;
        case 'extra-wasm':
            pkg.files.unshift({path:'backend/plugin.wasm',role:'BACKEND',sha256:''});
            pkg.payloads.unshift({path:'backend/plugin.wasm',base64:''});
            replace('backend/plugin.wasm', Buffer.from('0061736d01000000','hex'));
            break;
        case 'capability': m.capabilities.push('queries'); break;
        case 'slot': m.slots.push('page'); break;
        case 'dynamic-view': replace(m.rendererEntry, Buffer.from('{"component":"html","html":"<b>test</b>"}')); break;
        case 'duplicate-view': replace(m.rendererEntry, Buffer.from('{"component":"text","text":"a","te\\u0078t":"b"}')); break;
        case 'bitmap': replace('ui/assets/icon.bmp', Buffer.from('BM')); break;
        case 'css-import': replace('ui/render.css', Buffer.from('@import "foreign.css";')); break;
        case 'csp': m.csp = "default-src *"; break;
        default: throw new Error('unknown negative case '+name);
    }
}

function checkFetchFacts(facts, request) {
    const {actor, space, purpose, plugin, version} = request;
    if (!actor) return 401;
    const v = facts.artifact;
    const grant = facts.grant;
    if (!v || v.plugin !== plugin || v.version !== version || !facts.member || !grant || !grant.enabled
        || grant.actor !== actor || grant.space !== space || grant.purpose !== purpose
        || grant.plugin !== plugin || grant.version !== version || facts.revoked !== false || !facts.bound) {
        return 403;
    }
    const eligible = (purpose === 'PREVIEW' && facts.owner === actor && v.publisher === actor)
        || (purpose === 'TEST' && grant.invited && grant.consented)
        || (purpose === 'PUBLIC' && facts.reviewer && facts.reviewer !== v.publisher);
    if (!eligible) return 403;
    if (request.expectedHash && request.expectedHash !== v.hash) return 409;
    if (!facts.blob || sha(facts.blob) !== v.hash) return 500;
    return 200;
}

const legacy = fixture.legacyFetch;
assert(matches(legacy, schema.$defs.Fetch));
assert.equal(sha(base64(legacy.packageBase64)),legacy.packageHash);
const brokenLegacy = structuredClone(legacy);
delete brokenLegacy.manifest.backendEntry;
assert(!matches(brokenLegacy, schema.$defs.Fetch));

const vector = name => fixture.positive.find(x => x.name === name);
assert.deepEqual(fixture.positive.map(x => x.name), ['declarative','custom','business','rotated','replacement']);
for (const test of fixture.positive) {
    assert.deepEqual(checkRegister(parseRegistration(Buffer.from(JSON.stringify(test.request)))),
        {signingInput:test.signingInput, receipt:test.receipt});
    assert(matches(test.receipt, schema.$defs.Receipt));
    assert(matches({requestId:test.request.requestId, packageHash:test.request.packageHash, package:test.request.package}, schema.$defs.Fetch));
}
for (const {mutation,reason} of fixture.negative) {
    const sample = ['missing-backend','truncated-wasm'].includes(mutation) ? 'business' : ['css-import','csp'].includes(mutation) ? 'custom' : 'declarative';
    const request = structuredClone(vector(sample).request);
    mutate(mutation, request);
    assert.throws(() => checkRegister(request), e => e instanceof Invalid && e.message === reason, mutation);
}
for (const bytes of [Buffer.from([0xff]), Buffer.from('{"a":"\\uD800"}'),
    Buffer.from('{"a":1,"\\u0061":2}'), Buffer.from('\ufeff{}')]) {
    assert.throws(() => strictJSON(bytes), Invalid);
}

assert.throws(() => parseRegistration(Buffer.alloc(policy.validation.bodyMaxBytes + 1)), e => e instanceof Invalid && e.message === 'body size');
const seed = vector('declarative').request;
for (const {purpose,change,expected} of fixture.fetch) {
    const request = {actor:'alice',space:'workspace-a',plugin:seed.package.manifest.pluginId,version:'1.0.0',purpose};
    const facts = {member:true,owner:'alice',reviewer:'bob',revoked:false,bound:true,
        artifact:{plugin:seed.package.manifest.pluginId,version:'1.0.0',publisher:'alice',hash:seed.packageHash},
        grant:{...request,enabled:true,invited:purpose === 'TEST',consented:purpose === 'TEST'},blob:Buffer.from(canonical(seed.package))};
    switch (change) {
        case 'none': break;
        case 'missing-grant': {
            const queryFailure = new Error('grant query failed');
            assert.throws(() => checkFetchFacts({...facts, get grant() { throw queryFailure; }}, request),
                error => error === queryFailure);
            facts.grant = null;
            break;
        }
        case 'missing-preview-space': facts.owner = null; break;
        case 'missing-key': facts.revoked = null; break;
        case 'missing-session': request.actor = null; break;
        case 'other-owner': facts.owner = 'bob'; break;
        case 'other-publisher': facts.artifact.publisher = 'bob'; break;
        case 'invitation-ended': facts.grant.invited = false; break;
        case 'withdrew-consent': facts.grant.consented = false; break;
        case 'self-reviewed': facts.reviewer = 'alice'; break;
        case 'not-approved': facts.reviewer = null; break;
        case 'absent': facts.artifact = null; break;
        case 'left-space': facts.member = false; break;
        case 'different-space': request.space = 'workspace-b'; break;
        case 'revoked-grant': facts.grant.enabled = false; break;
        case 'revoked-key': facts.revoked = true; break;
        case 'inactive-binding': facts.bound = false; break;
        case 'different-hash': request.expectedHash = '0'.repeat(64); break;
        case 'missing-blob': facts.blob = null; break;
        case 'damaged-blob': facts.blob = Buffer.from('damaged'); break;
        case 'unauthorized-and-damaged': facts.blob = null; facts.grant.enabled = false; break;
        default: throw new Error('unknown fetch case '+change);
    }
    assert.equal(checkFetchFacts(facts,request),expected,change);
}

// Compare the actual OpenAPI against the shared error namespace and Schema.
const catalog = read('../errors/http-errors.schema.json').$defs.ErrorCode.enum;
const lint = spawnSync(process.execPath,[fileURLToPath(new URL('../http/check-openapi-3.1.js', import.meta.url))],
    {input:JSON.stringify(api),encoding:'utf8'});
if (lint.error) throw lint.error;
assert.equal(lint.status,0,lint.stderr);
assert.deepEqual(Object.keys(api.paths), ['/v1/registry/artifacts','/v1/conversations/{conversationId}/registry/{pluginId}/{version}']);
const [post,get] = Object.values(api.paths).map((path,i) => path[i ? 'get' : 'post']);
for (const [op,success,target] of [[post,'201','Receipt'],[get,'200','Fetch']]) {
    assert.deepEqual(op.security,[{bearerAuth:[]}]);
    assert.deepEqual(op.responses[success].content['application/json'].schema, registryFormats(target));
    assert.deepEqual(op.responses['500'], {$ref:'#/components/responses/RegistryFailure'});
    for (const [status,declared] of Object.entries(op.responses)) {
        const response = status === '500' ? api.components.responses.RegistryFailure : declared;
        assert.equal(response.headers['Cache-Control'].schema.const,'no-store');
        for (const code of response['x-error-codes'] ?? []) assert(catalog.includes(code),status+' '+code);
    }
    assert.deepEqual(op.responses['403']['x-error-codes'],['AUTHORIZATION_DENIED']);
    assert.deepEqual(op.responses['409']['x-error-codes'],['REGISTRY_CONFLICT']);
    assert(!op.responses.default.content);
}
const failure = api.components.responses.RegistryFailure;
assert.deepEqual(Object.keys(failure.content).sort(), ['application/json','text/plain']);
assert.deepEqual(failure['x-error-codes'], ['REGISTRY_CONTENT_DAMAGED']);
assert.deepEqual(failure.content['application/json'].schema, {
    $ref:'../errors/http-errors.schema.json#/$defs/ErrorResponse',
    properties:{error:{properties:{code:{const:'REGISTRY_CONTENT_DAMAGED'}}}}
});
assert.deepEqual(failure.content['text/plain'].schema, {type:'string',const:'Internal Server Error'});
assert.deepEqual(post.responses['503']['x-error-codes'],['REGISTRY_WRITES_DISABLED']);
assert.deepEqual(post.requestBody.content['application/json'].schema,registryFormats('Register'));

function registryFormats(target) {
    return {oneOf:[
        {$ref:'../plugin-api/registry-v2.schema.json#/$defs/'+target},
        {$ref:'../plugin-api/registry-v2.1.schema.json#/$defs/'+(target === 'Fetch' ? 'GetResult' : target)},
        {$ref:'../plugin-api/registry-v2.2.schema.json#/$defs/'+(target === 'Fetch' ? 'GetResult' : target)}
    ]};
}
assert.deepEqual(get.parameters.map(p=>[p.name,p.in,p.required]),[
    ['conversationId','path',true],['pluginId','path',true],['version','path',true],
    ['requestId','query',true],['purpose','query',true],['expectedHash','query',false]]);

// Exercise failure ordering in an offline reference model. The runtime acceptance
// runner separately drives both Core profiles, real commits and the controlled volume.
function checkRegistrationSequence(steps, lookup) {
    const versions = new Map();
    const receipts = new Map();
    const blobs = new Map();
    const bindings = fixture.publisherBindings.map(binding => ({...binding, active:true}));
    function publisherBinding(publisher, pluginId, signerKey) {
        return bindings.find(b => b.actor === publisher && b.pluginId === pluginId && b.key === signerKey);
    }
    for (const step of steps) {
        const sample = lookup(step.package);
        const req = structuredClone(sample.request);
        if (step.requestId) req.requestId = step.requestId;
        const actor = step.actor;
        const pkg = req.package, m = pkg.manifest;
        const versionId = JSON.stringify([m.pluginId,m.version]);
        const receiptId = JSON.stringify([actor,req.requestId]);
        let response, status;
        if (step.deactivatePublisherBinding) {
            const binding = publisherBinding(step.deactivatePublisherBinding, m.pluginId, m.signerKey);
            assert.ok(binding?.active, step.name);
            binding.active = false;
        }
        if (step.operation === 'fetch-public') {
            const stored = versions.get(versionId);
            assert.ok(stored,step.name);
            const request = {actor,space:'group-a',plugin:m.pluginId,version:m.version,purpose:'PUBLIC',
                expectedHash:req.packageHash};
            const blob = blobs.get(stored.hash);
            const bound = publisherBinding(stored.publisher, m.pluginId, stored.signerKey)?.active === true;
            status = checkFetchFacts({member:true,reviewer:'bob',revoked:step.revoked === true,bound,
                artifact:{plugin:m.pluginId,version:m.version,publisher:stored.publisher,hash:stored.hash},
                grant:{...request,enabled:step.grantEnabled ?? true},blob},request);
            if (status === 200) assert.deepEqual(blob,Buffer.from(canonical(pkg)),step.name);
        } else if (!actor) status = 401;
        else if (!publisherBinding(actor, m.pluginId, m.signerKey)?.active || step.revoked) status = 403;
        else {
            const checked = checkRegister(req);
            const original = receipts.get(receiptId);
            const existing = versions.get(versionId);
            if (original && original.packageHash !== req.packageHash) status = 409;
            else if (!original && (step.disableWrites || step.disabledFormat === m.apiVersion)) status = 503;
            else if (existing && (existing.publisher !== actor || existing.hash !== req.packageHash)) status = 409;
            else if (existing && (!blobs.has(existing.hash) || sha(blobs.get(existing.hash)) !== existing.hash)) status = 500;
            else if (original) { status = 201; response = original; }
            else if (step.failure === 'volume') status = 'unconfirmed';
            else {
                if (!blobs.has(req.packageHash)) blobs.set(req.packageHash,Buffer.from(canonical(pkg)));
                assert.equal(sha(blobs.get(req.packageHash)),req.packageHash);
                if (step.failure === 'metadata') status = 'unconfirmed';
                else {
                    if (!existing) versions.set(versionId,{publisher:actor,signerKey:m.signerKey,hash:req.packageHash});
                    receipts.set(receiptId,checked.receipt);
                    if (step.failure === 'lost-response') status = 'unconfirmed';
                    else { status = 201; response = checked.receipt; }
                }
            }
        }
        assert.equal(status,step.expect.status,step.name);
        assert.deepEqual([versions.size,receipts.size,blobs.size],step.expect.counts,step.name);
        if (response) assert.deepEqual(response,{...sample.receipt,requestId:req.requestId});
    }
}
checkRegistrationSequence(fixture.registrationSequence,vector);
console.log('PASS Registry 2.0 offline contract: '+fixture.positive.length+' signed packages, '
    +fixture.negative.length+' package failures, '+fixture.fetch.length+' scoped reads, '+fixture.registrationSequence.length+' registration transitions, two HTTPS operations.');

const surfaceVectors = read('../fixtures/registry/surface-v2.1.json');
checkRegistrationSequence(surfaceVectors.mixedRegistration, key=>{
    const [format,name]=key.split(':');
    if (format==='2.0') return vector(name);
    assert.equal(format,'2.1');
    if (name===surfaceVectors.collidingVersion.name) return surfaceVectors.collidingVersion;
    return surfaceVectors.positive.find(v=>v.name===name);
});
assert.equal(surfacePolicy.version,'2.1');
assert.equal(surfacePolicy.validatorVersion,'registry-2.1.0');
assert.equal(surfacePolicy.minimumHostApi,'1.1');
assert.equal(surfacePolicy.inherits,'registry-policy-v2.json');
assert.deepEqual([surfacePolicy.addedSlot,surfacePolicy.requiredPermission,surfacePolicy.requiredCapability],
    ['conversation_surface','ui.conversation_surface','ui']);

for (const {request, receipt, signingInput} of surfaceVectors.positive) {
    assert.deepEqual(checkRegister(parseRegistration(Buffer.from(JSON.stringify(request)))), {receipt, signingInput});
    assert(matches(receipt, surfaceSchema.$defs.Receipt, surfaceSchema));
    assert(matches(request, surfaceSchema.$defs.GetResult, surfaceSchema));
    assert(!matches(request, schema.$defs.Register));
    assert(!matches(request, schema.$defs.Fetch));
    assert(!matches(receipt, schema.$defs.Receipt));
}
for (const {request, receipt} of fixture.positive) {
    assert(!matches(request, surfaceSchema.$defs.Register, surfaceSchema));
    assert(!matches(receipt, surfaceSchema.$defs.Receipt, surfaceSchema));
}
assert.deepEqual(surfaceVectors.positive.map(v=>v.request.package.manifest.executionType),
    ['DECLARATIVE_UI','CUSTOM_UI','BUSINESS']);
const surface = surfaceVectors.positive[0].request;
for (const [mutation,reason] of surfaceVectors.negative) {
    const request = structuredClone(surface);
    const manifest = request.package.manifest;
    switch (mutation) {
        case 'old-format-surface': manifest.apiVersion='2.0'; manifest.minimumHostApi='1.0'; break;
        case 'old-minimum-host': manifest.minimumHostApi='1.0'; break;
        case 'unknown-slot': manifest.slots.push('unknown'); break;
        case 'slot-without-permission': manifest.permissions=manifest.permissions.filter(p=>p!==surfacePolicy.requiredPermission); break;
        case 'permission-without-slot': manifest.slots=manifest.slots.filter(s=>s!==surfacePolicy.addedSlot); break;
        case 'without-ui-capability': manifest.capabilities=['queries']; break;
        case 'backend-permission-in-pure-ui': manifest.permissions.push('action.plugin_state'); break;
        case 'changed-signature': request.package.signature=Buffer.alloc(64).toString('base64'); break;
        case 'changed-hash': request.packageHash='0'.repeat(64); break;
        default: throw new Error('unknown 2.1 fixture '+mutation);
    }
    assert.throws(() => checkRegister(request), e => e instanceof Invalid && e.message===reason, mutation);
}

// A surface grant belongs to an enabled installed row. Core's live Registry facts
// and the host's local selection are separate inputs to this contract vector.
function mayPresent(manifest, request, registry, instance, host) {
    const grants=instance?.grants;
    if (checkFetchFacts(registry,request)!==200 || !instance || instance.status!=='ENABLED'
        || instance.space!==request.space || instance.plugin!==request.plugin
        || manifest.pluginId!==request.plugin || manifest.version!==request.version
        || instance.activeVersion!==request.version || manifest.apiVersion!==surfacePolicy.version
        || !matches(grants,grantSchema,grantSchema) || grants.pluginVersion!==instance.activeVersion
        || grants.purpose!==request.purpose) return false;

    return grants.permissions.every(p=>manifest.permissions.includes(p))
        && grants.permissions.includes(surfacePolicy.requiredPermission)
        && manifest.slots.includes(surfacePolicy.addedSlot) && manifest.capabilities.includes('ui')
        && host.kind==='GROUP' && host.selectedPlugin===manifest.pluginId && host.revision===host.currentRevision
        && manifest.platforms.includes(host.platform) && host.supportedApis.includes(manifest.minimumHostApi)
        && host.slots.includes(surfacePolicy.addedSlot) && host.capabilities.includes('ui');
}
const manifest = surface.package.manifest;
for (const [name,expected] of surfaceVectors.surfaceCases) {
    const purpose = ['approved-test','consent-withdrawn'].includes(name) ? 'TEST'
        : name==='other-preview-owner' ? 'PREVIEW' : 'PUBLIC';
    const request = {actor:'alice',space:'group-a',purpose,plugin:manifest.pluginId,version:manifest.version};
    const registry = {member:true,owner:'alice',reviewer:'bob',revoked:false,bound:true,
        artifact:{plugin:request.plugin,version:request.version,publisher:'alice',hash:surface.packageHash},
        grant:{...request,enabled:true,invited:true,consented:true},blob:Buffer.from(canonical(surface.package))};
    const grants = {grantFormat:'2',purpose,pluginVersion:manifest.version,permissions:[surfacePolicy.requiredPermission]};
    let instance = {status:'ENABLED',plugin:request.plugin,space:request.space,activeVersion:manifest.version,grants};
    const host = {platform:'WEB',kind:'GROUP',selectedPlugin:manifest.pluginId,revision:3,currentRevision:3,
        supportedApis:['1.0','1.1'],slots:['conversation_surface'],capabilities:['ui']};
    switch (name) {
        case 'approved-public': case 'approved-test': break;
        case 'other-preview-owner': registry.owner='bob'; break;
        case 'signed-but-uninstalled': instance=null; break;
        case 'old-grant': grants.grantFormat='1'; break;
        case 'surface-not-granted': grants.permissions=[]; break;
        case 'undeclared-grant': grants.permissions.push('event.message.created'); break;
        case 'other-conversation': instance.space='group-b'; break;
        case 'other-plugin': instance.plugin='different-plugin'; break;
        case 'other-actor': registry.grant.actor='bob'; break;
        case 'other-version': grants.pluginVersion='1.0.0'; break;
        case 'other-purpose': grants.purpose='TEST'; break;
        case 'disabled': instance.status='DISABLED'; break;
        case 'key-revoked': registry.revoked=true; break;
        case 'consent-withdrawn': registry.grant.consented=false; break;
        case 'public-review-withdrawn': registry.reviewer=null; break;
        case 'old-client': host.supportedApis=['1.0']; break;
        case 'unsupported-slot': host.slots=['panel']; break;
        case 'unsupported-capability': host.capabilities=[]; break;
        case 'unsupported-platform': host.platform='other'; break;
        case 'direct-conversation': host.kind='DIRECT'; break;
        case 'explicit-default': host.selectedPlugin=null; break;
        case 'stale-revision': host.revision=2; break;
        default: throw new Error('unknown surface authorization fixture '+name);
    }
    assert.equal(mayPresent(manifest,request,registry,instance,host),expected,name);
}
console.log('PASS Registry 2.1 surface contract: '+surfaceVectors.positive.length+' signed packages, '
    +surfaceVectors.negative.length+' package failures, '+surfaceVectors.surfaceCases.length+' grant/host cases, '
    +surfaceVectors.mixedRegistration.length+' mixed-format registration/read transitions.');

const poll = read('../fixtures/registry/poll-v2.2.json');
assert.equal(pollPolicy.version, '2.2');
assert.equal(pollPolicy.minimumHostApi, '1.2');
assert.equal(pollPolicy.validatorVersion, 'registry-2.2.0');
assert.deepEqual(pollPolicy.requiredDeclarations, ['ui.message_renderer','event.message.created',
    'event.poll.vote','action.send_plugin_message','action.record_vote']);
assert.deepEqual(checkRegister(parseRegistration(Buffer.from(JSON.stringify(poll.request)))),
    {receipt:poll.receipt, signingInput:poll.signingInput});
const withSurface = checkRegister(parseRegistration(Buffer.from(JSON.stringify(poll.withSurface))));
assert.equal(withSurface.receipt.validatorVersion, pollPolicy.validatorVersion);
assert.notEqual(withSurface.receipt.version, poll.receipt.version);
assert(poll.withSurface.package.manifest.slots.includes('conversation_surface'));
assert(matches(poll.request, pollSchema.$defs.GetResult, pollSchema));
assert(matches(poll.receipt, pollSchema.$defs.Receipt, pollSchema));
assert(!matches(poll.request, surfaceSchema.$defs.Register, surfaceSchema));
assert(!matches(poll.request, schema.$defs.Register));
for (const permission of pollPolicy.requiredDeclarations) {
    const req = structuredClone(poll.request);
    const m = req.package.manifest;
    m.permissions = m.permissions.filter(p => p !== permission);
    assert.throws(() => checkRegister(req), e => e instanceof Invalid && e.message === 'poll');
}
for (const [field,value] of Object.entries({minimumHostApi:'1.1',executionType:'CUSTOM_UI',
        permissions:['action.plugin_state'],slots:['page']})) {
    const req = structuredClone(poll.request);
    req.package.manifest[field] = value;
    assert.throws(() => checkRegister(req), e => e instanceof Invalid && e.message === 'schema');
}
const tampered = structuredClone(poll.request);
tampered.package.manifest.version = '9.8.7';
assert.throws(() => checkRegister(tampered), e => e instanceof Invalid && e.message === 'signature');
console.log('PASS Registry 2.2 paired poll registration, restricted permissions and old-format rejection');
