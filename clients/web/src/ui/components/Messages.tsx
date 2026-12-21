import type {ChatSurface} from '../../application/surface.js';
import {useText} from "../i18n/context.js";
import React from "react";
import type {WebClient} from "../../application/client.js";
import type {PluginReference} from "../../../../shared/plugin-sdk/src/history.js";
import {SurfaceFailure} from "../../../../shared/plugin-sdk/src/preflight.js";
import type {View} from "../../application/client.js";
import type {MemoryRepository} from "../../application/repository.js";
function Details({chat,conversation,messageId,details}:{chat?:ChatSurface;conversation:string;messageId:string;details:WebClient['details']}) {
  const t=useText();
  const [info,setInfo]=React.useState<PluginReference|null|'loading'|'failed'>('loading');
  const [failure,setFailure]=React.useState<string>();
  React.useLayoutEffect(()=>{
    setFailure(undefined);
    const request=new AbortController();
    async function read(){
      try {
        const data=await details(conversation,messageId,request.signal);
        if(request.signal.aborted)return;
        setInfo(data);
        if(data && chat) await chat.inspect({group:conversation,messageId:messageId,reference:data},request.signal,setFailure);
      } catch(error) {
        if(!(error instanceof SurfaceFailure))throw error;
        if(!request.signal.aborted)setInfo('failed');
      }
    }
    void read();
    return ()=>request.abort();
  },[chat,details,conversation,messageId]);
  if(!info)return <small>{t('history.text')}</small>;
  if(typeof info==='string')return <small role="status">{t(info==='loading'?'group.loading':'history.failed')}</small>;
  return <>
    {failure&&<div role="status" className="poll-fallback" data-reason={failure}>
      {t(failure==='vote-unconfirmed'?'poll.unconfirmed':failure==='http-403'?'poll.unavailable':'poll.loadFailed')}
    </div>}
    <dl className="history-reference">
    <dt>{t('history.plugin')}</dt><dd><bdi>{info.pluginId}</bdi></dd>
    <dt>{t('history.version')}</dt><dd><bdi>{info.pluginVersion}</bdi></dd>
    <dt>{t('history.renderer')}</dt><dd><bdi>{info.rendererRef}</bdi></dd>
  </dl></>;
}
export function Messages({chat,v,messages,retry,details}:{chat?:ChatSurface;v:Pick<View,"user"|"groups"|"connection"|"authBusy">;details:WebClient['details'];messages:ReturnType<MemoryRepository["snapshot"]>;retry:(conversation:string,request:string)=>void}){
  const t=useText();
  const [expanded,expand]=React.useState<string>();
  React.useEffect(()=>{if(v.connection!=='ready'||v.authBusy)expand(undefined);},[v.connection,v.authBusy]);
  const status=(value:unknown)=>{switch(value){case "SENDING":return t("chat.webSending");case "SENT":return t("chat.webSent");case "FAILED":return t("chat.webFailed");default:throw new Error("Invalid message state");}};
  const body=(m:(typeof messages)[number])=>{if(typeof m.content?.text!=="string" || !m.requestId)throw new Error("Invalid message content or identity");return m.content.text;};
  return <div className="messages" aria-live="polite">{!messages.length&&<div className="empty"><span>◌</span><h3>{t("chat.webStart")}</h3><p>{t("web.emptyChat1")}<br/>{t("web.emptyChat2")}</p></div>}{messages.map(m=><article key={m.requestId} className={'message '+(m.senderId===v.user?.userId?'own':'')}><small>{(()=>{const u=v.groups.find(r=>r.conversationId===m.conversationId&&r.member.user.userId===m.senderId)?.member.user;return u?u.displayName+' @'+u.username:m.senderId;})()}</small><p>{body(m)}</p><div className="message-meta"><span>{status(m.state)}</span>{m.state==='FAILED'&&<button onClick={()=>retry(m.conversationId,m.requestId)}>{t("chat.retry")}</button>}{m.seq!==undefined&&<span>#{m.seq.toString()}</span>}{m.state==='SENT'&&m.messageId&&v.connection==='ready'&&!v.authBusy&&
      <button aria-expanded={expanded===m.messageId} onClick={event=>{if(event.isTrusted)expand(expanded===m.messageId?undefined:m.messageId);}}>{t('history.details')}</button>}
    </div>
    {m.state==='SENT'&&m.messageId&&expanded===m.messageId&&v.connection==='ready'&&!v.authBusy&&
      <Details chat={chat} conversation={m.conversationId} messageId={m.messageId} details={details}/>}
    </article>)}</div>;
}
