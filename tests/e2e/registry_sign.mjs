// Produce the canonical negative scenarios with authentic signatures wherever
// the fault is independent of the signature. The RFC 8032 `7.1 seed is public.
import { createHash, createPrivateKey, sign } from 'node:crypto';
import { readFileSync } from 'node:fs';

const fixture = JSON.parse(readFileSync(new URL('../../contracts/fixtures/registry/golden.json',import.meta.url)));
const seed = '9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60';
const key = createPrivateKey({format:'der', type:'pkcs8', key:Buffer.from('302e020100300506032b657004220420'+seed,'hex')});
const hash = raw => createHash('sha256').update(raw).digest('hex');
const canonical = v => Array.isArray(v) ? '['+v.map(canonical).join(',')+']'
    : v && typeof v === 'object' ? '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canonical(v[k])).join(',')+'}'
    : JSON.stringify(v);

function negative(name) {
    const sample = ['missing-backend','truncated-wasm'].includes(name) ? 'business'
        : ['css-import','csp'].includes(name) ? 'custom' : 'declarative';
    const req = structuredClone(fixture.positive.find(v => v.name === sample).request);
    const pkg = req.package, m = pkg.manifest;
    function content(path, bytes) {
        pkg.files.find(f=>f.path===path).sha256 = hash(bytes);
        pkg.payloads.find(f=>f.path===path).base64 = bytes.toString('base64');
    }
    function remove(path) {
        pkg.files=pkg.files.filter(f=>f.path!==path);
        pkg.payloads=pkg.payloads.filter(f=>f.path!==path);
    }
    switch(name) {
    case 'forged-receipt': req.result='VERIFIED'; break;
    case 'wrong-format': m.apiVersion='1.0'; break;
    case 'ui-backend-entry': m.backendEntry='backend/plugin.wasm'; break;
    case 'ui-state': m.permissions.push('action.plugin_state'); break;
    case 'ui-event': m.capabilities.push('events'); break;
    case 'path-escape': case 'path-alias': case 'hidden-path':
        pkg.files[0].path=pkg.payloads[0].path=({'path-escape':'../ui/assets/icon.bmp','path-alias':'ui/./assets/icon.bmp','hidden-path':'ui/assets/extra.js'})[name];break;
    case 'duplicate-file': pkg.files.unshift(pkg.files[0]);pkg.payloads.unshift(pkg.payloads[0]);break;
    case 'reverse-files': pkg.files.reverse();pkg.payloads.reverse();break;
    case 'missing-file': pkg.payloads.pop();break;
    case 'changed-bytes': pkg.payloads[0].base64='eA==';break;
    case 'file-hash': pkg.files[0].sha256='0'.repeat(64);break;
    case 'manifest-change': m.version='9.0.0';break;
    case 'package-hash': case 'padding': break;
    case 'wasm-as-text': content('ui/assets/title.txt',Buffer.from('0061736d01000000','hex'));break;
    case 'truncated-wasm': content(m.backendEntry,Buffer.from('0061736d01000000010501','hex'));break;
    case 'missing-backend': remove(m.backendEntry);break;
    case 'missing-renderer': remove(m.rendererEntry);break;
    case 'extra-wasm':
        pkg.files.unshift({path:'backend/plugin.wasm',role:'BACKEND'});pkg.payloads.unshift({path:'backend/plugin.wasm'});
        content('backend/plugin.wasm',Buffer.from('0061736d01000000','hex'));break;
    case 'capability': m.capabilities.push('queries');break;
    case 'slot': m.slots.push('page');break;
    case 'dynamic-view': content(m.rendererEntry,Buffer.from('{"component":"html","html":"x"}'));break;
    case 'duplicate-view': content(m.rendererEntry,Buffer.from('{"component":"text","text":"a","te\\u0078t":"b"}'));break;
    case 'bitmap': content('ui/assets/icon.bmp',Buffer.from('BM'));break;
    case 'css-import': content('ui/render.css',Buffer.from('@import "foreign.css";'));break;
    case 'csp': m.csp='default-src *';break;
    default: throw Error('Unhandled Registry negative '+name);
    }
    if(name!=='manifest-change')pkg.signature=sign(null,Buffer.from(canonical({files:pkg.files,manifest:m})),key).toString('base64');
    if(name==='padding'){
        const alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
        pkg.signature=pkg.signature.slice(0,-3)+alphabet[alphabet.indexOf(pkg.signature.at(-3))+1]+'==';
    }
    req.packageHash=name==='package-hash'?'0'.repeat(64):hash(canonical(pkg));
    return {name,actor:sample==='custom'?1:0,request:req};
}
process.stdout.write(JSON.stringify(fixture.negative.map(v=>negative(v.mutation))));
