import {pollFailure, type PollFailure, type Choice, type PollTarget, type PollView, type Polls} from './poll.js';
import {WireFailure} from '../../protocol-sdk/src/send/wire.js';
import {SurfaceFailure, type Checked, type Bundle, type Selection} from './preflight.js';
import type {ConversationSurface} from './surface.js';

export interface SurfaceView {
  group: string;
  revision?: bigint;
  selection?: Selection;
  checked?: Checked;
  explicitDefault: boolean;
  reason: string;
  messageId?: string;
  poll?: PollView;
}
export interface CustomBinding {
  group: string;
  revision: bigint;
  selection: Selection;
  bundle: Bundle;
  messageId?: string;
}
type Mount = (binding:CustomBinding, signal:AbortSignal, loaded:()=>void, failed:(reason:string)=>void)=>void;

// Platform adapters own navigation, connectivity and the actual restricted view.
// The bound signal revokes their view even after a successful load notification.
export class SurfaceHost {
  private active?: AbortController;
  private group?: string;
  private deadline?: ReturnType<typeof setTimeout>;
  private verifying = false;
  private message?: {target:PollTarget; failed:(failure:PollFailure)=>void; view?:PollView; loaded:boolean; awaitingVote:boolean};

  constructor(private readonly surface:ConversationSurface,
              private readonly publish:(value:SurfaceView)=>void,
              private readonly mount:Mount, private readonly polls?:Polls) {}

  private stop() {
    const active = this.active;
    this.active = undefined;
    this.message = undefined;
    this.verifying = false;
    clearTimeout(this.deadline);
    this.surface.close();
    active?.abort();
  }
  close() { this.group = undefined; this.stop(); }
  retire() { this.close(); this.surface.retire(); }
  preferDefault(group:string, enabled:boolean) {
    this.surface.preferDefault(group, enabled);
    return this.open(group);
  }

  private fail(binding:AbortController, reason:string) {
    if (this.active !== binding) return;
    const group = this.group!, message = this.message, {revision, selection} = this.surface.current ?? {};
    this.stop();
    if (message) {
      message.failed(pollFailure(reason,message.awaitingVote));
      if (reason !== 'http-401') {
        void this.open(group);
        return;
      }
    }
    this.publish({group, revision, selection, reason, explicitDefault:this.surface.isDefault(group)});
  }

  private rejected(binding:AbortController, error:unknown) {
    if (binding.signal.aborted && error instanceof DOMException && error.name === 'AbortError') return;
    // Only an explicit protocol/adapter rejection is a recoverable local failure.
    const reason = error instanceof SurfaceFailure ? error.reason : error instanceof WireFailure ? 'wire' : undefined;
    this.fail(binding, reason ?? 'failed');
    if (!reason) throw error;
  }

  async open(group:string) {
    this.stop();
    this.group = group;
    const binding = this.active = new AbortController();
    const explicitDefault = this.surface.isDefault(group);
    const failed = (reason:string) => this.fail(binding, reason);
    this.deadline = setTimeout(() => failed('timeout'), 15000);
    this.publish({group, explicitDefault, reason:'checking'});
    if (binding.signal.aborted) return;
    try { await this.surface.open(group); }
    catch (error) { return this.rejected(binding, error); }
    if (binding.signal.aborted) return;

    const {revision, selection, checked, bundle, reason} = this.surface.current!;
    const view = {group, revision, selection, checked, explicitDefault};
    if (checked?.kind !== 'custom') {
      clearTimeout(this.deadline);
      this.publish({...view, reason:checked?.kind ?? reason});
      return;
    }
    if (!bundle || !selection || revision === undefined) throw new Error('Incomplete custom binding');
    this.publish({...view, reason:'loading'});
    if (binding.signal.aborted) return;
    const loaded = () => {
      if (binding.signal.aborted) return;
      clearTimeout(this.deadline);
      this.publish({...view, reason:'custom'});
    };
    try { this.mount({group, revision, selection, bundle}, binding.signal, loaded, failed); }
    catch (error) { this.stop(); throw error; }
  }

  // The fixed region alternates between the group and one explicitly expanded
  // message. Stop the old view before any new I/O. Never change user preferences.
  async inspect(target:PollTarget, signal:AbortSignal, failed:(failure:PollFailure)=>void) {
    if (!this.polls || signal.aborted || this.group!==target.group) return;
    this.stop();
    const binding=this.active=new AbortController();
    const message:NonNullable<SurfaceHost['message']>={target,failed,loaded:false,awaitingVote:false};
    this.message=message;
    const {group,messageId}=target;
    signal.addEventListener('abort',()=>{ if (this.active===binding) void this.open(group); },
      {once:true,signal:binding.signal});
    this.deadline=setTimeout(()=>this.fail(binding,'timeout'),15000);
    this.publish({group,messageId,explicitDefault:this.surface.isDefault(group),reason:'checking'});
    let result;
    try { result=await this.polls.load(target,binding.signal); }
    catch (error) { return this.rejected(binding,error); }
    if (binding.signal.aborted) return;
    const {data,bundle}=result;
    message.view=this.polls.view(data);
    this.publishPoll();
    if (binding.signal.aborted) return;
    const loaded=()=>{
      if (binding.signal.aborted) return;
      clearTimeout(this.deadline);
      message.loaded=true;
      this.publishPoll();
    };
    try {
      this.mount({group,messageId,bundle,revision:data.revision,selection:data.selection},
        binding.signal,loaded,reason=>this.fail(binding,reason));
    } catch (error) { this.stop(); throw error; }
  }

  private publishPoll() {
    const {view,loaded}=this.message!;
    const {group,messageId,revision,selection}=view!.data;
    this.publish({group,messageId,revision,selection,explicitDefault:this.surface.isDefault(group),
      reason:loaded?'custom':'loading',poll:loaded?view:undefined});
  }

  // Both adapters call this immediately before delivering the verified UI.
  async authorize(signal:AbortSignal) {
    if (signal.aborted || this.active?.signal!==signal) return false;
    const message=this.message;
    if (!message) return this.surface.revalidate();
    const data=await this.polls!.revalidate(message.view!.data,signal);
    if (this.message!==message) return false;
    message.view=this.polls!.view(data);
    return true;
  }

  dismissPoll() {
    if (this.message) return this.open(this.message.target.group);
  }

  choose(poll:PollView, choice:Choice) {
    const message=this.message;
    if (!message?.loaded || message.view!==poll || poll.state!=='ready' || !poll.data.canVote) return;
    message.view={...poll,choice};
    this.publishPoll();
  }

  async confirm(poll:PollView) {
    const message=this.message, binding=this.active;
    if (!binding || !message?.loaded || message.view!==poll || !poll.data.canVote ||
        poll.choice===undefined || (poll.state!=='ready' && poll.state!=='unconfirmed')) return;
    message.view={...poll,state:'sending'};
    this.publishPoll();
    const timer=setTimeout(()=>this.fail(binding,'timeout'),20000);
    try {
      const next=await this.polls!.vote(poll.data,poll.choice,binding.signal,message);
      message.awaitingVote=false;
      if (binding.signal.aborted) return;
      message.view=next;
    } catch (error) { return this.rejected(binding,error); }
    finally { clearTimeout(timer); }
    this.publishPoll();
  }

  notify(group:string) {
    if (this.message && this.active) {
      // A change discovered during an earlier check cannot be covered by it.
      if (this.verifying || !this.message.loaded || this.message.view?.state==='sending')
        return this.fail(this.active,'authorization-changed');
      return this.refresh();
    }
    return this.open(group);
  }

  // Recheck live projections without restarting guest code on each poll.
  // Explicit opens and Sync notifications supersede any in-flight verification.
  async refresh() {
    const group = this.group, binding = this.active;
    if (!group || this.verifying) return;
    const message=this.message;
    if (message && binding) {
      const previous=message.view;
      if (!message.loaded || !previous || previous.state==='sending') return;
      this.verifying=true;
      const timer=setTimeout(()=>this.fail(binding,'timeout'),10000);
      let next;
      try { next=await this.polls!.revalidate(previous.data,binding.signal); }
      catch (error) { return this.rejected(binding,error); }
      finally {
        clearTimeout(timer);
        if (!binding.signal.aborted) this.verifying=false;
      }
      if (binding.signal.aborted || message.view?.state==='sending' || previous.data!==message.view?.data) return;
      const updated=this.polls!.view(next);
      if (next.canVote && message.view.state==='ready') updated.choice=message.view.choice;
      message.view=updated;
      this.publishPoll();
      return;
    }
    if (!binding || !this.surface.current?.checked) {
      if (this.surface.current?.reason !== 'checking') await this.open(group);
      return;
    }
    this.verifying = true;
    const timer = setTimeout(() => this.fail(binding, 'timeout'), 10000);
    let current;
    try { current = await this.surface.revalidate(); }
    catch (error) { return this.rejected(binding, error); }
    finally {
      clearTimeout(timer);
      if (!binding.signal.aborted) this.verifying = false;
    }
    if (!binding.signal.aborted && !current) await this.open(group);
  }
}
