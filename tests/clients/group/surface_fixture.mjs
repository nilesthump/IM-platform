// Isolated, test-only 2.1 versions signed by the public RFC 8032 fixture key.
import {createHash, createPrivateKey, sign} from 'node:crypto';
import {readFileSync} from 'node:fs';
const cases = JSON.parse(readFileSync('contracts/fixtures/registry/surface-v2.1.json', 'utf8')).positive;
const key = createPrivateKey({format:'der', type:'pkcs8', key:Buffer.from(
    '302e020100300506032b6570042204209d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60','hex')});
const hash = input => createHash('sha256').update(input).digest('hex');
const canon = v => Array.isArray(v) ? '['+v.map(canon).join(',')+']'
    : v && typeof v === 'object' ? '{'+Object.keys(v).sort().map(k=>JSON.stringify(k)+':'+canon(v[k])).join(',')+'}'
    : JSON.stringify(v);
function fixture(name, index, entry, version = '1.2.0') {
    const {request,receipt} = structuredClone(cases.find(s => s.name === name));
    const {manifest,files,payloads} = request.package;
    request.requestId = '41000000-0000-4000-8000-0000000000a'+index;
    manifest.pluginId = '70000000-0000-4000-8000-00000000000'+index;
    manifest.version = version;
    const bytes = Buffer.from(entry);
    files.find(f => f.path === manifest.rendererEntry).sha256 = hash(bytes);
    payloads.find(f => f.path === manifest.rendererEntry).base64 = bytes.toString('base64');
    request.package.signature = sign(null, Buffer.from(canon({files,manifest})),key).toString('base64');
    request.packageHash = hash(canon(request.package));
    return {request, receipt:{...receipt, requestId:request.requestId, version:manifest.version,
        pluginId:manifest.pluginId, rendererHash:hash(bytes), packageHash:request.packageHash}};
}

const declarative = fixture('declarative', 5, JSON.stringify({
    component:'stack',direction:'row',gap:'medium',children:[
        {component:'text',text:'Field notes',tone:'emphasis'},
        {component:'text',text:'Morning walk',tone:'muted'},
    ],
}));
// Disabled WebView DOM storage can expose a missing object. Accessing its
// length would fail before the test could verify that storage is unavailable.
const android = process.argv[2] === '--android';
const custom = fixture('custom', 6, `(() => {
    if (window.__TAURI__ || window.__TAURI_INTERNALS__ || window.Android ||
        window.chrome?.webview || window.ipc || window.webkit?.messageHandlers) throw Error('Bridge exposed');
    function blockedOrEmpty(read) {
        try { if (!read()) return; }
        catch (e) { if (e instanceof DOMException && e.name === 'SecurityError') return; throw e; }
        throw Error('Private context available');
    }
    if (window !== parent) {
        if (origin !== 'null' || window.credentialless !== true) throw Error('Frame isolation missing');
        blockedOrEmpty(() => parent.document);
    }
    blockedOrEmpty(() => document.cookie);
    ${android ? "if (window.localStorage != null) throw Error('Local storage exposed');" : "blockedOrEmpty(() => localStorage.length);"}
    blockedOrEmpty(() => sessionStorage.length);
    const heading = document.createElement('strong');
    heading.className = 'title';
    heading.textContent = 'Trail journal';
    const view = document.getElementById('view');
    view.append(heading);
    if (getComputedStyle(heading).color !== 'rgb(34, 85, 136)' ||
        document.querySelector('img').naturalWidth !== 1) throw Error('Original resources unavailable');
    view.append('  ·  Creek crossing  /  09:30');
})();`, android ? '1.2.1' : '1.2.0');
process.stdout.write(JSON.stringify({declarative,custom,reject:cases.find(s => s.name === 'custom')}));
