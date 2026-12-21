import {Polls,type PollFailure,type PollTarget,type Votes} from '../../../../shared/plugin-sdk/src/poll.js';
import {SurfaceHost,type SurfaceView} from "../../../../shared/plugin-sdk/src/host.js";
import {ConversationSurface,type Get} from "../../../../shared/plugin-sdk/src/surface.js";
import {readHistory,type VisibleMessage} from "../../../../shared/plugin-sdk/src/history.js";
import {SurfaceFailure} from "../../../../shared/plugin-sdk/src/preflight.js";
import {WireFailure} from "../../../../shared/protocol-sdk/src/send/wire.js";
import {mountGuest,presentationReader} from "./native.js";
import type {Session} from "../send.js";

// One instance per bound Desktop session. Only a mounted Chat region may
// receive content. Local default choices survive navigation within the session.
export class DesktopSurface {
  private readonly surface:ConversationSurface;
  private readonly ballots:Polls;
  private readonly host:SurfaceHost;
  private readonly get:Get;
  private region?:{group:string;slot:HTMLElement;update:(view:SurfaceView)=>void};
  private lifetime=new AbortController();

  constructor(private readonly endpoint:string,private readonly session:Session,
              private readonly expired:()=>void,defaults:readonly string[]=[],pending?:Votes) {
    const request=presentationReader(endpoint,session);
    this.get=request;
    this.ballots=new Polls('DESKTOP',session.userId,this.get,
      (path,body,signal)=>request(session.userId,path,16384,signal,body),pending);
    this.surface=new ConversationSurface('DESKTOP',session.userId,this.get);
    for(const group of defaults)this.surface.preferDefault(group,true);
    this.host=new SurfaceHost(this.surface,view=>{
      if(view.group===this.region?.group)this.region.update(view);
      if(view.reason==='http-401')this.expired();
    },({bundle},signal,loaded,failed)=>{
      mountGuest(this.region!.slot,bundle,signal,()=>this.host.authorize(signal),loaded,failed);
    },this.ballots);
  }

  // Never transfer a live binding or an unconfirmed choice to a new account or Session.
  resumeFor(endpoint:string,next:Session) {
    if(this.endpoint===endpoint && this.session.userId===next.userId &&
       this.session.sessionId===next.sessionId && this.session.sessionEpoch===next.sessionEpoch)
      return {defaults:this.surface.defaultGroups,pending:new Map(this.ballots.pending)};
  }

  attach(group:string,slot:HTMLElement,update:(view:SurfaceView)=>void) {
    const region=this.region={group,slot,update};
    const show=()=>{if(this.region===region)void this.host.open(group);};
    const hide=()=>{
      if(this.region!==region)return;
      this.host.close();
      update({group,reason:'offline',explicitDefault:this.surface.isDefault(group)});
    };
    const visibility=()=>document.hidden?hide():show();
    const interval=setInterval(()=>{
      if(this.region===region&&!document.hidden)void this.host.refresh();
    },10000);
    window.addEventListener('pagehide',hide);
    document.addEventListener('visibilitychange',visibility);
    visibility();
    return ()=>{
      clearInterval(interval);
      window.removeEventListener('pagehide',hide);
      document.removeEventListener('visibilitychange',visibility);
      if(this.region===region)this.close();
    };
  }
  notify(group:string){
    if(group===this.region?.group&&!document.hidden)return this.host.notify(group);
  }
  preferDefault(enabled:boolean){
    if(this.region&&!document.hidden)return this.host.preferDefault(this.region.group,enabled);
  }
  close(){
    this.region=undefined;
    this.host.close();
    this.lifetime.abort();
    this.lifetime=new AbortController();
  }
  retire(){this.close();this.host.retire();this.ballots.pending.clear();}

  inspect(target:PollTarget, signal:AbortSignal, failed:(failure:PollFailure)=>void) {
    if (target.group===this.region?.group) return this.host.inspect(target,signal,failed);
  }
  get controls():Pick<SurfaceHost,'choose'|'confirm'|'dismissPoll'> { return this.host; }

  async history(row:VisibleMessage,signal:AbortSignal){
    const current=AbortSignal.any([this.lifetime.signal,signal,AbortSignal.timeout(10000)]);
    try{return await readHistory(this.get,this.session.userId,row,current);}
    catch(error){
      if(current.aborted&&(error===current.reason||error instanceof SurfaceFailure&&error.cause===current.reason))
        throw new SurfaceFailure(current.reason.name==='TimeoutError'?'timeout':'cancelled',{cause:error});
      if(error instanceof WireFailure)throw new SurfaceFailure('wire',{cause:error});
      if(error instanceof SurfaceFailure&&error.reason==='http-401')this.expired();
      throw error;
    }
  }
}
