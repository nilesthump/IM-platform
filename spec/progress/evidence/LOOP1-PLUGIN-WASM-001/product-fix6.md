# Wasm supervisor reply and termination fixes

The independently reviewed parent was `2b7ac7a4f6f30bff1877bfa3556bda0f820f9193` on `task/LOOP1-PLUGIN-WASM-001`. Its [regular review](product-regular-2b7ac7a4.json) passed. Its [error-handling review](product-error-2b7ac7a4.json) failed on three findings. The archived reports are byte copies of the reviewer outputs. Their respective SHA-256 values are `b3feeda5294dc4ea6dc03e7b809a4b1503dc15d8466cb7de88991fcfacbda4ca` and `34a7a00829392567c053f244aedd80843075661f91e2cffcdf390ef04cb6315a`.

| Finding | Change and rationale |
| --- | --- |
| EH-1 | The Go and Java supervisors bind accepted and rejected results to the typed callback. A denial may follow loss of authorization or a mismatched invocation. Other results require the bound plugin, conversation and version. An authorized unrepresentable Action can only yield invalid. Conflict requires an Action, unavailable_slot requires UI, and a marked resource refusal requires a Query or a plugin_state put. Core retains the authority to determine storage growth, current grants and page contents. The streaming argument check also works when args precedes call. |
| EH-2 | Go interrupts a failed child once. Its bounded wait uses the same two-second interval as the Java host. An already reaped child is recognized through its OS process state. Signal, wait and deadline failures remain observable. If the wait times out, the request fails while the instance and slot remain reserved. One waiter for that child releases them after OS confirmation and records the late result. Each of the two slots can hold at most one such child. |
| EH-3 | Go joins the exchange, context and interrupt errors. Java suppresses failed cleanup on the original exchange error, restores an interrupt received during cleanup and retains the reservation on unconfirmed termination. Closing the Java host shuts down the watchdog and attempts both child cleanups, preserving further exceptions on the first failure. |

## Verification

The fresh fix agent was `/root/reply_fix6` in the assigned `w-2228/IM-platform` worktree. Recorder run `R-WASM-REPLY-FIX6` uses prospective resume following the initial repository recovery reads. The run directory is under the coordinator release directory at `fix6-recorder/runs/R-WASM-REPLY-FIX6`.

| Command or check | Local result |
| --- | --- |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | Clean recovery passed on the parent, with one current task in review. Command `C-3e4e32eb-91e1-4599-9cc7-0a61f3ec5242`. |
| `go -C backend/go test -count=1 ./plugin-host` | Passed on the final sources. The tests exercise the frozen Action and Query vectors, type-specific rejections and stale binding. The supervision test checks original error identities on timeout, exchange failure and simultaneous signal failure. A real child that waits for pipe closure covers timely exit, delayed release and an already reaped child. Command group `C-3359b793-ce19-4a1d-86d0-654e378f078f`. |
| `mvn -o -B -f backend/java/pom.xml test` with local Maven repository and separate build directory | 5 tests passed with the final Java sources. Same command group as Go. |
| `java -cp <Surefire java.class.path> spec/progress/evidence/LOOP1-PLUGIN-WASM-001/BridgeReplyProbe.java contracts/fixtures/wasm-guest-v1/golden.json` | 455 bridge reply checks passed on the compiled supervisor. Controlled process doubles verified confirmed, unconfirmed and interrupted terminations, primary and suppressed errors, and independent cleanup of two failing children and the watchdog. Command `C-00811b5c-9a93-4279-859d-11fb2d5adc0a`. |
| Frozen architecture, `ci/check_architecture.py --scope all --json`, architecture tests, Plugin v1, Registry 2.0, instance grants and Python/Node Wasm guest ABI verifiers | All eight commands exited 0. Architecture tests ran 99 cases with one existing skip. The Node ABI verifier ran a compiled guest. Command group `C-99574b9c-8fb8-4492-a0c4-97c6d29f331f`. |

Windows PowerShell lacked Get-FileHash in its child environment. PowerShell 7 ran the recovery check. Initial sandbox attempts lacked access to the Go cache and Java test compilation classpath. Authorized offline reruns used the existing toolchains and caches. The first real-process Go regression found that Windows returned invalid argument when signalling an already reaped child. The final branch recognizes the confirmed process state before signalling and the regression passed.

The last accepted and synchronized main is `05870afe28269ed5cfa2a40e535a27df515c09d8`. The parent passed parity with 24 messages in each profile, as recorded in its regular review. The coordinator takes over the committed fix for new candidate parity and sequential fresh regular and error-handling reviews. Exact-head CI, protected integration, actual-main verification and safe synchronization to the main directory are pending. S4 remains open.
