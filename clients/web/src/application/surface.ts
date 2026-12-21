import {Polls,type PollFailure,type PollTarget,pollPath} from '../../../shared/plugin-sdk/src/poll.js';
import {SurfaceHost, type CustomBinding, type SurfaceView} from '../../../shared/plugin-sdk/src/host.js';
import {ConversationSurface, type Get} from '../../../shared/plugin-sdk/src/surface.js';
import {readHistory, type VisibleMessage} from '../../../shared/plugin-sdk/src/history.js';
import {check, SurfaceFailure, utf8} from '../../../shared/plugin-sdk/src/preflight.js';
import {object, parse, WireFailure} from '../../../shared/protocol-sdk/src/send/wire.js';
import {mountFrame} from '../plugin/frame.js';
import type {Http} from './http.js';

// Exactly one session. React attaches a region only while its group is open.
export class ChatSurface {
  private readonly surface:ConversationSurface;
  private readonly ballots:Polls;
  private readonly host:SurfaceHost;
  private readonly get:Get;
  private region?:{group:string; element:HTMLElement; update:(state:SurfaceView)=>void};
  private lifetime = new AbortController();

  constructor(private readonly actor:string, private readonly http:Http,
              private readonly token:()=>string, private readonly expired:()=>void,
              private readonly releaseFailed:()=>void) {
    this.get = (account,path,limit,signal) => {
      check(account === actor, 'account');
      return http.resource(path,token(),limit,signal);
    };
    this.ballots = new Polls('WEB',actor,this.get,
      (path,body,signal)=>http.resource(path,token(),16384,signal,'POST',body));
    this.surface = new ConversationSurface('WEB',actor,this.get);
    this.host = new SurfaceHost(this.surface, state => {
      if (this.region?.group === state.group) this.region.update(state);
      if (state.reason === 'http-401') this.expired();
    }, (binding,signal,loaded,failed) => {
      mountFrame(this.region!.element,binding,signal,
        id => this.bind(binding,id,signal), id => this.release(binding.group,id), loaded, failed);
    },this.ballots);
  }

  attach(group:string, element:HTMLElement, update:(state:SurfaceView)=>void) {
    const region = this.region = {group,element,update};
    const show = () => {
      if (this.region === region) void this.host.open(group);
    };
    const hide = () => {
      if (this.region !== region) return;
      this.host.close();
      update({group, reason:'offline', explicitDefault:this.surface.isDefault(group)});
    };
    window.addEventListener('pagehide',hide);
    window.addEventListener('pageshow',show);
    show();
    return () => {
      window.removeEventListener('pagehide',hide);
      window.removeEventListener('pageshow',show);
      if (this.region === region) this.close();
    };
  }

  close() {
    this.region = undefined;
    this.host.close();
    this.lifetime.abort();
    this.lifetime = new AbortController();
  }
  retire() { this.close(); this.host.retire(); this.ballots.pending.clear(); }
  preferDefault(enabled:boolean) {
    if (this.region) return this.host.preferDefault(this.region.group,enabled);
  }
  poll() { if (this.region) return this.host.refresh(); }
  notify(group:string) { if (group === this.region?.group) return this.host.notify(group); }

  inspect(target:PollTarget, signal:AbortSignal, failed:(failure:PollFailure)=>void) {
    if (target.group===this.region?.group) return this.host.inspect(target,signal,failed);
  }
  get controls():Pick<SurfaceHost,'choose'|'confirm'|'dismissPoll'> { return this.host; }

  async history(row:VisibleMessage, signal:AbortSignal) {
    const timeout = AbortSignal.timeout(10000);
    const current = AbortSignal.any([signal,this.lifetime.signal,timeout]);
    try {
      return await readHistory(this.get,this.actor,row,current);
    } catch (error) {
      if (current.aborted && (error instanceof SurfaceFailure && error.reason === 'cancelled' ||
          error instanceof DOMException && error === current.reason)) {
        throw new SurfaceFailure(timeout.aborted?'timeout':'cancelled',{cause:error});
      }
      if (error instanceof SurfaceFailure && error.reason === 'http-401') this.expired();
      if (error instanceof WireFailure) throw new SurfaceFailure('wire',{cause:error});
      throw error;
    }
  }

  private async bind({group,messageId,revision,selection,bundle}:CustomBinding, loadId:string, signal:AbortSignal) {
    const requestId = crypto.randomUUID();
    const base = {requestId, loadId, revision:Number(revision), rendererHash:bundle.entry};
    const body = JSON.stringify(messageId ? {...base,...selection} :
      {...base,presentation:{...selection,permissions:['ui.conversation_surface']}});
    const path = messageId ? pollPath(group,messageId)+'/loads' : '/v1/groups/'+group+'/presentation/loads';
    const bytes = await this.http.resource(path,
      this.token(),16384,signal,'POST',body);
    signal.throwIfAborted();
    const result = object(parse(utf8(bytes),16384,{numbers:'none',maxValues:8}),['requestId','loadId']);
    check(result.requestId === requestId && result.loadId === loadId,'binding');
    check(await this.host.authorize(signal),'authorization-changed');
  }

  private async release(group:string, id:string) {
    const path = '/v1/groups/'+group+'/presentation/loads/'+id+'?requestId='+crypto.randomUUID();
    // A retired view never regains access. Unconfirmed deletion is reported
    // separately, and the remaining unconsumed rights expire at the server.
    try { await this.http.resource(path,this.token(),0,AbortSignal.timeout(10000),'DELETE'); }
    catch (error) {
      if (!(error instanceof SurfaceFailure)) throw error;
      this.releaseFailed();
    }
  }
}
