# Independent regular review · PASS

Actor /root/regular performed a fresh regular review. I did not implement, fix or commit the candidate. This decision covers the architecture and stage-opening candidate alone. A separate fresh error-handling review, hosted checks and synchronized integration are pending.

Reviewed clean commit `461a4084cd715e9e44bfab65a9e05dfcc3610615`, single parent `43b1e4e507545aec7f6c208180571b90ac15a05c`, branch `task/LOOP1-S4-ARCH-001`, root `H:/.codex/worktrees/s4/IM-platform`. Status before and after verification contained only the branch header. I inspected all eight changed Markdown files in the parent..HEAD diff. Every path is in the current Task Spec. The task occurs once in review, Registry once in backlog, with stage S4 OPEN. The S3 Gate seal and SHA-256 of the PR112 closure receipt match the candidate's starting evidence.

The canonical file hashes to ae924126a5d155b4b8057a2b1b3ab82f4a4fbc59fa78c3c2f24c17481cf5456f, its historical PDF to 546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510. The 80-page design input hashes to 65ca4fb2bbb826e283badb10e129ac4b2e01fffb05abd14ae4567a10c6945b87. The version-qualified pause/drain rule and the controlled single-host volume match the two explicit Human decisions. The design supports the three artifact classes, independent grants and client loading, expected-revision updates, request replay, isolated UI/host controls and zero server-side execution for both pure UI classes. The draft wire fields and remaining policies on pp. 38–39, 70 and 73 are carried as later decisions.

Core owns governance, installation/configuration and metadata. Artifacts on the controlled volume are verified before registration; orphaned content is unavailable, referenced missing bytes fail explicitly, and recovery retains historical references. Business WASM remains under Plugin Host. Current Java, Go and client source/dependency boundaries and accepted technology choices are unchanged. The stricter v1 manifest/backend requirements, paired upgrade/previous version service, failure threshold and TEXT-only input remain binding. WSS and Sync do require a separately accepted change for Poll; this candidate identifies that dependency. An unknown commit queries authoritative state, and a failed restore leaves the affected new-format instance paused. Client fallback is local, conditional on current grant and compatible configuration. No unexpected error is classified as successful installation, delivery or loading.

Only eight Markdown files change. No imports, executable catches, fixtures, machine contracts, engine selection, product dependencies, SQL migrations or live acceptance outcomes were introduced. The REG contract-preparation scope and subsequent approval requirements are explicit. The existing five-task dependency graph, two UI test artifacts and immutable Echo/Poll duties match present S4 requirements. No blocking findings.

## Observed commands

The commands below ran in the reviewed checkout through Recorder R-S4-REGULAR-20261130 with Python 3 first on PATH. The recovery verifier reported 46 task specs and zero status entries. The v1 oracle checked 79 vectors and 16 mutation controls. The independent research run is marked prospective_resume for startup inspection before recording. It finished and validated. A supplementary read-only PowerShell listing initially used unsupported brace expansion and a separate rg invocation supplied a comma-separated path; corrected path-based reads succeeded. These were inspection invocations outside the acceptance commands.

| Command | Exit | Elapsed ms |
| --- | ---: | ---: |
| `git status --porcelain=v1 --branch --untracked-files=all` | 0 | 94 |
| `git diff --no-ext-diff 43b1e4e507545aec7f6c208180571b90ac15a05c HEAD` | 0 | 47 |
| `git log -4 --oneline --decorate` | 0 | 63 |
| `C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe -Xutf8 -B tools/verify_frozen_architecture.py` | 0 | 157 |
| `C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 1032 |
| `C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe -Xutf8 -B contracts/plugin-api/verify.py` | 0 | 94 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0 | 25609 |
| `git diff --check 43b1e4e507545aec7f6c208180571b90ac15a05c HEAD` | 0 | 47 |
| `git status --porcelain=v1 --branch --untracked-files=all` | 0 | 78 |
