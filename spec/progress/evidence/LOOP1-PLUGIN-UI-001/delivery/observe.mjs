// One fresh Edge session, no request URLs, load IDs, file plans or proofs in diagnostics.
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
import assert from 'node:assert/strict';

const {chromium} = await import(pathToFileURL(join(process.env.USERPROFILE,
    '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs')));
const [executablePath, host, renderer, pins] = process.argv.slice(2);
const plans = JSON.parse(readFileSync(0, 'utf8'));
const requests = new Map(), exceptions = [];
const browser = await chromium.launch({
    executablePath, headless: true, chromiumSandbox: true,
    args: ['--disable-gpu', '--disable-http2', '--no-proxy-server', '--host-resolver-rules=MAP render.localhost 127.0.0.1',
           '--ignore-certificate-errors-spki-list=' + pins],
});
let failure;
try {
    const page = await browser.newPage();
    page.on('pageerror', error => exceptions.push(error));
    page.on('request', req => requests.set(req, {}));
    page.on('response', res => {
        const info = requests.get(res.request());
        info.status = res.status();
        info.uncached = res.headers()['cache-control'] === 'no-store' && !('location' in res.headers());
        info.empty = res.headers()['content-length'] === '0' && !('transfer-encoding' in res.headers());
    });
    page.on('requestfinished', req => { requests.get(req).finished = true; });
    page.on('requestfailed', req => { requests.get(req).failed = req.failure().errorText; });
    await page.goto(host + '/');
    await page.waitForFunction(() => window.reported === true);
} catch (error) {
    failure = error;
} finally {
    try {
        await browser.close();
    } catch (error) {
        if (failure) throw new AggregateError([failure, error], 'Observation and browser close both failed');
        throw error;
    }
}
if (failure) throw failure;

// An element error alone cannot distinguish a denial from a server or transport failure.
const rendererRequests = [], loads = {};
for (const [req, info] of requests) {
    const url = req.url();
    if (url === host + '/bind') {
        const {mode, load} = req.postDataJSON();
        assert.ok(['classic','module'].includes(mode) && !loads[mode], 'unexpected bind');
        loads[mode] = load;
    }
    if (url.startsWith(renderer + '/')) rendererRequests.push([req,info]);
    else {
        assert.ok(url.startsWith(host + '/'), 'unexpected site');
        assert.ok(info.finished && !info.failed && info.status === 200, 'relay request failed');
    }
}
assert.ok(loads.classic !== loads.module, 'load reused');
const responses = {};
for (const mode of ['classic','module']) {
    const load = loads[mode], [style,image,script] = plans[mode];
    assert.ok(typeof load === 'string' && /^[a-f0-9]{64}$/.test(load), 'invalid bind');
    const root = '/r/' + load + '/';
    const expected = [
        ['frame','/frame','document'], ['boot','/boot/'+load+'.js','script'],
        ['style',root+style,'stylesheet'], ['image',root+image,'image'], ['script',root+script,'script'],
    ];
    if (mode === 'classic') expected.push(['replay',root+script,'script']);
    let frame;
    responses[mode] = {};
    for (const [label,path,type] of expected) {
        const name = mode + ' ' + label;
        assert.ok(rendererRequests.length, name + ' missing');
        const [req, info] = rendererRequests.shift();
        if (label === 'frame') frame = req.frame();
        assert.ok(req.frame() === frame && req.method() === 'GET' && req.resourceType() === type &&
                  req.url() === renderer + path, name + ' wrong request');
        assert.equal(info.status, label === 'replay' ? 403 : 200, name + ' wrong status');
        assert.ok(info.uncached && !req.redirectedFrom() && !req.redirectedTo(), name + ' cache or redirect');
        // In HTTP/1.1 an unambiguous Content-Length: 0 completes the response at the
        // headers. Edge aborts the script consumer on this 403 even with no bytes left.
        if (label === 'replay') {
            assert.ok(info.empty, 'replay must have a complete empty response');
            assert.ok(info.finished && !info.failed || !info.finished && info.failed === 'net::ERR_ABORTED',
                      'replay transport failed');
        } else {
            assert.ok(info.finished && !info.failed, name + ' incomplete');
        }
        responses[mode][label] = info.status;
    }
}
assert.equal(rendererRequests.length, 0, 'unexpected additional requests');
const syntax = exceptions.filter(e => e.name === 'Uncaught SyntaxError' && e.message === "Unexpected token 'export'").length;
process.stdout.write(JSON.stringify({responses, console:{syntax,uncaught:exceptions.length}}));
