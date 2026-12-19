// A real browser, two real TLS sites, and product UI inputs only.
import {readFileSync, writeFileSync, renameSync, existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';
import assert from 'node:assert/strict';

const {chromium} = await import(pathToFileURL(join(process.env.USERPROFILE,
  '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs')));
const {host,group,accounts,mode,pins,out,control}=JSON.parse(readFileSync(0,'utf8'));
const viewport={width:1440,height:940};
const guest=host.replace('localhost','render.localhost');
let stage='initial', member='A', offline=false;
const shots=[], exceptions=[], bindings=[], files=[], violations=[];
const failures=[];
let page,chat,observation;
const browser=await chromium.launch({
    executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    headless:true,chromiumSandbox:true,
    args:['--disable-gpu','--no-proxy-server','--host-resolver-rules=MAP render.localhost 127.0.0.1',
        '--ignore-certificate-errors-spki-list='+pins.join(',')],
});
try {
    const session=await browser.newContext({viewport,deviceScaleFactor:1});
    page=await session.newPage();
    page.setDefaultTimeout(32000);
    page.on('pageerror',e=>exceptions.push([stage,e.name,e.message==="Unexpected token 'export'"]));
    const actors=new WeakMap();
    page.on('request',req=>actors.set(req,[stage,member]));
    page.on('response',res=>{
        const req=res.request(), addr=new URL(req.url());
        if(addr.origin===guest){
            const type=req.resourceType();
            files.push([stage,type,res.status()]);
            if (res.status()!==200 || res.headers()['cache-control']!=='no-store' ||
                req.headers()['authorization'] || req.redirectedFrom()) violations.push('guest response');
        } else if (addr.origin!==host) violations.push('external response');
        else if (addr.pathname.includes('/presentation/loads')) {
            bindings.push([...actors.get(req),req.method(),res.status()]);
            if (!req.headers()['authorization'] || res.headers()['cache-control']!=='no-store' ||
                res.status()!==(req.method()==='POST'?200:204)) violations.push('unexpected binding result');
        }
    });
    page.on('requestfailed', req=>{
        if (!offline && req.failure()?.errorText !=='net::ERR_ABORTED') violations.push('unexpected request failure');
    });
    chat=page.locator('.chat-view');
    const button=name=>page.getByRole('button',{name,exact:true});
    const waitText=async (text)=>{await chat.getByText(text,{exact:false}).first().waitFor({state:'visible'});};
    const composer=chat.locator('.composer');
    const frame=chat.locator('iframe');
    const hasView=async()=>{
        await frame.waitFor({state:'visible'});
        await page.frameLocator('.chat-view iframe').getByText('Trail journal',{exact:true}).waitFor();
        const safe=await frame.evaluate((f,expected)=>f.hasAttribute('credentialless') && f.credentialless===true &&
            f.sandbox.value==='allow-scripts' && f.referrerPolicy==='no-referrer' &&
            Array.from(document.querySelectorAll('meta[http-equiv]')).some(e=>e.content==='frame-src '+expected),guest+'/frame');
        assert.ok(safe,'missing sandbox, CSP or credentialless');
        assert.equal(await frame.count(),1);
    };
    async function snap(name) {
        await page.evaluate(()=>document.fonts.ready);
        await sleep(180);
        const file=name+'.png';
        const settings=await page.evaluate(()=>{
            const root=document.documentElement;
            const area=document.querySelector('.composer')?.getBoundingClientRect();
            const list=document.querySelector('.messages')?.getBoundingClientRect();
            const s=document.querySelector('.group-surface');
            return {result:s?.dataset.reason,revision:s?.dataset.revision,version:s?.dataset.version,
                    theme:root.dataset.theme,language:root.lang,font:root.style.getPropertyValue('--font-size'),
                    density:root.dataset.density,viewport:{width:innerWidth,height:innerHeight},
                    composeBottom:area?.bottom,historyHeight:list?.height,overflow:root.scrollWidth>innerWidth+1};
        });
        const data=await page.screenshot({path:join(out,file),animations:'disabled'});
        shots.push({file,member,...settings,sha256:createHash('sha256').update(data).digest('hex')});
        console.log('Captured',name,settings.language,settings.theme,settings.font,settings.density);
        assert.ok(!settings.overflow && settings.composeBottom<=viewport.height+1 && settings.historyHeight>=70,
                  'layout outside viewport');
    }
    let index=0;
    async function action(step) {
        const path=join(control,String(index++));
        writeFileSync(path+'.temp',step,{flag:'wx'});
        renameSync(path+'.temp',path+'.request');
        const end=Date.now()+35000;
        while(!existsSync(path+'.ready') && Date.now()<end)await sleep(100);
        console.log('Changed',step,'revision',Number(readFileSync(path+'.ready','utf8')));
        stage=step;
    }
    async function login(actor) {
        const login=page.locator('.login-card');
        await login.waitFor();
        member=actor;
        await login.locator('input[autocomplete="username"]').fill(accounts[actor].username);
        await login.locator('input[type=password]').fill(accounts[actor].password);
        await login.locator('button.primary').click();
        await page.locator('.connection').filter({hasText:'Online'}).waitFor();
        const target=page.locator('button.conversation').filter({hasText:group.slice(0,8)});
        await target.waitFor();
        return target;
    }
    async function chooseStyle(theme,font,density,locale){
        await page.locator('.rail-footer button').first().click();
        await page.locator('.theme-options button').nth(theme==='cold'?0:1).click();
        await page.locator('.settings select').first().selectOption(String(font));
        await page.locator('.settings select').last().selectOption(density);
        await page.locator('.language-list button[lang="'+locale+'"]').click();
        await page.locator('.rail nav button').first().click();
        await hasView();
    }
    await page.goto(host+'/');
    const groupButton=await login('A');
    // Pause exactly one real projection request, without synthesizing a response.
    let resume, started;
    const paused=new Promise(r=>resume=r), entered=new Promise(r=>started=r);
    await page.route('**/presentation?requestId=*',async route=>{
        started();
        await paused;
        await route.continue();
    },{times:1});
    await groupButton.click();
    try {
        await Promise.race([entered,sleep(7000).then(()=>{throw Error('no real projection')})]);
        await waitText('Verifying');
        await snap('01-loading');
    } finally {resume();}
    await waitText('Inactive');
    assert.equal(await frame.count(),0);
    assert.equal(await page.getByText('Field notes · 09:30').count(),0);
    await composer.locator('textarea').fill('Meet at the footbridge.');
    await composer.locator('button.primary').click();
    await waitText('Confirmed');
    await snap('02-default');
    await button('Message details').first().click();
    await waitText('Text message');
    await snap('03-message');
    await button('Message details').first().click();
    await action('declarative');
    await waitText('Morning walk');
    await snap('04-declarative');
    await action('custom');
    await hasView();
    await snap('05-custom');
    await button('Default view').click();
    await chat.locator('[data-reason="explicit-default"]').waitFor();
    await frame.waitFor({state:'detached'});
    await snap('06-local');
    await button('Follow group').click();
    await hasView();
    await action('revoke');
    await frame.waitFor({state:'detached'});
    await waitText('Inactive');
    await snap('07-revoked');
    await action('restore');
    await hasView();
    // Force a real WSS connection change while the browser is disconnected.
    stage='offline';
    offline=true;
    await session.setOffline(true);
    await button('Reconnect').click();
    await frame.waitFor({state:'detached'});
    await waitText('Paused');
    await snap('08-offline');
    await session.setOffline(false);
    offline=false;
    stage='reconnected';
    await button('Reconnect').click();
    await hasView();
    await snap('09-reconnected');
    await action('reject');
    await waitText('Could not load');
    assert.equal(await frame.count(),0);
    await snap('10-rejected');
    await action('customAgain');
    await hasView();
    await chooseStyle('cold',14,'compact','zh-CN');
    await snap('11-cold-min');
    await chooseStyle('warm',20,'spacious','ja-JP');
    await snap('12-warm-max');
    await chooseStyle('warm',16,'comfortable','en');
    await snap('13-warm');
    assert.ok((await page.locator('.messages').innerText()).includes('Meet at the footbridge.'));
    await button('Sign out').click();
    await (await login('B')).click();
    await waitText('Inactive');
    assert.equal(await frame.count(),0);
    assert.equal(await chat.locator('article').count(),0);
    await snap('14-account');
    await button('Sign out').click();
    await page.locator('.login-card').waitFor();
    assert.deepEqual(await page.evaluate(()=>Object.keys(localStorage).sort()),
                     ['plugworldim.appearance.v1','plugworldim.language.v1']);
    assert.equal(await page.evaluate(()=>sessionStorage.length),0);
    for (const [i,revision,result] of [[1,'0','no-selection'],[3,'1','declarative'],[4,'2','custom'],
      [5,'2','explicit-default'],[6,'2','no-selection'],[8,'2','custom'],[9,'3','renderer'],
      [10,'4','custom'],[11,'4','custom'],[12,'4','custom'],[13,'4','no-selection']]){
        assert.deepEqual([shots[i].revision,shots[i].result],[revision,result],'wrong presentation '+i);
    }
    observation={browser:browser.version(),userAgent:await page.evaluate(()=>navigator.userAgent)};
} catch(error) {
    failures.push(error);
    // A detached page can break diagnostics. Keep the original failure as well.
    try {
        console.error('Last completed step',stage,'shots',shots.length,'exceptions',exceptions,
                      'sanitized violations',violations);
        if (await chat?.isVisible()) {
            await page.screenshot({path:join(out,'diagnostic.png')});
            console.error((await chat.innerText()).slice(0,390));
        }
    } catch(diagnosticError) {
        failures.push(diagnosticError);
    }
} finally {
    try {
        await browser.close();
    } catch(closeError) {
        failures.push(closeError);
    }
}
// Include events received while closing. A close error cannot hide a failed check.
if (observation) {
    try {
        console.log('Binding and release status',bindings);
        assert.ok(bindings.filter(x=>x[2]==='POST').length>=5 && bindings.every(x=>x[1]==='A'));
        assert.ok(bindings.filter(x=>x[2]==='DELETE').length>=4);
        assert.ok(files.length>=20 && files.some(x=>x[1]==='image') && files.some(x=>x[1]==='stylesheet'));
        assert.ok(exceptions.length>=1 && exceptions.every(([where,name,syntax])=>where==='reject' &&
            name==='Uncaught SyntaxError' && syntax),'unexpected or missing page error');
        assert.deepEqual(violations,[]);
    } catch(checkError) {
        failures.unshift(checkError);
    }
}
if (failures.length===1) throw failures[0];
if (failures.length>1) throw new AggregateError(failures,'Web Chat observer failed');
writeFileSync(join(out,'browser.json'),JSON.stringify({status:'PASS',...observation,
    screenshots:shots,exceptions,bindings,files,violations},null,2),{flag:'wx'});
