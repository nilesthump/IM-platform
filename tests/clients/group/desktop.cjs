const assert=require('node:assert/strict'),path=require('node:path');
const {Workspace}=require(path.join(process.argv[2],'desktop/src/application/ui/workspace.js'));
const {ApiFailure}=require(path.join(process.argv[2],'desktop/src/application/ui/auth.js'));
const A='10000000-0000-4000-8000-000000000001',B='10000000-0000-4000-8000-000000000002',C='30000000-0000-4000-8000-000000000001',R='40000000-0000-4000-8000-000000000001',time='2026-10-18T06:30:00Z';
const rows=[A,B].map(id=>({conversationId:C,kind:'GROUP',createdBy:A,createdAt:time,member:{user:{userId:id,username:'user',displayName:'Same'},role:id===A?'OWNER':'MEMBER',joinedAt:time}}));
(async()=>{
 // Exercise the real Workspace while a bind-time read is superseded by add's read.
 const deferred=()=>{let resolve,reject;const promise=new Promise((yes,no)=>{resolve=yes;reject=no});return {promise,resolve,reject}};
 for(const unknown of [false,true]){
  const app=new Workspace(),initial=deferred(),entered=deferred();let puts=0,gets=0;
  const failure=unknown?new Error('owned unexpected friend read'):new ApiFailure('connection_unavailable');
  app.auth={add:async()=>{puts++;return C},friends:()=>{gets++;if(gets===1){entered.resolve();return initial.promise}if(gets===2)return Promise.reject(failure);return Promise.resolve([])}};
  const repo={cursor:async()=> '1',conversationIds:async()=>[],messages:async()=>[]};
  const pending=app.refreshFriends(repo,0);await entered.promise;
  if(unknown)await assert.rejects(app.add(B),e=>e===failure);else await app.add(B);
  initial.resolve([]);await pending;
  assert.equal(app.state.friendsStatus,'error','failed replacement read must end loading');assert.equal(app.state.busy,false);
  assert.equal(puts,1);assert.equal(gets,2);
  await app.refreshFriends(repo,0);
  assert.equal(app.state.friendsStatus,'ready');assert.deepEqual(app.state.friends,[]);
  assert.equal(puts,1,'read recovery must never replay the committed PUT');assert.equal(gets,3);
 }
 for(const retire of ['generation','owner','revision']){
  const app=new Workspace(),read=deferred(),entered=deferred();
  app.auth={add:async()=>C,friends:()=>{entered.resolve();return read.promise}};
  const pending=app.add(B);await entered.promise;
  if(retire==='generation')app.generation++;else if(retire==='owner')app.auth={};else app.friendRevision++;
  app.state={...app.state,friendsStatus:'ready',error:null,busy:false};
  read.reject(new ApiFailure('connection_unavailable'));await pending;
  assert.equal(app.state.friendsStatus,'ready',retire+' must retire failed GET');assert.equal(app.state.error,null);
 }
 {
  const app=new Workspace(),primary=new Error('owned read failure'),observer=new Error('owned observer failure');
  app.auth={add:async()=>C,friends:async()=>{throw primary}};
  app.observe(()=>{if(!app.state.busy)throw observer});
  await assert.rejects(app.add(B),e=>e instanceof AggregateError&&e.errors[0]===primary&&e.errors[1]===observer);
  assert.equal(app.state.friendsStatus,'error');
 }
 console.log('Desktop actual friend PUT/GET failure, GET-only recovery, unknown/observer and stale ownership PASS');
 let mutations=0;const bodies=[];let failScan=false;
 global.window={__TAURI_INTERNALS__:{invoke:async(command,args)=>{
  assert.equal(command,'native_https');let value,status=200;
  if(args.method==='POST'){bodies.push(args.body);if(++mutations===1)throw 'HTTPS transport unavailable';const body=JSON.parse(Buffer.from(args.body).toString());value={requestId:body.requestId,conversationId:C,addedMemberUserIds:args.url.endsWith('/members')?[B]:[A,B],createdAt:time};status=args.url.endsWith('/members')?200:201;}
  else {const q=new URL(args.url).searchParams;value={requestId:q.get('requestId'),items:failScan?[rows[1],rows[0]]:rows,hasMore:false,next:{afterConversationId:'',afterMemberUserId:''}}}
  return [status,{'content-type':'application/json','cache-control':'no-store'},Array.from(Buffer.from(JSON.stringify(value)))];
 }}};
 const app=new Workspace();app.state={...app.state,session:{userId:A,sessionId:R,sessionEpoch:1n,accessToken:'controlled-only'}};
 await app.createGroup([B]);assert.equal(app.state.groupStatus,'unconfirmed');await app.retryGroup();assert.equal(app.state.groupStatus,'success');assert.deepEqual(bodies[0],bodies[1]);assert.equal(app.state.groups.length,2);assert.equal(app.state.selected,C);assert.equal(app.state.page,'Chat');
 await app.createGroup([B],C);assert.equal(app.state.groupStatus,'success');assert.equal(app.state.selected,C,'adding to the active group must not toggle it closed');assert.equal(app.state.page,'Chat');
 failScan=true;await app.refreshGroups();assert.equal(app.state.groups.length,2);assert.equal(app.state.groupError,'protocol');
 const unknown=new Error('controlled native bug');window.__TAURI_INTERNALS__.invoke=async()=>{throw unknown};await assert.rejects(()=>app.refreshGroups(),e=>e===unknown);
 await app.stop();assert.equal(app.state.groups.length,0);assert.equal(app.groupOperation,undefined);
 console.log('Group Desktop actual native adapter retry/snapshot/unknown/isolation behavior PASS');
 // Only the literal native invoke is controlled: compiled nativeFetch, GroupHttp
 // and Workspace must propagate unexpected failures, even after retirement.
 for(const name of ['Error','InvalidStateError','DataCloneError','AbortError'])for(const method of ['POST','GET'])for(const retired of [false,true]){
  const app=new Workspace(),entered=deferred(),pendingNative=deferred();
  const cause=name==='Error'?new Error('owned native bug'):new DOMException('owned native bug',name);
  let calls=0;
  window.__TAURI_INTERNALS__.invoke=async(command,args)=>{assert.equal(command,'native_https');assert.equal(args.method,method);calls++;entered.resolve();return pendingNative.promise;};
  app.state={...app.state,session:{userId:A,sessionId:R,sessionEpoch:1n,accessToken:'controlled-only'}};
  const pending=method==='POST'?app.createGroup([B]):app.refreshGroups();await entered.promise;
  if(retired){await app.stop();app.state={...app.state,session:{userId:B,sessionId:R,sessionEpoch:1n,accessToken:'controlled-only'}};}
  const before=app.state,rejection=assert.rejects(pending,e=>e===cause,name+' must retain the same cause');
  pendingNative.reject(cause);await rejection;
  assert.equal(app.state,before,'unknown failure must not publish a fabricated transport state');assert.equal(calls,1);
  if(retired)assert.equal(app.groupOperation,undefined,'retirement clears the old operation');
  else if(method==='POST')assert.equal(app.groupOperation.account,A,'unknown commit must not discard original identity');
 }
 // Workspace creates fresh, unexposed signals and does not cancel group calls.
 // Exercise real adapter cancellation via its actual GroupHttp, with an owned
 // signal: cancellation must reject as AbortError, never as GroupFailure.
 for(const phase of ['before-invoke','after-invoke']){
  const app=new Workspace(),controller=new AbortController();let calls=0;
  app.state={...app.state,session:{userId:A,sessionId:R,sessionEpoch:1n,accessToken:'controlled-only'}};
  window.__TAURI_INTERNALS__.invoke=async(command,args)=>{
   assert.equal(command,'native_https');calls++;controller.abort();
   return [201,{'content-type':'application/json','cache-control':'no-store'},Array.from(Buffer.from(JSON.stringify({requestId:R,conversationId:C,addedMemberUserIds:[A,B],createdAt:time})))];
  };
  if(phase==='before-invoke')controller.abort();
  const before=app.state;
  await assert.rejects(app.groupHttp().mutate(R,[B],controller.signal),e=>e instanceof DOMException&&e.name==='AbortError');
  assert.equal(calls,phase==='before-invoke'?0:1);assert.equal(app.state,before);
 }
 console.log('Desktop actual native/group/workspace DOM cause, account retirement and real signal cancellation PASS');
 // A confirmed mutation must not defer its navigation until an older member read finishes.
 for(const next of ['create','manual','retired','unknown']){
  const app=new Workspace(),held=deferred(),entered=deferred(),later='30000000-0000-4000-8000-000000000002';
  const sentinel=new Error('owned stale member read');let posts=0,gets=0;
  window.__TAURI_INTERNALS__.invoke=async(command,args)=>{
   assert.equal(command,'native_https');let value,status=200;
   if(args.method==='POST'){const q=JSON.parse(Buffer.from(args.body).toString());value={requestId:q.requestId,conversationId:++posts===1?C:later,addedMemberUserIds:[A,B],createdAt:time};status=201;}
   else{if(++gets===1){entered.resolve();await held.promise;}const q=new URL(args.url).searchParams;value={requestId:q.get('requestId'),items:rows,hasMore:false,next:{afterConversationId:'',afterMemberUserId:''}};}
   return [status,{'content-type':'application/json','cache-control':'no-store'},Array.from(Buffer.from(JSON.stringify(value)))];
  };
  app.state={...app.state,session:{userId:A,sessionId:R,sessionEpoch:1n,accessToken:'controlled-only'}};
  const first=app.createGroup([B]);await entered.promise;
  if(next==='create')await app.createGroup([B]);else{if(next==='retired')await app.stop();await app.open(later);}
  assert.equal(app.state.selected,later);
  if(next==='unknown'){const rejection=assert.rejects(first,e=>e===sentinel);held.reject(sentinel);await rejection;}else{held.resolve();await first;}
  assert.equal(app.state.selected,later,next+': old read must preserve latest navigation');
  assert.equal(posts,next==='create'?2:1);assert.equal(gets,next==='create'?2:1);
 }
 console.log('Desktop delayed member read preserves later CREATE/manual selection, retired generation and unknown cause PASS');
 {
  const app=new Workspace(),opening=deferred(),entered=deferred();let calls=0;
  window.__TAURI_INTERNALS__.invoke=async(command,args)=>{
   assert.equal(command,'native_https');assert.equal(args.method,'POST','retired open must not start a member read for the new account');calls++;
   const q=JSON.parse(Buffer.from(args.body).toString());return [201,{'content-type':'application/json','cache-control':'no-store'},Array.from(Buffer.from(JSON.stringify({requestId:q.requestId,conversationId:C,addedMemberUserIds:[A,B],createdAt:time})))];
  };
  app.state={...app.state,session:{userId:A,sessionId:R,sessionEpoch:1n,accessToken:'controlled-only'}};
  app.sync={openConversation:()=>{entered.resolve();return opening.promise},close:async()=>{}};
  const pending=app.createGroup([B]);await entered.promise;await app.stop();
  app.state={...app.state,session:{userId:B,sessionId:R,sessionEpoch:1n,accessToken:'controlled-only'}};
  opening.resolve();await pending;assert.equal(calls,1);assert.equal(app.state.selected,'');assert.deepEqual(app.state.groups,[]);
 }
 console.log('Desktop retired post-confirmation Sync cannot refresh a replacement account PASS');

 const until=async ready=>{
  for(let i=0;i<100&&!ready();i++)await new Promise(resolve=>setTimeout(resolve,2));
  assert(ready());
 };
 // A token rotation rebinds the real Workspace and rechecks membership with
 // the new token. Neither service nor identity changes may carry the choice.
 {
  const {positive}=require('../../../contracts/fixtures/registry/surface-v2.1.json');
  const {package:pkg,packageHash}=positive.find(v=>v.name==='declarative').request;
  const {pluginId,version}=pkg.manifest;
  for(const change of ['token','sessionId','sessionEpoch','userId','endpoint']){
   const app=new Workspace();
   const prior={userId:A,sessionId:R,sessionEpoch:1n,accessToken:crypto.randomUUID()};
   const next={...prior,accessToken:crypto.randomUUID()};
   if(change==='sessionId')next.sessionId=crypto.randomUUID();
   if(change==='sessionEpoch')next.sessionEpoch++;
   if(change==='userId')next.userId=B;
   const expiries=[];
   app.socket=(_,expire)=>{expiries.push(expire);return {close(){}}};
   let downloads=0,reads=0;
   app.auth={session:prior,refresh:async()=>app.auth.session=next,
    profile:async()=>rows.find(r=>r.member.user.userId===app.auth.session.userId).member.user,friends:async()=>[]};
   window.__TAURI_INTERNALS__.invoke=async(command,args)=>{
    if(command==='database_query'){
     if(args.sql==='PRAGMA user_version')return [['2']];
     if(args.sql.includes('FROM user_cursor'))return [['0']];
     return [];
    }
    assert.equal(command,'native_https');
    assert.ok(args.headers.authorization==='Bearer '+app.auth.session.accessToken);
    const url=new URL(args.url),requestId=url.searchParams.get('requestId');
    const reply=body=>[200,{'content-type':'application/json','cache-control':'no-store'},Array.from(Buffer.from(JSON.stringify({...body,requestId})))];
    if(url.pathname==='/v1/conversations')return reply({items:rows,hasMore:false,next:{afterConversationId:'',afterMemberUserId:''}});
    if(url.pathname==='/v1/groups/'+C+'/presentation'){
     reads++;
     return reply({conversationId:C,revision:4,presentation:{pluginId,version,purpose:'TEST',packageHash,permissions:['ui.conversation_surface']}});
    }
    assert(url.pathname.includes('/registry/'));
    downloads++;
    return reply({packageHash,package:pkg});
   };
   try{
    await app.bind(prior,app.operation);
    await until(()=>!app.groupScanning);
    const old=app.chat,oldSync=app.sync;
    await old.host.preferDefault(C,true);
    assert.equal(old.surface.current.reason,'explicit-default');
    if(change==='endpoint')app.state.endpoint='https://other.invalid';
    await app.refresh();
    assert.equal(old.surface.current,undefined);
    assert.notEqual(app.chat,old);
    old.notify=()=>assert.fail('Retired Sync notification');
    oldSync.onGroupChange(C);
    old.expired();
    expiries[0]();
    assert.ok(app.state.session===next,'Retired callbacks must not expire a replacement binding');
    await app.chat.host.open(C);
    assert.equal(app.chat.surface.isDefault(C),change==='token',change);
    assert.equal(downloads,change==='token'?0:1);
    if(change==='token'){
     assert.equal(reads,2);
     assert.equal(app.chat.surface.current.reason,'explicit-default');
     await app.chat.host.preferDefault(C,false);
    }
    assert.equal(app.chat.surface.current.checked.kind,'declarative');
    assert.equal(downloads,1);
   }finally{await app.stop();}
  }
 }
 console.log('Desktop refresh preserves only same-session opt-outs and rechecks with the rotated credential PASS');
 // Exercise the Desktop session/IPC boundary with real signed bytes. These
 // controlled commands do not replace the Windows controller acceptance run.
 {
  const {DesktopSurface}=require(path.join(process.argv[2],'desktop/src/application/ui/surface.js'));
  const {positive}=require('../../../contracts/fixtures/registry/surface-v2.1.json');
  const session={userId:A,sessionId:R,sessionEpoch:1n,accessToken:'controlled-only'};
  const app=new Workspace(),chat=app.chat=new DesktopSurface('https://fixture.invalid',session,()=>assert.fail('Unexpected expiry'));
  const history=require('../../../contracts/fixtures/sync-plugin/history.json').reads.find(v=>v.response?.plugin&&v.response.conversationId!==C).response;
  const {messageId,conversationId,seq,plugin}=history;
  app.state={...app.state,session,connection:'ready',selected:conversationId,
    messages:[[R,B,plugin.fallbackText,'SENT',messageId,String(seq),time]]};
  let current=positive.find(v=>v.name==='custom').request,allow=true,held,unknown;
  const calls=[],views=[];
  global.document=new EventTarget();
  global.window=Object.assign(new EventTarget(),{__TAURI_INTERNALS__:{
   transformCallback:()=>1,
   invoke:async(command,args)=>{
    calls.push({command,args});
    if(command!=='native_https'){
     assert(!JSON.stringify(args).includes(session.accessToken));
     return;
    }
    assert.equal(args.headers.authorization,'Bearer '+session.accessToken);
    const url=new URL(args.url),requestId=url.searchParams.get('requestId');
    const reply=body=>[200,{'content-type':'application/json','cache-control':'no-store'},Array.from(Buffer.from(JSON.stringify({...body,requestId})))];
    if(url.pathname.endsWith('/plugin-history')){
     assert.equal(args.responseLimit,6*1024*1024);
     if(unknown)throw unknown;
     if(held)await held.promise;
     return reply(history);
    }
    const {packageHash,package:pkg}=current;
    if(url.pathname.endsWith('/presentation')){
     assert.equal(args.responseLimit,16384);
     const {pluginId,version}=pkg.manifest;
     const presentation=allow?{pluginId,version,purpose:'TEST',packageHash,permissions:['ui.conversation_surface']}:null;
     return reply({conversationId,revision:7,presentation});
    }
    assert.equal(args.responseLimit,8388608);
    return reply({packageHash,package:pkg});
   }
  }});
  global.cancelAnimationFrame=()=>{};
  global.requestAnimationFrame=()=>1;
  const signal=new AbortController().signal;
  await assert.rejects(app.details(C,messageId,signal),{reason:'binding'});
  await assert.rejects(app.details(conversationId,R,signal),{reason:'binding'});
  assert.equal(calls.length,0);
  assert.deepEqual(await app.details(conversationId,messageId,signal),plugin);
  unknown=new Error('native programming error');
  await assert.rejects(app.details(conversationId,messageId,signal),e=>e===unknown);
  unknown=undefined;
  const detach=chat.attach(conversationId,{},state=>views.push(state));
  const commands=command=>calls.filter(c=>c.command===command).map(c=>c.args);
  try{
   await until(()=>commands('surface_prepare').length);
   const first=commands('surface_prepare')[0];
   await chat.preferDefault(true);
   assert.equal(views.at(-1).reason,'explicit-default');
   assert.deepEqual(commands('surface_close'),[{id:first.id}]);
   first.events.onmessage('ready');
   assert.equal(commands('surface_load').length,0);
   await chat.preferDefault(false);
   const second=commands('surface_prepare')[1];
   second.events.onmessage('ready');
   await until(()=>commands('surface_load').length);
   assert.deepEqual(Object.keys(commands('surface_load')[0]).sort(),['id','images','script','style']);
   const entry=current.package.payloads.find(p=>p.path===current.package.manifest.rendererEntry);
   assert.deepEqual(commands('surface_load')[0].script,Array.from(Buffer.from(entry.base64,'base64')));
   second.events.onmessage('loaded');
   assert.equal(views.at(-1).reason,'custom');
   allow=false;
   await chat.host.refresh();
   assert.equal(views.at(-1).reason,'no-selection');
   assert.equal(views.at(-1).revision,7n);
   assert.equal(commands('surface_close').at(-1).id,second.id);
   second.events.onmessage('loaded');
   assert.equal(views.at(-1).reason,'no-selection');
   allow=true;current=positive.find(v=>v.name==='declarative').request;
   await chat.notify(C);
   assert.equal(views.at(-1).reason,'no-selection');
   await chat.notify(conversationId);
   assert.equal(views.at(-1).reason,'declarative');
   held=deferred();
   const late=app.details(conversationId,messageId,signal);
   app.page('Friends');held.resolve();
   await assert.rejects(late,{reason:'cancelled'});
   assert.equal(app.state.messages[0][2],plugin.fallbackText);
  }finally{detach();await app.stop();}

  // Keep the actual Send and Sync subscriptions live across a nonterminal
  // refresh failure. Only credentials, socket and native commands are controlled.
  const guestInvoke=window.__TAURI_INTERNALS__.invoke;
  current=positive.find(v=>v.name==='custom').request;
  const results=[];
  for(const phase of ['control','pending','failed']){
   const bound=new Workspace(),rotation=deferred();
   let socket,bindId,event,release;
   bound.socket=()=>socket={send(text){
    const frame=JSON.parse(text);
    assert.equal(frame.type,'auth.bind');
    bindId=frame.requestId;
   },close(){}};
   bound.auth={session,refresh:()=>rotation.promise,profile:async()=>rows[0].member.user,friends:async()=>[],logout:async()=>{}};
   window.__TAURI_INTERNALS__.invoke=async(command,args)=>{
    if(command==='database_query'){
     if(args.sql==='PRAGMA user_version')return [['2']];
     if(args.sql.includes('FROM user_cursor'))return [['0']];
     return [];
    }
    if(command==='database_transaction')return;
    if(command!=='native_https'||args.responseLimit)return guestInvoke(command,args);
    assert.equal(args.headers.authorization,'Bearer '+session.accessToken);
    const url=new URL(args.url),requestId=url.searchParams.get('requestId');
    const reply=body=>[200,{'content-type':'application/json','cache-control':'no-store'},Array.from(Buffer.from(JSON.stringify(body)))];
    if(url.pathname==='/v1/conversations')return reply({requestId,items:rows.map(r=>({...r,conversationId})),hasMore:false,next:{afterConversationId:'',afterMemberUserId:''}});
    const request=JSON.parse(Buffer.from(args.body).toString());
    const page={requestId:request.requestId,syncVersion:'1.0',hasMore:false};
    if(url.pathname==='/v1/sync/user')return reply({...page,type:'sync.user.page',events:event?[event]:[],nextCursor:event?.cursor??request.cursor});
    assert.equal(url.pathname,'/v1/sync/conversation');
    return reply({...page,type:'sync.conversation.page',conversationId,messages:[]});
   };
   try{
    await bound.bind(session,bound.operation);
    socket.onopen();
    socket.onmessage({data:JSON.stringify({protocolVersion:'1.0',type:'auth.ack',requestId:bindId,
     payload:{status:'bound',userId:A,sessionId:R,sessionEpoch:1,clientType:'DESKTOP'}})});
    await bound.sync.send.idle();
    await bound.sync.idle();
    assert.equal(bound.state.connection,'ready');
    assert.equal(bound.state.sync,'idle');
    await bound.open(conversationId);
    allow=false;
    const updates=[];
    release=bound.chat.attach(conversationId,{},state=>updates.push(state));
    await until(()=>updates.at(-1)?.reason==='no-selection');
    const refresh=phase==='control'?undefined:bound.refresh();
    if(phase==='failed'){
     rotation.reject(new ApiFailure('connection_unavailable'));
     await refresh;
     assert.equal(bound.state.error,'connection_unavailable');
    }
    assert.equal(bound.state.busy,phase==='pending');
    assert.ok(bound.state.session===session);
    const reads=()=>commands('native_https').filter(a=>a.url.includes('/presentation?')).length;
    const before=reads();
    event={kind:'plugin.changed',eventId:crypto.randomUUID(),subjectId:conversationId,cursor:'1',revision:1};
    await bound.sync.synchronize();
    assert.equal(bound.state.sync,'idle');
    const rechecks=reads()-before;
    allow=true;
    await bound.chat.notify(conversationId);
    const guest=commands('surface_prepare').at(-1);
    guest.events.onmessage('ready');
    await until(()=>commands('surface_load').at(-1)?.id===guest.id);
    guest.events.onmessage('loaded');
    assert.equal(updates.at(-1).reason,'custom');
    socket.onclose();
    assert.equal(bound.sync.send.state.connection,'offline');
    results.push({phase,rechecks,connection:bound.state.connection,closed:commands('surface_close').at(-1)?.id===guest.id,
     released:bound.chat.surface.current===undefined});
    if(phase==='pending'){
     await bound.logout();
     rotation.resolve(session);
     await refresh;
     assert.equal(bound.state.session,null);
     assert.equal(bound.chat,undefined,'A late refresh cannot reopen the logged-out account');
    }
   }finally{release?.();await bound.stop();}
  }
  assert.deepEqual(results,['control','pending','failed'].map(phase=>({phase,rechecks:1,connection:'offline',closed:true,released:true})));
  console.log('Desktop signed custom view, Sync recheck and disconnect during and after refresh failure PASS');
 }
 console.log('Desktop actual Chat authorization, signed bytes, native cancellation, same-revision revocation and bound history PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
