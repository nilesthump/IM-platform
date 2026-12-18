// One host instance per authenticated session and conversation content region.
// Only the trusted group entry point supplies the conversation ID. The transport
// must bind the account, issue no-store authenticated HTTPS GETs without redirects,
// enforce the byte cap while reading and reject every non-200 response.
import { object, parse, WireFailure } from '../../protocol-sdk/src/send/wire.js';
import { id } from '../../protocol-sdk/src/group/wire.js';
import { check, preflight, SurfaceFailure, utf8, type Checked, type Selection } from './preflight.js';

type Get = (actor: string, path: string, limit: number, signal: AbortSignal) => Promise<Uint8Array>;
interface Status {
  group: string;
  revision?: bigint;
  selection?: Selection;
  reason: string;
  checked?: Checked;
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
  check(revision > 0n && typeof version === 'string' && version.length <= 64 &&
    /^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z0-9-]+)?$/.test(version) &&
    (purpose === 'PREVIEW' || purpose === 'TEST' || purpose === 'PUBLIC') &&
    typeof packageHash === 'string' && /^[0-9a-f]{64}$/.test(packageHash), 'selection');
  check(Array.isArray(permissions) && permissions.length === 1 && permissions[0] === 'ui.conversation_surface', 'grant');
  return {revision, selection: {pluginId: id(pluginId), version, purpose, packageHash}};
}

export class ConversationSurface {
  private readonly revisions = new Map<string, bigint>();
  private readonly defaults = new Set<string>();
  private pending?: AbortController;
  private status?: Status;
  private retired = false;

  constructor(private readonly client: 'WEB' | 'DESKTOP', private readonly actor: string, private readonly get: Get) {
    id(actor);
  }

  get current(): Readonly<Status> | undefined { return this.status; }

  close() {
    const pending = this.pending;
    this.status = this.pending = undefined;
    pending?.abort();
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
    if (this.status?.group === group) this.close();
    if (enabled) this.defaults.add(group);
    else this.defaults.delete(group);
  }

  // Call for each open, notification and reconnect, including unchanged revisions.
  // Supersede the old binding before I/O. Never carry a prior view through a failure.
  async open(group: string): Promise<void> {
    this.close();
    check(!this.retired, 'retired');
    id(group);
    const request = new AbortController();
    this.pending = request;
    const {signal} = request;
    const read = async () => {
      const rid = crypto.randomUUID();
      const raw = await this.get(this.actor, '/v1/groups/' + group + '/presentation?requestId=' + rid, 16384, signal);
      return snapshot(raw, rid, group);
    };
    let revision: bigint | undefined, selection: Selection | undefined;
    this.status = {group, reason: 'checking'};
    try {
      ({revision, selection} = await read());
      if (signal.aborted) return;
      check(revision >= (this.revisions.get(group) ?? 0n), 'stale');
      this.revisions.set(group, revision);
      if (!selection || this.defaults.has(group)) {
        this.status = {group, revision, reason: this.defaults.has(group) ? 'explicit-default' : 'no-selection'};
        return;
      }

      const rid = crypto.randomUUID();
      const {pluginId, version, purpose, packageHash} = selection;
      const query = new URLSearchParams({requestId: rid, purpose, expectedHash: packageHash});
      const path = '/v1/conversations/' + group + '/registry/' + pluginId + '/' + version + '?' + query;
      const bytes = await this.get(this.actor, path, 8388608, signal);
      if (signal.aborted) return;
      const checked = await preflight(bytes, rid, selection, this.client);
      if (signal.aborted) return;

      // Registry retrieval remains possible after revocation of the instance
      // permission. Recheck that independent authorization immediately before use.
      const latest = await read();
      if (signal.aborted) return;
      check(latest.revision >= revision, 'stale');
      this.revisions.set(group, latest.revision);
      if (latest.revision !== revision || latest.selection?.pluginId !== pluginId ||
          latest.selection.version !== version || latest.selection.purpose !== purpose ||
          latest.selection.packageHash !== packageHash) {
        this.status = {group, revision: latest.revision, reason: 'authorization-changed'};
        return;
      }
      this.status = {group, revision, selection, reason: 'checked', checked};
    } catch (error) {
      // Cancellation invalidates only this load. Unknown failures, including
      // failures from a superseded transport, must still reach the caller.
      if (signal.aborted && error instanceof DOMException && error.name === 'AbortError') return;
      if (!signal.aborted) {
        const reason = error instanceof SurfaceFailure ? error.reason : error instanceof WireFailure ? 'wire' : 'failed';
        this.status = {group, revision, selection, reason};
      }
      throw error;
    }
  }
}
