# Java Wasm worker deadline and recovery

Parent `2bae343440471852139749aac9c131580961a4f7` passed regular review and both deployment profiles. The independent error-handling specialist found one blocker, EH-4. An HTTP thread performing worker pipe I/O could stay blocked past its deadline. A scheduled kill could also fail without an observer, or race a terminal frame and return a dying process to the pool.

| Parent receipt | SHA-256 |
| --- | --- |
| [Regular review, PASS](product-regular-2bae3434.json) | `2b59cdc4ab3a20c29a68a583cb29200f9e89cd0223f5dc32a1b62d06ac31dc84` |
| [Error-handling review, FAIL](product-error-2bae3434.json) | `ac1ad6f4a2028d79cb45e964fb0c5a7966dfa3a07ac18c84355bec305b24b7f5` |
| [Parity output](product-parity-2bae3434.txt) | `e1919c667656d072b8f60a023990cc14ed9f64e94d391588255eb774b5d12a36` |
| [Parity receipt](product-parity-2bae3434-receipt.json) | `37870825690f231f684ac542a68105e018b4a8ce02e9e8b9741e9850f5423c94` |

The supervisor now waits for startup and exchange on a slot-owned task with an eight-second monotonic deadline. It checks the deadline before sending the module and event, before forwarding callbacks to Core, and after receiving a terminal result. Failure initiates separate signal and operating-system exit waits. The request waits up to two more seconds for cleanup. Unconfirmed work retains the instance and slot. Release discards the old child once the exit is confirmed and the signal and exchange have both finished. The host has two slots and each can own at most one exchange, signal and exit wait. Independent errors are attached to the primary failure. Errors arriving after the request returns are logged as well. Host deadlines propagate as infrastructure failures.

## Local verification

| Command | Result |
| --- | --- |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | Clean parent, five queues, 47 task specifications. Recorded command `C-b96729da-a7d3-49bc-b655-89455131328d`. |
| `go -C backend/go test -count=1 ./plugin-host` and offline `mvn -o -B -f backend/java/pom.xml test` with the existing Maven repository and a separate build directory | Go passed. Java passed five tests. Command group `C-a896fdb9-ca1f-47b6-af7b-6d3d10d4ee59`. |
| `java -cp <Surefire java.class.path> spec/progress/evidence/LOOP1-PLUGIN-WASM-001/BridgeReplyProbe.java contracts/fixtures/wasm-guest-v1/golden.json` | 455 bridge checks passed. The production HTTP handler consumed a real loopback Core claim. Controlled child and pipe completions verified bounded response with signal and exchange outstanding, an independent instance succeeding, duplicate-instance backpressure, retained late error identities, rejection of a late terminal frame, and release after actual completion. Shutdown tests retained two independent failures and the caller's interrupt. Recorded command `C-6e03917b-350b-419a-8047-f917b283dc56`. |
| Frozen architecture, all-scope architecture checker and architecture unit tests, Plugin v1, Registry 2.0, stored instance grants and Python/Node Wasm guest ABI verifiers | All passed in the same command group as Go and Maven. Architecture tests ran 99 cases with one existing skip. |

Fresh fix agent `/root/java_deadline_fix7` worked in the assigned `w-2228/IM-platform` checkout. Recorder run `R-WASM-DEADLINE-FIX7` uses prospective resume after startup discovery. Prompt registration initially failed on Windows pipeline encoding and succeeded from an explicit UTF-8 file. Baseline recovery initially selected Python 2, then detected an untracked Python bytecode file from startup. Using bundled Python 3 with bytecode disabled and moving the generated file outside the repository restored the clean baseline. Test compilation could not read the sandbox build classpath. The authorized offline Maven rerun passed.

The last accepted and synchronized main is `05870afe28269ed5cfa2a40e535a27df515c09d8`. The new candidate on `task/LOOP1-PLUGIN-WASM-001` awaits dual-profile parity, fresh regular review and a different fresh error-handling review on its exact SHA. Hosted acceptance, protected integration, actual-main verification and main-directory synchronization follow those reviews. S4 remains open.
