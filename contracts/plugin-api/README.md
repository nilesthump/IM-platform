# Canonical Sync and Plugin API v1 contracts

`../websocket/sync-v1.schema.json` defines the four Sync v1 wire objects: user request/page and Conversation request/page. `v1.schema.json` defines Plugin API v1 manifests, Event subscriptions, Queries, Actions, UI Host calls, and immutable artifact descriptors. `policy-v1.json` fixes the capability and permission map, Query page limit, renderer preflight and sandbox choices, WASM denials and limit classes, upgrade stages, and purge requirements. These files under `contracts/` are the public machine-verifiable authority. The verifier and golden vectors live beside them; implementations must conform to the contracts.

The user cursor is opaque and advances only with friend, Conversation, membership, or plugin state. Message pages use a per-Conversation sequence. A client materializes data and advances the corresponding cursor or contiguous sequence in one transaction. A failed transaction changes neither. Duplicate and out-of-order Messages upsert by `(conversationId, requestId)`, `messageId`, and `(conversationId, seq)`; a conflicting identity is rejected. `contiguous_seq` advances only across a complete prefix. A locally FAILED item with the same Conversation and request identity becomes SENT, and SENT never regresses to FAILED. Web remains memory-only; Desktop and Mobile render account-scoped local materialized state before background Sync.

Each Plugin API surface requires both its declared capability and current permission. A Query request is limited to 100 items; an allowed Query returns a `query.page` with at most the requested number of host-projected items, a matching request page token, a continuation token when `hasMore` is true, and `sideEffects: 0`. A follow-up request presents the prior continuation token. An unauthorized or invalid Query returns no page. Actions are re-authorized at execution, use `(pluginId, conversationId, requestId)` as the idempotency identity, and leave an audit record for every attempt. The Host bridge is the only route to Core data or actions; no direct Core or database access is granted.

A renderer loads only after package hash, signature, manifest schema, API compatibility, permission, resource size, CSP, and entry-point checks succeed. It executes in a sandbox iframe or isolated WebView and reaches UI Host only through the mediated bridge. The verifier's renderer runtime cases reject direct host-sensitive resource access. A `(pluginId, version)` artifact is immutable: package, backend, and renderer hashes cannot change under that identity. Backend and renderer versions must match. Messages referring to Plugin content must retain the referenced renderer version and fallback TEXT. WSS v1's existing `message.send` remains TEXT-only; this contract does not change it.

WASM denies database, server-file, arbitrary-network, and other-plugin-memory access by default. CPU/time, memory, concurrency, storage, and network limits are enforced; three consecutive timeout, panic, or limit violations trigger AUTO_DISABLED. Plugin artifact lifecycle and Conversation instance lifecycle remain distinct. During upgrade the old version serves until snapshot, migration, backend and renderer health checks, and atomic switch succeed. Any failed stage restores the snapshot and leaves the old version serving. DISABLE preserves data; UNINSTALL defaults to RETAINED; PURGE requires an explicit, elevated, audited, retention-confirmed operation.

Run `python contracts/fixtures/sync-plugin/generate.py` to deliberately regenerate canonical shared vectors, then `python contracts/plugin-api/verify.py` to lint schemas and check outcomes. The verifier is an offline contract oracle, not a Plugin or Sync runtime. Golden fixture expectations are fixed in `contracts/fixtures/sync-plugin/golden.json`; observable Sync checkpoints record rollback, materialized user state, the gap before repair, and retry. The local send trace records FAILED before matching Sync, SENT after Sync with one item, and terminal SENT after a later failure signal. Query fixtures observe linked result pages, item counts, and zero side effects. Action fixtures record every authorization/audit result, and upgrade fixtures record each attempted stage while the old version serves.

`contracts/fixtures/sync-plugin/profile-outcomes/go.json` and `java.json` are separately stored normalized **contract vectors** for the two planned backend profiles. The verifier checks each artifact's complete case set against the canonical expected outcome and rejects a divergent value in either profile. These static vectors were initially populated from the canonical fixture expectations; they are not outputs from Go or Java backend execution, because neither backend exists at this stage. Backend conformance must replace or validate these observations when those implementations arrive. The verifier also runs malformed-wire, wrong-outcome, seven scenario mutation, and profile-divergence controls.

## Registry 2.2 business messages

[Registration](registry-v2.2.schema.json), [policy](registry-policy-v2.2.json) and
[managed grants](instance-grants-v3.schema.json) extend the paired format for polls only.
The signed declaration must contain every required permission. Explicit installation may grant a subset.
Host and Core authorize each operation separately. Format 2.1 retains its original permissions.
The signed [registration vector](../fixtures/registry/poll-v2.2.json) tests byte identity only.
A registration receipt never establishes executable compatibility.

[Poll documents](wasm-guest-v1.1.schema.json) reuse the physical ABI, encoding, failure,
identity, quota, timing, audit and replay rules in [ABI v1](WASM-GUEST-V1.md). Select these
documents only by a verified 2.2 artifact and format 3 managed grants, never by guest input.
Keep the v1 imports and exports. The new action envelope is 1.1. No other Query, Action or
event is available in this format. Require current membership, instance, subscription boundary,
purpose, signer and every named permission at dispatch and again on each call, including retry.
Each call must exactly match the bound plugin, version and group. For both Actions requestId is
the bound eventId. A request with different arguments, operation or originating identity conflicts.
A denied attempt cannot reveal an old receipt. A failed audit aborts the effect. Never report an
unknown commit as a rejection. Reconcile it using the original identity before any redelivery.

| Source and permission | Action and permission | Commit |
| --- | --- | --- |
| Attributed TEXT message.created, event.message.created | send_plugin_message, action.send_plugin_message | MessageCommitted for a new PLUGIN poll with two distinct options |
| Private poll.vote, event.poll.vote | record_vote, action.record_vote | ActionCommitted for the identical bound Ballot only |

For creation the immutable receipt stores the question, ordered options and fallbackText.
Reject unrepresentable strings under the ABI storage rules. The new message uses the bound sender
and paired plugin/version. Core allocates a separate unique message requestId and preserves it
on replay via the receipt's messageId. Two plugins can process the same eventId without
colliding in the conversation. The Action result echoes the original Action requestId.
A pre-existing message is never adopted by comparing its text. A later client send
cannot replay a PLUGIN as TEXT. In one transaction allocate seq, write the message, one
message.created Outbox, receipt and attempt. Do not create another Wasm event source for PLUGIN.
There is no client send or ACK for this Action. Deliver to eligible sessions including the
initiator. WSS message.created and Sync v1 preserve conversationId, messageId, senderId,
requestId, seq and createdAt, with content.kind TEXT and content.text the exact fallbackText.
Use the existing [history](../http/plugin-history.openapi.json) for the original reference.
Only the separate [poll operation](../http/poll.openapi.json) grants the limited projection.
Web never backfills chat history. The public and persisted v1 message schemas do not change.

The poll.vote source is private. Core resolves its actor, group, message, choice and exact
plugin version from the accepted vote, never NATS data or guest claims. Dispatch only to that
instance under its original live subscription. Ignore no errors during authorization or
reconciliation. Count only once after a matching record_vote commits. The key in plugin_kv
is the ASCII string poll/ followed by messageId, / and actorId in lowercase UUID form.
The schema 1 JSON value is the choice integer. Reject an existing key without a matching receipt
as conflict, never replace it. Apply the existing per-instance storage accounting. Commit the
insert, receipt and audit together. The authoritative tally uses successful receipts, never
unverified KV contents or accepted-but-uncommitted votes. A timeout or revoked grant cannot
invent a successful tally. Do not redispatch an old ballot under a new version or later subscription.
