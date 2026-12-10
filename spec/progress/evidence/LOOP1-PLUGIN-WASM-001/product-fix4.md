# Wasm committed message timestamps

The interrupted independent review of `c45d779b0ef955bff0c5b4dd72172393984aab47` observed the following results on the first frozen guest event. The two probes are recorded under `R-REGULAR-C45D779B`, commands `C-19bd2a3a-bdeb-417f-aad8-2fbe9e91fe65` and `C-6eae292e-50dc-451e-9303-8b3c1016bca3`. The review ended before a complete regular review verdict or specialist review.

| createdAt | Guest contract | Java before fix | Go and Java after fix |
| --- | --- | --- | --- |
| 2026-12-02T01:00:00Z | Accept | Accept | Accept |
| +12026-12-02T01:00:00Z | Reject | Accept | Reject |
| 2026-12-02T01:00:00.1234567891Z | Accept | Reject | Accept |

The guest Event directly references the Sync v1 Message. Its `createdAt` is a string with format `date-time`. The previously accepted committed-message tests exercise uppercase Z, lowercase t, numeric offsets up to 23:59, year 0000, leap days and fractional seconds beyond nanoseconds. The Human decision for midnight requires hour 00–23. The hosts now validate the full wire spelling and Gregorian date using their own standard libraries. Neither host converts the field sent to the guest. [Sync schema](../../../../contracts/websocket/sync-v1.schema.json) · [Guest schema](../../../../contracts/plugin-api/wasm-guest-v1.schema.json) · [Prior hour decision](../LOOP1-JAVA-IM-001/hosted-hour-fix.md)

## Local verification

The fresh fix run `R-WASM-DATE-FIX4` used the assigned task worktree and the unchanged golden event. In the following commands, `$ev` is this evidence directory, `$golden` is `contracts/fixtures/wasm-guest-v1/golden.json`, and `$cp` is the compiled Maven build's Surefire `java.class.path`. [Cases](event-timestamps.json) · [Java probe](EventTimestampProbe.java)

| Check | Result |
| --- | --- |
| Linked Wasm Event, Sync Message and WSS Timestamp through their frozen validators | All 15 expected outcomes matched in each validation, command `C-87c5a5bd-8ecd-423a-ac1e-b4b84a18d9aa`. |
| `go -C backend/go test -count=1 ./plugin-host` | Passed. The normal host entry tests distinguish an invalid claim from a valid claim reaching worker launch. A temporary Go test overlay replayed all 15 cases, command `C-4e0b6dbb-20a6-401e-a163-27695ce37b89`. |
| `mvn -B -o -f backend/java/pom.xml -Dmaven.repo.local=H:/apache-maven-3.9.15/repository -Dim.build.dir=<external build> test` | Passed all five tests, command `C-c961dc99-9890-4e8f-b7e8-4170ca681c47`. |
| `java -cp $cp $ev/EventTimestampProbe.java $golden $ev/event-timestamps.json` | All 15 results and original field spellings matched, command `C-25d007c7-a6d4-40aa-8934-64bfdc922a4b`. |
| `java -cp $cp $ev/BridgeReplyProbe.java $golden` | Passed 303 supervisor checks. |
| Frozen architecture verification, full architecture checker, architecture tests, Plugin v1/Registry, instance grants, Python and Node guest ABI checkers | Passed. Architecture suite ran 99 tests with one existing skip. |

The sandbox initially denied Go cache access and Maven test compilation could not resolve the compiled product classes. Both commands passed when retried with authorized access. The prior clean checkout passed `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`. The final committed SHA and clean recovery check are captured by the fix run for coordinator handoff.

## Previous candidate parity

On `c45d779b`, both profiles executed signed guest `11d8dd59322b0d8e6bf195d8a7354e34645986fb0a685826466d2bf9a6ad596b`. Each profile acknowledged and delivered all 24 independent WSS samples. P95 was 468 ms for Go and 562 ms for Java. The restored Java profile verified 12 versions and two independent faults after importing the Go backup. The archived stdout matches recorder command `C-05ab8b8c-d443-4cbd-95c0-f63da26c46a9`, SHA-256 `e3dad0d3e9d27b45c80c7439897c4fb786658d08ee58740fdaf6dec8d55d3612`. [Complete stdout](product-parity-c45d779b.txt)

The branch is `task/LOOP1-PLUGIN-WASM-001`, with last accepted and synchronized main `05870afe28269ed5cfa2a40e535a27df515c09d8`. Product parity on the new SHA, fresh regular review, distinct specialist review, hosted acceptance, protected integration, actual-main verification and synchronization remain pending. S4 remains open.
