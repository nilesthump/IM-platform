# Go S1 real TLS messaging slice

Run from a clean checkout with Docker Compose and Python 3.10 or newer:

```text
python3 -B tests/e2e/go_tls_messaging.py
```

The standard-library harness builds the existing Go Compose profile with PostgreSQL 16, NATS 2.10, canonical migration 0001 and Caddy. It creates a unique disposable project, temporary external configuration and a free local HTTPS port. It copies only Caddy's public local root CA to a temporary file. Both HTTPS and WSS require that CA and verify `localhost`; untrusted CA and actual certificate hostname mismatch are negative controls. Generic TLS errors do not count as hostname verification. Default Caddy rejects unknown SNI before sending a certificate, as the preserved first attempt demonstrated. For the negative handshake only, the owned Caddy admin API temporarily sets `fallback_sni=localhost`, delivering its existing certificate to `wrong.invalid`; the strict client must report a certificate hostname mismatch. The original JSON configuration is restored and checked for equality in `finally` before any positive business traffic. This temporary setup is justified by the actual negative-control gap, adds no production configuration, and copies no private key.

Canonical HTTP/WSS fixtures supply input and outcome expectations. The actual entrypoint covers registration/login, exact username search, bidirectional friend/direct uniqueness, `hello`, durable ACK rows, one logical Outbox, NATS realtime delivery to B, no duplicate/outsider delivery, stable retry, content conflict, nonmember rejection, replacement/logout revocation and stale-token rejection. A narrowly scoped temporary deferred database trigger fails one real COMMIT; the TLS send must reject and leave Message, Outbox and sequence unchanged. The trigger is removed in `finally`; canonical migrations and product code are unchanged.

ACK followed by an independent PostgreSQL read confirms committed rows. Reading B's socket after A's ACK does not establish a new cross-socket timing guarantee. The same candidate's existing live Go normal/race suites additionally exercise blocked actual COMMIT/ACK timing, duplicate/out-of-order events, Sync recovery and GROUP500. Run them with `DB_TEST_ENABLE=1`, a disposable migrated PostgreSQL 16 database via `PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE` and NATS 2.10 via `NATS_URL`; a runtime skip is not acceptance.

The existing CI deploy job runs this harness; E2E changes select existing Go/deploy/architecture/source_go jobs, including deleted paths. No extra dependency, job or product service is introduced. Cleanup inspects exact project labels and removes only owned containers and volumes. Credentials/tokens and message bodies are never printed; generated configuration/CA files remain temporary. The named friend403 fixture remains `DEFERRED_BY_HUMAN` under ADR-0004, separately reported, never counted PASS. Java/client/plugin/capacity/full-release acceptance belongs to later stages. Local PASS requires fresh independent review and exact-head hosted CI before Task or S1 acceptance.

## Group plugin lifecycle

Run `python -Xutf8 -B tests/e2e/parity.py` with the existing WABT, Node and Compose prerequisites. Both profiles run `lifecycle_tls.py` against disposable PostgreSQL, the deployed gateway and the real supervised worker. Signed test guests use an identical backend across a compatible switch and identify their bound version in the event. Each version has its own Action request ID. A write on the new version survives rollback, replay, restart and uninstall. A start trap and an event-only trap distinguish preflight from event dispatch. SQL triggers inject failures only in the owned test project. One observation delays a real result transaction. A separate test represents an unresolved call with a durable claim for which the fixture knows no guest was launched.

### Reconciliation after interruption

A timeout or lost response requires a read of the original operation by its authorized actor. Never resubmit with a new ID to infer the outcome. A committed switch is authoritative. Do not restore a stale snapshot over later writes. On restart, interrupted work remains paused for reconciliation.

For a **confirmed** unresolved operation only, a trusted operator must reconcile the original actor, group, operation, current version, audit, snapshot if taken, and every possible Action outcome against the durable receipts. Fence the old Core and verify that any prior worker has terminated. If this cannot be established, leave the instance paused. Do not clear database markers manually.

On the single active Core, set `IM_LIFECYCLE_RECOVERY` for one startup to `actorId,conversationId,operationId`. If the original claim is outstanding and its termination and effects are positively confirmed, append `,claimEventId,claimVersion,claimRevision` from that exact claim. This is a privileged startup instruction, never a client parameter. The host and private claim callback must be reachable. After startup check the original operation, terminal audit, version, data and pause flag. A failed switch should leave the verified old pair active and the operation failed. An accepted stop may complete after reconciliation. Any unverified state must stay paused. Remove the startup setting before ordinary restart. Preserve records and use a compatible Core throughout rollback.

## Echo, Poll and UI samples

The [sample guide](../../plugins/fixtures/README.md) describes the shared installation and observation helpers. Both profiles run `fixture_tls.py` after the lifecycle cases. A new group installs two UI-only packages, an Echo conversation renderer and a separate Poll message renderer. The authorized Web delivery probe requests exact signed script bytes and checks that the Wasm body and a second read are denied. The messaging probe compares both recipients, the committed PLUGIN and TEXT rows, Outbox, the original renderer reference and continuous Sync pages.

Votes use the managed TEST instance. The harness exercises withdrawal of consent with PUBLIC eligibility still present, missing vote permissions, an audit failure at commit, concurrent duplicates, conflicts, replay after a lost HTTP response and a version switch. No new public test route is used. The runner observes transport and storage only. The separate Chat runs must still establish guest isolation, device-specific loading, explicit host confirmation and the visual result.
