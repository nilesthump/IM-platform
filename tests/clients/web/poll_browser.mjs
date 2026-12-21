// Real trusted input in Edge. Only the group owner test harness uses the control directory.
import {readFileSync, writeFileSync, renameSync, existsSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';
import assert from 'node:assert/strict';

const {chromium}=await import(pathToFileURL(join(process.env.USERPROFILE,
    '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs')));
const {host,group,login,pins,out,control,packages,damageReceipt}=JSON.parse(readFileSync(0,'utf8'));
const viewport={width:1440,height:940};
const guest=host.replace('localhost','render.localhost');
const files=[], bindings=[], votes=[], faults=[], screenshots=[], failures=[];
const browser=await chromium.launch({
    executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    headless:true,chromiumSandbox:true,
    args:['--disable-gpu','--no-proxy-server','--host-resolver-rules=MAP render.localhost 127.0.0.1',
        '--ignore-certificate-errors-spki-list='+pins.join(',')],
});
let page, chat, damagedMessage, stage='initial', index=0;
try {
    page=await browser.newPage({viewport,deviceScaleFactor:1});
    page.setDefaultTimeout(32000);
    page.on('pageerror',e=>faults.push([stage,e.name]));
    const pending=new WeakMap();
    page.on('request',req=>pending.set(req,stage));
    page.on('requestfailed',req=>{
        if(req.failure()?.errorText!=='net::ERR_ABORTED') faults.push([pending.get(req),'transport']);
    });
    page.on('response',response=>{
        const request=response.request(), {origin, pathname}=new URL(response.url());
        const row=[pending.get(request),request.method(),response.status()];
        if(origin===guest){
            files.push([...row,request.resourceType()]);
            if(response.status()!==200 || request.headers().authorization || request.headers().cookie ||
               request.redirectedFrom() || response.headers()['cache-control']!=='no-store') faults.push([...row,'guest']);
        } else if(origin!==host) faults.push([...row,'foreign']);
        else if(pathname.includes('/loads')){
            const kind=pathname.endsWith('/poll/loads')?'poll':'presentation';
            bindings.push([...row,kind]);
            if(!request.headers().authorization || response.headers()['cache-control']!=='no-store' ||
               response.status()!==(request.method()==='POST'?200:204)) faults.push([...row,'binding']);
        } else if(pathname.endsWith('/poll') && request.method()==='POST') votes.push(row);
    });
    chat=page.locator('.chat-view');
    const frame=chat.locator('iframe'), region=chat.locator('.group-surface');
    const fallback='午餐 · 米饭 / 面条';
    const row=chat.locator('article').filter({has:page.getByText(fallback,{exact:true})});
    const options=chat.locator('.poll-options button');
    const text=async value=>chat.getByText(value,{exact:true}).first().waitFor();
    const button=name=>page.getByRole('button',{name,exact:true});

    async function action(step,revision){
        stage=step;
        const path=join(control,String(index++));
        writeFileSync(path+'.temp',step,{flag:'wx'});
        renameSync(path+'.temp',path+'.request');
        const end=Date.now()+65000;
        while(!existsSync(path+'.ready') && Date.now()<end) await sleep(100);
        assert.equal(readFileSync(path+'.ready','utf8'),String(revision));
    }

    async function loaded(name){
        const poll=name==='Poll';
        await region.locator('iframe').waitFor();
        await page.frameLocator('.chat-view iframe').getByText(name,{exact:true}).waitFor();
        await chat.locator('.group-surface[data-reason="custom"][data-slot="'+
            (poll?'message_renderer':'conversation_surface')+'"]').waitFor();
        assert.equal(await frame.count(),1);
        assert.ok(await frame.evaluate((f,site)=>f.credentialless===true &&
            f.sandbox.value==='allow-scripts' && f.referrerPolicy==='no-referrer' &&
            Array.from(document.querySelectorAll('meta[http-equiv]')).some(e=>e.content==='frame-src '+site),
            guest+'/frame'));
        assert.equal(await region.getAttribute('data-version'),'1.0.0');
        assert.equal(await region.getAttribute('data-revision'),poll?'1':name==='Echo'?'3':'2');
    }

    async function snap(name){
        await page.evaluate(()=>document.fonts.ready);
        const settings=await page.evaluate(()=>{
            const root=document.documentElement, s=document.querySelector('.group-surface');
            const list=document.querySelector('.messages');
            list.scrollTop=list.scrollHeight;
            const area=document.querySelector('.composer').getBoundingClientRect();
            return {...s.dataset,theme:root.dataset.theme,language:root.lang,
                pollFailure:document.querySelector('.poll-fallback')?.dataset.reason,
                font:root.style.getPropertyValue('--font-size'),density:root.dataset.density,
                historyHeight:list.getBoundingClientRect().height,composeBottom:area.bottom,
                overflow:[root,s,list].some(el=>el.scrollWidth>el.clientWidth+1)};
        });
        const file=name+'.png';
        const png=await page.screenshot({path:join(out,file),animations:'disabled'});
        screenshots.push({file,stage,...settings,sha256:createHash('sha256').update(png).digest('hex')});
        console.log('Captured',name,settings.language,settings.theme,settings.font,settings.density);
        assert.ok(!settings.overflow && settings.composeBottom<=viewport.height+1 && settings.historyHeight>=70,
                  'layout outside viewport');
    }

    async function send(command){
        const composer=chat.locator('.composer');
        await composer.locator('textarea').fill(command);
        await composer.locator('button.primary').click();
        await chat.locator('article').filter({has:page.getByText(command,{exact:true})})
            .getByText('Confirmed',{exact:true}).waitFor();
    }

    async function inspect(){
        const toggle=row.locator('button[aria-expanded]');
        if(await toggle.getAttribute('aria-expanded')==='true') await toggle.click();
        await toggle.click();
        await loaded('Poll');
        await row.getByText(packages.poll.rendererHash,{exact:true}).waitFor();
        assert.equal(await options.count(),2);
    }

    async function theme(which,font,density,language){
        await page.locator('.rail-footer button').first().click();
        await page.locator('.theme-options button').nth(which==='cold'?0:1).click();
        await page.locator('.settings select').first().selectOption(String(font));
        await page.locator('.settings select').last().selectOption(density);
        await page.locator('.language-list button[lang="'+language+'"]').click();
        await page.locator('.rail nav button').first().click();
        await loaded('Echo');
        await inspect();
        assert.ok(await options.last().isDisabled());
    }

    async function denied(){
        await row.locator('.poll-fallback[data-reason="http-403"]').waitFor();
        await loaded('Echo');
        assert.equal(await options.count(),0);
        await row.getByText(packages.poll.rendererHash,{exact:true}).waitFor();
        await row.getByText('1.0.0',{exact:true}).waitFor();
    }

    await page.goto(host+'/');
    const form=page.locator('.login-card');
    await form.locator('input[autocomplete="username"]').fill(login.username);
    await form.locator('input[type=password]').fill(login.password);
    await form.locator('button.primary').click();
    await page.locator('.connection').filter({hasText:'Online'}).waitFor();
    await page.locator('button.conversation').filter({hasText:group.slice(0,8)}).click();
    await text('Inactive');
    await snap('01-empty');
    await action('declarative',1);
    await text('Morning walk');
    assert.equal(await region.getAttribute('data-version'),'1.0.0');
    await snap('02-declarative');
    await action('custom',2);
    await loaded('Trail journal');
    await snap('03-custom');
    await button('Default view').click();
    await chat.locator('[data-reason="explicit-default"]').waitFor();
    await frame.waitFor({state:'detached'});
    await snap('04-default');
    await button('Follow group').click();
    await loaded('Trail journal');
    await action('revoke',2);
    await frame.waitFor({state:'detached'});
    await text('Inactive');
    await snap('05-revoked');
    await action('restore',2);
    await loaded('Trail journal');
    await send('Morning walk.');
    await snap('06-restored');
    await action('echo',3);
    await loaded('Echo');
    await send('/echo Hello');
    await text('Echo: Hello');
    await snap('07-echo');
    await action('poll',3);
    await send('/poll 午餐');
    await text(fallback);
    await snap('08-fallback');
    await inspect();
    await text('Choose one option');
    await snap('09-poll');
    // A real Edge click in the trusted panel is required for each of these steps.
    await options.filter({hasText:'面条'}).click();
    await button('Confirm vote').waitFor();
    assert.equal(await options.last().getAttribute('aria-pressed'),'true');
    await action('selected',3);
    assert.deepEqual(votes,[]);
    await snap('10-selected');
    if(damageReceipt){
        const [reply]=await Promise.all([
            page.waitForResponse(r=>r.request().method()==='POST' && new URL(r.url()).pathname.endsWith('/poll')),
            button('Confirm vote').click(),
        ]);
        damagedMessage=new URL(reply.url()).pathname.split('/').at(-2);
        assert.equal(reply.url(),host+'/v1/groups/'+group+'/messages/'+damagedMessage+'/poll');
        assert.equal(reply.status(),200);
        assert.equal(reply.headers()['cache-control'],'no-store');
        assert.equal(reply.headers()['content-type'],'application/json');
        assert.ok(await reply.text()==='{}','expected missing receipt fields');
        const issue=row.locator('.poll-fallback[data-reason="wire"]');
        await issue.waitFor();
        assert.equal(await issue.innerText(),'Vote unconfirmed');
        await loaded('Echo');
        assert.equal(await options.count(),0);
        await row.getByText(packages.poll.rendererHash,{exact:true}).waitFor();
        await row.getByText('1.0.0',{exact:true}).waitFor();
        await snap('10b-unconfirmed');
        await action('counted',3);
        await inspect();
    } else {
        await button('Confirm vote').click();
    }
    await text('Your vote was counted');
    assert.ok(await options.last().isDisabled());
    await options.last().getByText('1 vote',{exact:true}).waitFor();
    if(!damageReceipt) await action('counted',3);
    await snap('11-counted');
    await action('withdraw',3);
    await denied();
    await snap('12-withdrawn');
    await action('restoreVote',3);
    await inspect();
    await text('Your vote was counted');
    await snap('13-vote-restored');
    await theme('cold',14,'compact','zh-CN');
    await snap('14-cold-min');
    await theme('warm',20,'spacious','ja-JP');
    await snap('15-warm-max');
    await theme('warm',16,'comfortable','en');
    await text('Your vote was counted');
    await snap('16-warm');
    await action('upgrade',3);
    await denied();
    await snap('17-upgraded');
    await button('Sign out').click();
    await form.waitFor();
    assert.deepEqual(await page.evaluate(()=>Object.keys(localStorage).sort()),
                     ['plugworldim.appearance.v1','plugworldim.language.v1']);
    assert.equal(await page.evaluate(()=>sessionStorage.length),0);
} catch(error) {
    failures.push(error);
    try {
        console.error('Last stage',stage,'screenshots',screenshots.length,'observer faults',faults);
        if(await chat?.isVisible()) await page.screenshot({path:join(out,'diagnostic.png')});
    } catch(diagnosticError) {
        failures.push(diagnosticError);
    }
} finally {
    try { await browser.close(); }
    catch(closeError) { failures.push(closeError); }
}
// Keep the first failure and any close-time failures. No partial PASS receipt.
if(failures.length) throw new AggregateError(failures,'Edge run failed');
assert.equal(screenshots.length,damageReceipt?18:17);
assert.deepEqual(votes,[['selected','POST',200]]);
assert.deepEqual(faults,[]);
assert.ok(bindings.filter(x=>x[1]==='POST' && x[3]==='poll').length>=5);
assert.ok(bindings.filter(x=>x[1]==='DELETE').length>=8);
assert.ok(files.some(x=>x[3]==='image') && files.some(x=>x[3]==='stylesheet'));
writeFileSync(join(out,'browser.json'),JSON.stringify({status:'PASS',browser:browser.version(),viewport,
    screenshots,files,bindings,votes,faults,damagedMessage},null,2),{flag:'wx'});
