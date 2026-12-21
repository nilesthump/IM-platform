// One host instance per authenticated session and conversation content region.
// Only the trusted group entry point supplies the conversation ID. The transport
// must bind the account, issue no-store authenticated HTTPS GETs without redirects,
// enforce the byte cap while reading and reject every non-200 response.
import { object, parse, WireFailure } from '../../protocol-sdk/src/send/wire.js';
import { id } from '../../protocol-sdk/src/group/wire.js';
import { check, preflight, SurfaceFailure, utf8, type Bundle, type Checked, type Selection } from './preflight.js';

export type Get = (actor: string, path: string, limit: number, signal: AbortSignal) => Promise<Uint8Array>;
interface Status {
  group: string;
  revision?: bigint;
  selection?: Selection;
  reason: string;
  checked?: Checked;
  bundle?: Bundle;
}

function snapshot(bytes: Uint8Array, request: string, group: string) {
  check(bytes.length <= 16384, 'size');
  const data = parse(utf8(bytes), 16384, {allowNull: true, numbers: 'unsigned', maxValues: 512});
  const s = object(data, ['requestId', 'conversationId', 'revision', 'presentation']);
  check(s.requestId === request && s.conversationId === group, 'binding');
  const revision = s.revision;
  check(typeof revision === 'bigint' && revision >= 0n && revision <= 9007199254740991n, 'revision');
  if (s.presentation === null) return {revision, selection: undefined};
  const {pluginId, version, purpose, packageHash, permissions} =
    object(s.presentation, ['pluginId', 'version', 'purpose', 'packageHash', 'permissions']);
  check(Array.isArray(permissions) && permissions.length === 1 && permissions[0] === 'ui.conversation_surface', 'grant');
  check(revision > 0n, 'revision');
  return {revision, selection: selectionFor(pluginId, version, purpose, packageHash)};
}

export function selectionFor(pluginId: unknown, version: unknown, purpose: unknown, packageHash: unknown): Selection {
  check(typeof version === 'string' && version.length <= 64 &&
    /^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9-]+)?$/.test(version) &&
    (purpose === 'PREVIEW' || purpose === 'TEST' || purpose === 'PUBLIC') &&
    typeof packageHash === 'string' && /^[0-9a-f]{64}$/.test(packageHash), 'selection');
  return {pluginId:id(pluginId), version, purpose, packageHash};
}

export async function loadPackage(get:Get, actor:string, client:'WEB'|'DESKTOP', group:string,
                                  selection:Selection, signal:AbortSignal, slot:'conversation_surface'|'message_renderer') {
  const rid = crypto.randomUUID();
  const {pluginId, version, purpose, packageHash} = selection;
  const query = new URLSearchParams({requestId: rid, purpose, expectedHash: packageHash});
  const path = '/v1/conversations/' + group + '/registry/' + pluginId + '/' + version + '?' + query;
  const bytes = await get(actor, path, 8388608, signal);
  signal.throwIfAborted();
  return preflight(bytes, rid, selection, client, slot);
}

export class ConversationSurface {
  private readonly revisions = new Map<string, bigint>();
  private readonly defaults = new Set<string>();
  private pending?: AbortController;
  private status?: Status;
  private retired = false;
  private closing = false;

  constructor(private readonly client: 'WEB' | 'DESKTOP', private readonly actor: string, private readonly get: Get) {
    id(actor);
  }

  get current(): Readonly<Status> | undefined { return this.status; }
  isDefault(group: string) { return this.defaults.has(group); }
  get defaultGroups(): readonly string[] { return [...this.defaults]; }

  private async read(group: string, signal: AbortSignal) {
    const rid = crypto.randomUUID();
    const raw = await this.get(this.actor, '/v1/groups/' + group + '/presentation?requestId=' + rid, 16384, signal);
    return snapshot(raw, rid, group);
  }

  // Never infer authorization from a revision alone. The host may keep a live
  // view only if the entire projection is still current for the same binding.
  async revalidate() {
    const active = this.status, request = this.pending;
    if (!request || !active?.checked || !active.selection) return false;
    const {group, revision, selection} = active;
    const latest = await this.read(group, request.signal);
    if (request !== this.pending || active !== this.status) return false;
    check(latest.revision >= (this.revisions.get(group) ?? 0n), 'stale');
    this.revisions.set(group, latest.revision);
    return latest.revision === revision && latest.selection?.pluginId === selection.pluginId &&
      latest.selection.version === selection.version && latest.selection.packageHash === selection.packageHash &&
      latest.selection.purpose === selection.purpose;
  }

  close() {
    const pending = this.pending;
    this.status = this.pending = undefined;
    if (!pending) return;
    // A transport's synchronous abort listener must not reopen a closed region.
    this.closing = true;
    try { pending.abort(); }
    finally { this.closing = false; }
  }

  retire() {
    this.retired = true;
    this.close();
    this.defaults.clear();
    this.revisions.clear();
  }

  preferDefault(group: string, enabled: boolean) {
    check(!this.retired, 'retired');
    id(group);
    if (enabled) this.defaults.add(group);
    else this.defaults.delete(group);
    if (this.status?.group === group) this.close();
  }

  // Call for each open, notification and reconnect, including unchanged revisions.
  // Supersede the old binding before I/O. Never carry a prior view through a failure.
  async open(group: string): Promise<void> {
    check(!this.retired, 'retired');
    if (this.closing) return;
    // Abort dispatch is synchronous. Install this request first so a reentrant
    // open supersedes it and a reentrant close can invalidate it before I/O.
    const previous = this.pending;
    const request = new AbortController();
    this.pending = request;
    this.status = {group, reason: 'checking'};
    previous?.abort();
    if (this.pending !== request) return;
    const {signal} = request;
    let revision: bigint | undefined, selection: Selection | undefined;
    try {
      id(group);
      ({revision, selection} = await this.read(group, signal));
      if (this.pending !== request) return;
      check(revision >= (this.revisions.get(group) ?? 0n), 'stale');
      this.revisions.set(group, revision);
      if (!selection || this.defaults.has(group)) {
        this.status = {group, revision, reason: this.defaults.has(group) ? 'explicit-default' : 'no-selection'};
        return;
      }

      const {pluginId, version, purpose, packageHash} = selection;
      const {checked, bundle} = await loadPackage(this.get,this.actor,this.client,group,selection,signal,'conversation_surface');
      if (this.pending !== request) return;

      // Registry retrieval remains possible after revocation of the instance
      // permission. Recheck that independent authorization immediately before use.
      const latest = await this.read(group, signal);
      if (this.pending !== request) return;
      check(latest.revision >= revision, 'stale');
      this.revisions.set(group, latest.revision);
      if (latest.revision !== revision || latest.selection?.pluginId !== pluginId ||
          latest.selection.version !== version || latest.selection.purpose !== purpose ||
          latest.selection.packageHash !== packageHash) {
        this.status = {group, revision: latest.revision, reason: 'authorization-changed'};
        return;
      }
      this.status = {group, revision, selection, reason: 'checked', checked, bundle};
    } catch (error) {
      // Cancellation invalidates only this load. Unknown failures, including
      // failures from a superseded transport, must still reach the caller.
      if (signal.aborted && error instanceof DOMException && error.name === 'AbortError') return;
      if (this.pending === request) {
        const reason = error instanceof SurfaceFailure ? error.reason : error instanceof WireFailure ? 'wire' : 'failed';
        this.status = {group, revision, selection, reason};
      }
      throw error;
    }
  }
}
