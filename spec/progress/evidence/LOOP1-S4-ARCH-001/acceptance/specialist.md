# Independent error-handling review · PASS

Fresh specialist /root/error_review did not implement, fix or perform the regular review of this candidate. Regular review PASS preceded this review and its receipt SHA-256 is 78f671c8f57d6d2cafe928ed01fe332a36322e1a55ddf00b093a02b16b1e57a3.

Parent 43b1e4e507545aec7f6c208180571b90ac15a05c through candidate 461a4084cd715e9e44bfab65a9e05dfcc3610615. Assigned linked checkout H:/.codex/worktrees/s4/IM-platform on task/LOOP1-S4-ARCH-001. Before and after the review, the committed checkout had an empty porcelain status including all untracked files. The acceptance verifier also reported zero entries and recognized 46 tasks. The user and design source support the two versioned execution choices and the controlled volume per the evidence. Checked the external source file digest. The change consists exclusively of eight Markdown files. It adds zero executable error handlers, defaults, native adapters, promises, exception wrappers or imports.

## Reviewed inputs

| Path | Input SHA-256 | Review disposition |
| --- | --- | --- |
| spec/architecture/README.md | 978fc558fd3e8177c09498b44213576847abbe971b01c4d3182f02338fdf5cd4 | Links to candidate and its pending status are explicit. |
| spec/architecture/baseline.md | 2ff1d121805e204b6cf13f0a69955d86812475b3e652a796684c0b69dcd118b1 | New digest binds canonical bytes, prior digest and immutable PDF remain distinguishable. |
| spec/architecture/decisions/ADR-0015-s4-plugin-platform.md | 5592a99fd41f3f3bf99d8450c2420533c92aa7f0a0e3cd61594496bd1b35353f | Recovery and migration are version-scoped; blocked decisions have a named successor task. |
| spec/architecture/frozen-architecture.md | ae924126a5d155b4b8057a2b1b3ab82f4a4fbc59fa78c3c2f24c17481cf5456f | Reviewed artifact, install, UI/device and upgrade branches individually below. |
| spec/progress/current.md | 0870d6efffd888eabd0cb1e35a5d8fa3ce18e76fda429100fd2bf6d16e5ee3f0 | S4 OPEN, S4 architecture in review and Registry in backlog agree with the actual queues. |
| spec/progress/evidence/LOOP1-S4-ARCH-001/startup.md | c6bf3a092cc9c6601ba7fcd53cfc704fdc73b687efc29c34bb2b31ce60a7fa6e | Reproduces user choices, identifies input hash, PR112 and bounded baseline checks, and discloses recovered instrumentation issues. |
| spec/tasks/backlog/LOOP1-PLUGIN-REG-001.md | ac8814b380dc7ec4287962b3b127837cecabd2e42abbe78b9b3fa944c3076598 | Requires rejection of mixed or fake artifacts and failure/replay cases before runtime work. |
| spec/tasks/review/LOOP1-S4-ARCH-001.md | 8d389505568d03bf1f8b444eef8c7091f67f97e6f5553868940af70c117aebf6 | Explicit prerequisites, paths, dual-review sequence, and future closure conditions. |
## Fault and recovery inventory

- §§8.1 and 8.2. Invalid entry, immutable content mismatch, sandbox failure or invalid grants rejects the affected operation. Verification receipts bind actual content. No success can be manufactured by a manifest boolean, a directory entry or an already stored byte sequence. The volume write precedes registration. A failed metadata commit leaves an inaccessible orphan, and missing or corrupt referenced bytes are explicitly rejected and reported while unrelated IM stays available. Prior content, including referenced renderers, is retained.
- §8.2 and §9.1. The expected group revision prevents a stale overwrite. Conflicts return current revision. An uncertain commit requires querying the authoritative receipt and retrying under the original identity. Different content under one identity is rejected. Each device records the load outcome and reason independently. An incompatible or unavailable renderer falls back locally only to an authorized compatible previous renderer or to the host default. Historical fallback text is read-only and access-controlled. A successful group revision or continued host UI is insufficient evidence of a successful plugin load.
- §§8.2 and 9.1. Denied or revoked authority ends new interactions. Offline cleanup remains pending until observed, without a reported success. A failed server preparation is INSTALL_FAILED. A legal UI-only installation has no backend preparation; the positive-path zero-work checks distinguish that design from a failed backend.
- §9.2. Existing v1 and its golden outcomes continue to require the paired old version serving through upgrade. Only the new business format pauses target writes and side-effecting actions and drains accepted work. On failed cutover, the consistent old state and pair must be restored and confirmation obtained before reopening. Unknown switch results require checking authority. Failed rollback stays paused for explicit recovery. Pure UI recovery is local, cannot revert a group revision and does not run WASM migration.
- ADR-0015 migration. Old stored identities and v1 schema remain intact. Withdraw new writes first and refuse the old constraint when it cannot represent existing classified data losslessly. Runtime quotas, audit-write failure policy, actual trust policy and proof on real hosts are explicitly pending. Static contract vectors and the S3 seal establish no live S4 acceptance. Governing unknown-error propagation remains applicable.

No blocking findings. Positive judgment is bounded to the exact pre-CI architecture candidate. Hosted verification, protected integration and safe main synchronization remain pending.

## Local command evidence

Recorded in R-S4-ERROR-20261130. Startup evidence used prospective_resume. The recorder finished and validated with 25 events. Git warned that the sandbox account could not read its global ignore file; the explicit all-untracked status and repository recovery verification passed. Tests used bundled Python 3 first on PATH and a writable Go cache.

| Command | Exit | Elapsed ms |
| --- | ---: | ---: |
| git rev-parse --show-toplevel | 0 | 47 |
| git status --porcelain=v1 --untracked-files=all | 0 | 78 |
| git diff 43b1e4e507545aec7f6c208180571b90ac15a05c HEAD | 0 | 46 |
| git log -2 --oneline --decorate | 0 | 47 |
| C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe -Xutf8 -B tools/verify_frozen_architecture.py | 0 | 125 |
| C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe -Xutf8 -B ci/check_architecture.py --scope all --json | 0 | 922 |
| C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe -Xutf8 -B contracts/plugin-api/verify.py | 0 | 94 |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 0 | 23016 |
| git diff --check 43b1e4e507545aec7f6c208180571b90ac15a05c HEAD | 0 | 47 |
| git status --porcelain=v1 --untracked-files=all | 0 | 78 |
