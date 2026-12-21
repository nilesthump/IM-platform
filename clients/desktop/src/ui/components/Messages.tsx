import type {DesktopSurface} from '../../application/ui/surface.js';
import {LanguageContext,useText} from "../i18n/context.js";
import React from "react";
import type {Workspace,WorkspaceState} from "../../application/ui/workspace.js";
import type {PluginReference} from "../../../../shared/plugin-sdk/src/history.js";
import {SurfaceFailure} from "../../../../shared/plugin-sdk/src/preflight.js";
import type {Appearance} from "../../application/ui/native.js";
import type {Friend} from "../../application/ui/auth.js";
function stateKey(state:string|null):string {switch(state){case "SENT":return "chat.sent";case "SENDING":return "chat.sending";case "FAILED":return "chat.failed";default:throw new Error("Unknown message state");}}

function Details({chat,read,conversation,id}:{chat?:DesktopSurface;read:Workspace['details'];conversation:string;id:string}) {
  const t=useText();
  const [ref,setRef]=React.useState<PluginReference|null|'loading'|'failed'>('loading');
  const [failure,setFailure]=React.useState<string>();
  React.useLayoutEffect(()=>{
    setFailure(undefined);
    const request=new AbortController();
    async function load(){
      try{
        const result=await read(conversation,id,request.signal);
        if(request.signal.aborted)return;
        setRef(result);
        if(result && chat) await chat.inspect({group:conversation,messageId:id,reference:result},request.signal,setFailure);
      }catch(error){
        if(!(error instanceof SurfaceFailure))throw error;
        if(!request.signal.aborted)setRef('failed');
      }
    }
    void load();
    return ()=>request.abort();
  },[chat,read,conversation,id]);
  if(ref===null)return <small>{t('history.text')}</small>;
  if(typeof ref==='string')return <small role="status">{t(ref==='loading'?'group.loading':'history.failed')}</small>;
  return <>
    {failure&&<div role="status" className="poll-fallback" data-reason={failure}>
      {t(failure==='vote-unconfirmed'?'poll.unconfirmed':failure==='http-403'?'poll.unavailable':'poll.loadFailed')}
    </div>}
    <dl className="history-reference">
    <dt>{t('history.plugin')}</dt><dd><bdi>{ref.pluginId}</bdi></dd>
    <dt>{t('history.version')}</dt><dd><bdi>{ref.pluginVersion}</bdi></dd>
    <dt>{t('history.renderer')}</dt><dd><bdi>{ref.rendererRef}</bdi></dd>
  </dl></>;
}
export function Messages({chat,s,retry,run,details}:{chat?:DesktopSurface;details:Workspace['details'];s:Pick<WorkspaceState,"connection"|"groups"|"messages"|"offlineAccount"|"selected"|"session">;retry:(id:string)=>Promise<void>;run:(promise:Promise<unknown>)=>void}){
  const t=useText();const locale=React.useContext(LanguageContext);
  const [expanded,expand]=React.useState<string>();
  const online=s.session&&s.connection==='ready';
  React.useEffect(()=>{if(!online)expand(undefined);},[online]);
  return <div className="messages" role="log" aria-live="polite">{!s.selected?<div className="empty"><span>✧</span><h3>{t("chat.place")}</h3><p>{t("chat.choose")}</p></div>:s.messages.length===0?<div className="empty"><h3>{t("chat.fresh")}</h3><p>{t("chat.hello")}</p></div>:s.messages.map(m=>{const identity=m[0]??m[4];if(identity==null)throw new Error("Message identity missing");if(m[2]==null)throw new Error("Message content missing");const key=stateKey(m[3]);return <div key={identity} className={m[1]===(s.session?.userId??s.offlineAccount)?"message own":"message"}><small>{(()=>{const u=s.groups.find(r=>r.conversationId===s.selected&&r.member.user.userId===m[1])?.member.user;return u?u.displayName+' @'+u.username:m[1];})()}</small><div className="bubble">{m[2]}</div><small>{m[6]?new Date(m[6]).toLocaleTimeString(locale,{hour:"2-digit",minute:"2-digit"}):t("chat.now")} · {t(key)}{m[3]==="FAILED"&&m[1]===(s.session?.userId??s.offlineAccount)&&m[0]&&<button disabled={!s.session} onClick={()=>run(retry(m[0]!))}>{t("chat.retry")}</button>}
      {online&&m[3]==='SENT'&&m[4]&&m[5]&&<button aria-expanded={expanded===m[4]} onClick={event=>{if(event.isTrusted)expand(expanded===m[4]?undefined:m[4]!);}}>{t('history.details')}</button>}
    </small>
    {online&&m[3]==='SENT'&&m[4]&&m[5]&&expanded===m[4]&&<Details chat={chat} read={details} conversation={s.selected} id={m[4]}/>}
  </div>;})}</div>;
}
