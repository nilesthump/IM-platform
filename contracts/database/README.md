# Canonical PostgreSQL schema

The shared Go and Java schema comprises ordered migrations 0001 through 0008.
Run the migration before application startup, using a normal PostgreSQL `psql`
client and libpq connection settings (`PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE`,
and secure credential handling outside the command line):

```text
python3 contracts/database/migrate.py status
python3 contracts/database/migrate.py up
python3 contracts/database/migrate.py down --allow-data-loss
```

The runner applies each SQL file and its checksum ledger entry in one transaction
under a PostgreSQL advisory transaction lock. Applied SQL is immutable. Each down
invocation rolls back only the highest applied version and requires explicit data-loss acknowledgement;
release rollback still requires a backup and compatibility assessment.

`sessions` is one row per `(user_id, client_type)` slot. A replacement login must
rotate `session_id`, increment `session_epoch`, and revoke the old session in one
transaction. The server must validate both session ID and epoch against PostgreSQL.
The database constraints reject duplicate normalized friendship and DIRECT pairs,
request IDs and sequence numbers within a Conversation, and duplicate logical
`message.created` outbox events. Message authorization, sequence allocation,
matching Outbox insertion, friend/direct/membership/sync transaction assembly, and
post-commit ACK remain application transaction obligations. A unique constraint
alone cannot prove those multi-row operations occurred atomically.

With a disposable PostgreSQL database configured through libpq variables, run
`python3 -m unittest discover -s tests/database -v`. The integration test uses
an isolated temporary schema and exercises forward, uniqueness, and rollback.

## 0002 group operation receipts

The standalone runner is the only DDL entrypoint. `up` applies the entire pending
ordered prefix (empty→0001→0002 or existing0001→0002) and ledger entries in one
transaction under the original advisory transaction lock481233001. `status`
prints each version and rejects unknown/gapped ledger or checksum mismatch;
`up`/`down` validate the same state before work and recheck the complete observed
prefix/digests under the lock. A stale concurrent invocation fails explicitly
without effects; rerunning inspects current state and is reentrant. PostgreSQL or
internal failures propagate nonzero, never empty state or success.0001 SQL bytes
and its historical SHA256 of UTF8 universal-newline text remain unchanged.

`group_operation_receipts` stores only current group CREATE/ADD original targets
and committed results: actor, type, request, conversation, sorted distinct UUID
target array, sorted distinct actual-added array and original operation record
timestamp. CREATE(actor,request) is unique across conversations; ADD identity is
(actor,conversation,request), separated by operation. Existing conversation
create uniqueness and membership PK remain. Original create targets cannot be
reconstructed after later additions. CREATE result includes creator+targets;
ADD result contains only actual additions, including an empty array for an
already-member operation. Targets exclude actor and contain1..100 raw-normalized
distinct IDs;100 is an individual HTTP operation transport boundary, not total
group capacity. Array checks retain canonical order/uniqueness and result subset.

Core remains responsible for current authoritative Session/active GROUP/member,
each target's actor friendship even on replay, CREATE conversation identity,
original status/body replay and conflict, and atomic business/receipt/all affected
user Sync+Outbox assembly. Database constraints alone do not prove those rules.
No receipt/table authorizes user queries or changes message ACK/Sync semantics.
The HTTP authority and fixtures are `contracts/http/group.openapi.json` and
`contracts/fixtures/group/`; backend/client implementation follows separate
independent contract acceptance. Existing DIRECT/Auth/WSS/ACK/Sync remain valid.

`down --allow-data-loss` at level0002 drops only the receipt table/helper and
its ledger row, retaining0001 business/group/member/message/Outbox data. A second
explicit down at level0001 retains the historical full schema drop. Re-up after
0002 rollback recreates an empty receipt table; it cannot recover old retry
identities. Production rollback therefore requires stopped group writers,
release compatibility assessment and backup/restore of receipts covering all
outstanding original-request retries. Do not serve new group endpoints across
receipt loss or present rollback as safe transparent retry. Old0001 services and
fixtures continue to work with additive0002 or after0002 rollback. Destructive
release decisions are outside an ordinary application startup.

With real disposable PostgreSQL and libpq configuration, set `DB_TEST_ENABLE=1`
and run `python3 -m unittest discover -s tests/database -p test_migrations.py -v`.
The existing compatibility job executes this suite with PostgreSQL16 and psql;
the Go job independently invokes the same runner `up`. Tests cover empty→0002,
real existing0001 data/ledger upgrade, reentry, mismatch/unknown ledger rejection,
two real runners waiting on the original lock, stale-state failure, pending-batch
rollback, original-result receipts and staged down/re-up plus old fixtures.
Absent PostgreSQL/psql or disabled tests are unexecuted, never migration PASS.

Existing0001 GROUP rows may lack original receipts; no earlier public group-create
HTTP route existed. Their read/send and future authorized ADD compatibility stay
intact. If a CREATE identity already exists without a verifiable original result,
the new POST must fail as a server operation and preserve the missing-result
cause. It cannot prove different targets, return a fabricated409 conflict, guess
the old targets/result, or backfill a success. Unexpected missing new receipts
likewise fail; no legacy-marker/backfill mechanism is added.409 is only for
verified receipt identity with different canonical targets. See positive/negative
contract vectors; actual Core behavior remains a later independently reviewed
product slice.

## 0003 Registry

Version 0003 keeps v1 identities, original paired hashes, history and instance FKs as stored. Existing v1 inserts default to 1.0 and still require both hashes. New 2.0 rows bind a platform-issued verdict to verified bytes through immutable digest, execution class, validator version and publisher/key binding. Core commits the version, original publisher metadata and receipt for (actor, request) together after durable volume publication. The receipt references immutable metadata to reproduce the original 201 body including requestId; require the actor and signer to match the publication. Multiple accounts can share a plugin/key binding. For identical bytes at an existing version, only the original publisher can create a fresh success receipt. Another bound actor receives 409 REGISTRY_CONFLICT from the immutable attribution check, with no receipt written. Use the package hash as the immutable blob address. Store and revalidate the full canonical package including inventory and detached signature. Never reconstruct a blob from metadata.

Maintain registry_keys (global revoke), registry_publishers (per-plugin active binding), registry_preview_spaces (actual personal workspace owner), registry_version_access (version publisher and independent approver) and registry_grants (individual space/version/purpose grants and current test invitation/consent) as trusted platform data. A registration alone establishes no grant, review, invitation or consent. For 2.0 compare the trusted version publisher against the immutable publisher. Core checks current Session, effective conversation_members.left_at IS NULL, binding and the applicable eligibility facts at commit/replay/read under consistent authorization including concurrent revocation. Turning off 2.0 writes retains authorized dual reads and committed retries. Back up and verify metadata with the controlled volume. Down at level 0003 refuses any new format row, receipt or trusted operational data that 0002 cannot preserve, even with the acknowledgement flag. With only legacy data it restores the original constraints and preserves rows, FK references and ledger history.

## 0004 WASM execution

Core writes `wasm_event_sources` in the same transaction that creates the source Outbox event. One logical event has one stable event ID for all deliveries. Bind the conversation and actual initiating member at commit. For a message verify the persisted sender and conversation. For an addition use the caller performing the addition. A recipient, payload supplied by a guest, current Owner or historical row missing a source binding cannot supply the actor. Registration and source attribution alone confer no operation permission.

For every Action, Core serializes on the instance row, checks current actor membership, artifact, active version, capability and grants, and compares any existing receipt by instance/request, original actor (through the event source), operation and structural JSON arguments. A later currently authorized version can replay that same identity; retain both the original version on the receipt and the calling version on each audit row. On a first success commit the effect, receipt and committed audit in the same transaction. For send_message the receipt references the actual message, whose persisted sequence completes the receipt. Allocate its internal IM request identity independently of the plugin's request ID so two plugins can use the same guest request ID. On authorized matching replay return the original receipt and append a replay audit. Record each known refusal separately, even when there is no success receipt. The audit identity includes event, initiating member through its source, conversation, plugin, version and request. A failed audit write aborts its transaction. An uncertain commit must be recovered under the original identity before assuming an outcome. Core owns authorization and transaction assembly in both profiles.

For a confirmed invocation outcome, lock the instance, look up the durable result by instance/event, and check its original version and outcome on redelivery. Reuse the existing result without updating the counter, including after automatic disablement. If the submitted result conflicts with history, fail it. For a new result check the enabled version, then insert the result and update the counter in that lock's transaction. Success resets it to zero. Timeout, panic and confirmed limit violation increment it once. At three set AUTO_DISABLED and record the current Owner's plugin.changed Sync event and corresponding Outbox notification in the same transaction; any notification failure rolls everything back. Use the existing user Sync stream's write ordering and payload format. A host or transport failure with unknown outcome grants no authority to record a guest violation. One active invocation per instance remains a scheduling obligation.

Migration 0004 creates empty history and initializes existing instances with counter zero at first adoption. Existing events retain ordinary IM behavior. Sources with no provable actor do not dispatch. Stop new WASM work and reconcile outstanding requests before rollback. Down requires an empty history and zero counters under table locks. Once used, retain the ledger and history when rolling back application code. Re-enabling execution requires recoverable receipts and outcomes. Verify with PostgreSQL 16 and `DB_TEST_ENABLE=1 python3 -m unittest discover -s tests/database -v`.

## Installed BUSINESS instance grants

Core reads `plugin_instances.grants` using the [v1 instance grant schema](../plugin-api/instance-grants-v1.schema.json). The row key scopes the grant to one conversation and plugin. `grantFormat` identifies the stored format. `pluginVersion` names the exact installed artifact. `purpose` records the single Registry purpose selected by the authorizing installation. `permissions` lists the explicitly granted subset of that artifact's declared operation permissions. An empty list grants zero operations. Creation or replacement requires explicit authorization for the row, exact version, purpose and permissions.

Before event dispatch and on every Query or Action, including a replay, Core reads the current enabled instance, immutable BUSINESS manifest and the initiating member's current authority. Match the selected artifact version to the grant and active version. Check the Registry rules for this member, conversation, plugin and version **under the recorded purpose**. Holding TEST eligibility while PUBLIC has been revoked cannot authorize an instance installed for PUBLIC. A different installation purpose requires an explicit grant for that purpose. Check membership, actual permissions and the capability and permission required by Plugin API v1. A UI Action also requires the declared target slot and its specific UI permission. Registry eligibility, the signed manifest and an old Action receipt cannot substitute for the stored permission grant.

Readers leave existing JSONB values and immutable artifact references intact. The original default `{}`, a missing value, an unknown format, a malformed document, a permission outside the signed manifest, or a version mismatch leaves the instance without execution authority. Core stops new dispatch and denies bridge calls for that instance. Reading the row does not migrate it, increment guest violations, change its lifecycle state, or interrupt ordinary IM. Recovery checks the member, purpose and artifact again and records an explicitly approved v1 grant. Application rollback retains the column contents and suspends execution by readers that cannot enforce this format.

The [shared grant vectors](../fixtures/wasm-guest-v1/instance-grants.json) identify the Registry rows that passed current eligibility checks with `eligibleRows`. Their member, conversation, plugin, version and purpose must all match the invocation and its stored grant. Both product profiles must exercise the same installed rows, including a preserved legacy value, explicit replacement and a PUBLIC revocation while TEST remains current. Record the resulting dispatch, bridge attempts, side effects and persisted grant before and after each transition.

## Registry 2.1 conversation surface

Migration 0005 adds the 2.1 format to the existing artifact constraint. A 2.1 row requires validator `registry-2.1.0`, signed manifest version 2.1 and minimum host API 1.1. Signed versions and their immutable metadata remain in the original tables. Install compatible readers before opening new writes. During rollback disable 2.1 registration first and retain authorized reads for published artifacts. Under an exclusive table lock, the down migration refuses to restore the legacy constraint while any 2.1 row exists.

For a 2.1 presentation, bind the [instance grant](../plugin-api/instance-grants-v2.schema.json) to the trusted row's conversation, plugin and active version. Recheck the current actor's scoped eligibility and the explicitly granted presentation permission. Existing stored grants retain their original meaning.

## 0006 Group presentation

Apply this additive migration before enabling the [presentation operations](../http/presentation.openapi.json).
Existing groups have no selection and start at revision zero. A nonzero revision survives clearing.
Core locks the group even on the first write, verifies active membership and OWNER authority,
and compares the original request before checking a fresh expected revision. The immutable receipt
retains only the request identity, client input and resulting revision. An initial clear can produce
a receipt at zero without creating a selection row.

An installed instance and an immutable version are separate references. Core pins the trusted grant
purpose at selection. Changing the instance's active version, status or grant cannot silently retarget
a saved choice. Check current Registry eligibility and the actual instance grant on every projection.
An old selection can be cleared even when it can no longer be displayed. Clear a selection before
removing its instance. Historical receipts do not depend on mutable installation state.

Commit a change and its receipt together with user Sync and Outbox events for every active member.
A no-op records only its receipt. Retries with the original identity return the original revision after
current owner authorization. Preserve both tables during application rollback. Stop presentation
writes before attempting schema rollback. Under exclusive locks the runner refuses to drop either
table while any revision or receipt remains, including a cleared choice or a revision-zero receipt.

## 0007 Group plugin lifecycle

Apply before enabling the [owner commands](../http/lifecycle.openapi.json). Existing rows stay unmanaged. Do not infer a new grant, an activation time or a claim from their presence. Old plugin delivery and authorized retries retain their prior rules. An unmanaged row cannot be adopted by conflicting INSERT or UPDATE. A 2.1 business grant requires a managed, explicitly confirmed installation and a format 2 grant. Eligibility for the exact initiating member, version, purpose, permission and subscription must still hold at execution. No new authority for existing 2.1 rows.

Core inserts an immutable plugin_operations receipt for each accepted command. Compare parsed command objects with sorted permission sets under (actor_id, conversation_id, request_id). Server-owned operation_revision references the latest accepted command. The instance revision also advances on automatic disablement. Lock the instance before changing either table. Append plugin_operation_steps in the same transaction as the progress, effective state and required Sync/Outbox changes. Return the original revision plus the latest progress by step_id. Only SUCCEEDED and FAILED are terminal. Never append after a terminal result. Use READ COMMITTED for step writes so the terminal check sees commits made before the receipt lock was acquired. The insert trigger rejects REPEATABLE READ and SERIALIZABLE because locking an unchanged receipt cannot refresh their fixed snapshot. Failure reasons are bounded, non-secret identifiers. If audit is unavailable the step fails, including any attempted recovery. Preserve original errors separately. No-op receipt lookup does not mutate the instance.

An installation starts at revision 1. Keep the candidate in desired_version during preparation. For an initial failure active_version is null. DISABLED and AUTO_DISABLED keep their version and data. Uninstall retains the old version as previous_version, pins retained_purpose, clears active_version, desired_version and grants, and leaves the instance RETAINED. A failed reinstall preserves these references. Check explicit retained-data confirmation, type, purpose and storage compatibility before reuse. Do not overwrite old command identities, receipts or history.

Every new source and subscription boundary takes its order from the same noncycling sequence **after** acquiring the conversation row lock and before its transaction commits. Gaps do not matter. Do not compare different groups. Pre-0007 sources have null order. For a managed instance scan and claim only when a matching subscription exists and source_order > after_order. Keep a lower bound only while the specific event subscription remains continuous. On disabling (including automatic disablement), uninstall or removal of an event permission, close the subscription by deleting that row. Never revive unclaimed events from a closed interval. On re-enable, reinstall or newly granted event, allocate a fresh boundary. During an upgrade pause preserve the old subscriptions. Recheck each source against the resulting version and current authority. The existing source, outcome and Action histories are immutable. Revoking individual access never grants use under another purpose. A retry within an uninterrupted subscription still needs current authority.

Before releasing an executable claim, serialize on the instance, check current eligibility and the open dispatch gate, then persist its unique event, version and revision. A pending transition blocks new claims and side effects. Keep the original slot until the exact result and any counter or automatic disablement are committed together, or termination and every issued Action outcome are positively reconciled. Automatic disablement wins over a pending switch. A disappeared process, missing local task or elapsed time does not prove termination or rollback. Never wait for a guest while holding a group, membership or user Sync lock. Contended lock acquisition must not invert the order used by other transactions.

For business switches, commit pending and DRAINING before waiting. After confirmed drain, capture snapshot with the original paired version, grants, selected presentation reference and revision if applicable, and each private key's jsonb value and schema_version. Keep it only during the transition. Null data values remain distinct from missing keys. Only an empty store or unchanged backend digest with every storage row at schema_version 1 allows unchanged data reuse. No code transforms state in this version. Check authorization, actual paired readiness, expected revisions and absence of outstanding calls again at switch. Preserve the old rows until the switch transaction commits. On failure restore or verify the unchanged original, never overwrite a concurrent group choice. Clear pending and snapshot only with a verified terminal step. UI operations only need recoverable configuration and version references.

If the process restarts with a pending transition, reconcile the command and authoritative version first. Use RECOVERY_REQUIRED when unresolved. A trusted operator must verify the audit, original and current references, outstanding claim and Action receipts, data snapshot and eligibility before resuming the original recovery under its lock. Preserve an already committed switch. With a proven noncommit, verify or restore the original healthy pair and append the audited failure before releasing the pause. Never clear a slot or restore the old snapshot just because an attempt timed out. No public override.

Deploy compatible readers before writes. To roll back, stop new commands, reconcile pending work and keep services that enforce managed grants, boundaries and pauses. The locked down migration refuses any accepted command, even after uninstall. Without any commands there are no managed entries, claims or subscription references. Only then can the unused ordering metadata be removed while retaining all original sources.

## 0008 Plugin messages and polls

Install before enabling Registry 2.2 or the [poll operations](../http/poll.openapi.json).
Only signed BUSINESS packages with minimum host API 1.2 use Registry 2.2 and grant format 3.
Keep earlier registrations, grants, subscriptions and receipts unchanged. Apply the same
prospective subscription boundaries, instance locks, claim, pause and recovery rules as in 0007.

Core rechecks the current actor, group, version, eligibility, subscription and grants on each operation.
Only a member's committed TEXT event can initiate send_plugin_message. Commit the new PLUGIN row,
its unique message.created Outbox event with fallback TEXT, the creation receipt and audit together.
Do not give that PLUGIN event a Wasm source. Keep the renderer and original version immutable.
The receipt arguments retain question, options and fallbackText. Use event_id as the Action request_id.
Allocate a separate unique messages.request_id and reuse that row via the receipt on replay. Existing reads and ACK behavior are unchanged.

For a confirmed vote, serialize on the group and instance. Look up (actor_id, conversation_id, request_id)
before enforcing one vote per message and member. Return the original acceptance on identical replay
under current authority. A changed choice or target or a second request for the same ballot conflicts.
Commit the immutable private poll_votes row, one poll.vote Outbox event, its attributed Wasm source
and an accepted poll_vote_attempts row together. Use the group as conversation_id, the original
message ID as aggregate_id, NULL message_id and an empty JSON object payload. Keep choices and
voters out of the notification. Audit replayed, denied and conflicting attempts separately without
recording choices. Audit failure aborts the transaction. Resolve an uncertain commit by the original identity.

Only the original instance and version can receive the vote. Load input from the private row.
The record_vote Action request ID is the event ID, independent of the member's HTTP request ID.
In one transaction enforce the instance quota, write plugin_kv, commit the matching immutable receipt
and audit the Action. Aggregate only accepted rows joined by event_id to a record_vote receipt.
An accepted vote alone never contributes to a count. Expose no individual choices or generic state reads.

Stop new writes and reconcile all pending claims before rollback. Retain compatible readers, active
restrictions, old renderers and historical fallback. Under exclusive locks the down migration refuses
any Registry 2.2 artifact, poll subscription, poll event, poll Action or vote history, including a denied
attempt without a vote. Otherwise restore the 0007 constraints and remove only the empty additions.
