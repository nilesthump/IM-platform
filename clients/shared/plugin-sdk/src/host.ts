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
}
export interface CustomBinding {
  group: string;
  revision: bigint;
  selection: Selection;
  bundle: Bundle;
}
type Mount = (binding:CustomBinding, signal:AbortSignal, loaded:()=>void, failed:(reason:string)=>void)=>void;

// Platform adapters own navigation, connectivity and the actual restricted view.
// The bound signal revokes their view even after a successful load notification.
export class SurfaceHost {
  private active?: AbortController;
  private group?: string;
  private deadline?: ReturnType<typeof setTimeout>;
  private verifying = false;

  constructor(private readonly surface:ConversationSurface,
              private readonly publish:(value:SurfaceView)=>void,
              private readonly mount:Mount) {}

  private stop() {
    const active = this.active;
    this.active = undefined;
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
    const group = this.group!, {revision, selection} = this.surface.current ?? {};
    this.stop();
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

  // Recheck live projections without restarting guest code on each poll.
  // Explicit opens and Sync notifications supersede any in-flight verification.
  async refresh() {
    const group = this.group, binding = this.active;
    if (!group || this.verifying) return;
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
