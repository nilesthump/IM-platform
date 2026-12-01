# Independent regular review of the Registry product

**PASS** for the full difference between accepted PR116 main `21b9e363b005f48d5a8c61abca8dd144fb1715f8` and candidate `0057cd808bc7bf8b05b3ea44bc66ae8212d8f525`. I found no outstanding regular-review defect. The current task is LOOP1-PLUGIN-REG-001 in review and the S4 Gate is open.

I am `/root/reg_regular4`, a fresh reviewer assigned by `/root`. I did not implement or fix the product or conduct any earlier regular or specialist review. I inspected the clean committed checkout in the assigned `H:/.codex/worktrees/reg/IM-platform`, branch `task/LOOP1-PLUGIN-REG-001`. The accepted base is the merge base. Start and final status were clean. All review outputs are external to the repository. The next step is a different fresh error-handling review of this exact candidate. Hosted verification, protected integration and main-repository synchronization remain pending.

## Scope and authority

I resolved the current task across all five queues, checked the review status, progress and dependency evidence, and checked the canonical Markdown and historical PDF hashes against the baseline. The hashes were `9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe` and `546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510`. I applied §§2.1–2.3, 3, 6.1, 8–11 including SRC-01 through SRC-07, and 20, ADRs 0015 and 0016, the sync-plugin domain, invariants and S0 acceptance, both plugin schema/policy generations, Registry HTTP, migration and fixture contracts, plus minimality, independent review, execution, technology and error-handling governance.

My full-range path check counted 50 authorized paths with the task queue move counted as two, or 49 entries with rename detection. The task and current record preserve prior rejections, PR116 provenance and product handoff. Product SHA `e09ad58e841cb85a9abe0b9da8ab9cf4f478f3f9` has the same product, deployment, CI, tests and contracts as the reviewed head. There is no change to accepted contracts, migrations or architecture from the PR116 base.

## Product review

- At each normal Core entry point the handlers use the mounted canonical schemas and validate the actual bytes. I checked strict JSON, type-specific component pairing, per-file role, size and hash, platform/permission/slot constraints, bounded Wasm section framing, passive resources, the restricted declarative view and CSS grammar. Each profile verifies Ed25519 over the canonical signed subset and hashes the complete canonical package. No renderer or backend executes during registration.
- Registration uses authoritative Session checks, a locked current trusted publisher binding and fixed-order transaction locks for request and version identities. Both profiles publish with create-only links, flush the file and directory, and verify the published digest before inserting the artifact and immutable receipt in one PostgreSQL transaction. Same-input retries revalidate the binding and content. The original publisher can recover the committed receipt with new writes disabled. A failed metadata commit can leave an unreachable blob.
- Reads establish active membership, exact grant and per-purpose eligibility, with current key/binding or legacy publisher checks. Expected-hash comparison and reading the A01 file occur after authorization. A directory under a digest is an unusable reference. Missing/mismatched/non-regular entries return the catalog damage result to an authorized caller. Other I/O and database failures retain the generic server failure. The recovery verifier uses the entry's own metadata, reports each unusable reference, and continues to subsequent references. Both deploy profiles use the same controlled volume and additive schema, with new writes off by default.
- Go Registry logic is Core-owned. Java Gateway forwards the raw target and credentials, while Core owns signing validation, SQL, authorization and file access. The shared Tomcat configuration constrains encoded separators to the GET route's final segment. There are no new runtime or core library dependencies. The package validation, transaction serialization, durable publication and coupled backup/restore checks address current acceptance conditions. The patch adds no future host or lifecycle implementation.
- The first regular rejection concerned encoded legacy slash labels and request correlation. The second concerned encoded backslashes and Unicode labels in PostgreSQL's JSON rows. I traced the final decoding, row framing and tests through both profiles. The previous specialist rejection concerned directories at digest addresses. The revised code checks entry type and keeps volume-level failures distinct. I inspected the tests for a successful and denied GET, unavailable volume, unrelated paths/methods and per-reference restoration.

## Recovery evidence

I checked the actual fix3 snapshot at `C:/Users/21441/AppData/Local/Temp/reg-product-fix3-01a22c11` against my independent audit, the committed raw reports and the independently attested recovery oracle SHA-256 `7f1ba9785687095bfb6331271afd487f53393c39149097195213e38ddbee51f4`. All six oracle source hashes match exact candidate Git blobs. The PostgreSQL custom dump has SHA-256 `224fdb08b2a338bab6f0dd99492139e95238a25691a741659346508ae1951a3a`. The TAR has SHA-256 `17f5946b156fa2c0960a11e07822d653bddd327534ee468cd9f6b4ecb0f33c3a`. I rehashed every file in the TAR, decoded all eight legacy ZIPs, checked the identities and paired original components, and compared the other four canonical packages with the contract fixtures.

| Actual verifier output | Exact outcomes across 12 unique version identities | SHA-256 of stdout |
|---|---|---|
| Healthy | 12 ok | `efaab0072cb435c0a9f9c9cd9ca3d4726d5316a756df14aa9cd50751a572a242` |
| Directory | Row 2 damaged, 11 ok, including all ten later rows | `4288bf84786e98b2a4d9f1c282401ee84979230e72ec463399d862e1caa675e6` |
| Two faults | One missing, one digest damaged, ten ok | `3247c6293d26fa83759020e0c3b04e9ea66a0ffed0a615c8bb4da35b114be77f` |

I checked each of the 36 identity/status pairs. The raw reports match the archive-bound oracle and the three committed evidence blobs byte for byte. The fixer’s recorded Go and Java TLS commands both exited 0, in 91.047 s and 228.641 s. Each emitted the directory-damage, grant-denial and unavailable-volume success marker. Java also recorded restoring the Go snapshot and checking later healthy rows. Their respective stdout hashes were `e5a7347bf44f892a11dc52b259516ad3eb5f65db0a9cdeea15ba20b73762ea83` and `d083db858f1aa90989abaa08cd88a70c04414e1ffa84468ad73acd669e87d1d2`. The fixer ran all 13 real PostgreSQL migration cases. I reviewed those runs and independently verified their archived inputs/outputs without launching another TLS deployment.

## Independent commands

Commands ran from the assigned checkout. Durations for multiple commands on a single row cover the recorded PowerShell group. BASE and HEAD are the exact SHAs above. The complete command argv, timings and output hashes are in the external research record.

| Command | Exit | Seconds | Observed result |
|---|---:|---:|---|
| Git root, status, unstaged and staged diff, base-to-head stat, recent history and merge base | 0 | 0.797 | Assigned root and clean review branch |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json`, `python -Xutf8 -B contracts/plugin-api/verify.py`, `node contracts/plugin-api/verify-registry.mjs` | 0 | 1.656 | No architectural violations, 79 old outcomes and 16 mutations, 5 signed packages/28 invalid cases/25 fetches/20 registration transitions |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0 | 25.813 | One review task, five queues, zero status entries and diff lines |
| `go -C backend/go test ./...`, `python -Xutf8 -B ci/classify.py --base BASE --head HEAD`, Git whitespace, product-tree and authority-tree comparisons | 0 | 1.047 | Go suite cached, all 14 job categories selected, comparisons clean |
| `python -Xutf8 -B product-regular-r4-audit.py` in the external evidence directory | 0 | 0.610 | Scope, TAR, original ZIP components, exact data hashes and all 36 rows verified |
| `python -Xutf8 -B product-fix3-restore-check.py` from external evidence, `go -C backend/go test ./core -run TestRegistrySignedPackages -count=1`, Git status | 0 | 1.625 | Real local directory classified as damaged and following reference as healthy, fresh Go golden test passed, checkout clean |
| Read and correlate actual fixer Recorder commands, output blobs and terminal statuses | 0 | 0.422 | Both TLS profiles and PostgreSQL completed |
| Final Git status using an external empty global excludes file and rev-parse | 0 | under 1 | No changes, exact reviewed HEAD |

Git's default user-ignore file was inaccessible. A diagnostic attempt to use Windows NUL as the alternative excludes file was rejected. The final check used an actual empty file. An exploratory attempt to parse an entire JSONL stream as one JSON value also failed. Reading the records individually produced the verified TLS details above.

External Recorder run `R-REG-REGULAR4-01a22c11`, parent `R-REG-01a22c11`, finished and validated with 37 events. Terminal event hash `32df6c03521574ade81ffce8789e6977bf51d4d988d184b32c1c92f3b07552d0`. This is the regular review result for this candidate. The specialist check and hosted acceptance have their own outcomes.