# Registry 2.0 first independent review corrections

The assigned worktree is `H:/.codex/worktrees/reg/IM-platform`, branch `task/LOOP1-PLUGIN-REG-001`. Accepted main remains `1641505871f86b366c8da08621d1a6c07c1cb429`. The [original independent FAIL](contract-regular-c79a82db.md) covers rejected candidate `c79a82db26314f212d2e27f9b7f6456f8934d1c3`. The reviewer's original report SHA-256 is `4bee8a4f66df6336dc2696b7787f1bbb6e4e992facf09b48afaa0f9fc1fa3e9c`.

The new oracle and signed fixtures require a fresh request from a second actor with a valid shared-key binding to receive 409. Its retry receives 409, and the original actor still receives a new 201 receipt using the same request ID under their own identity. Original attribution is immutable. PostgreSQL 16 verified both active bindings coexist, the second actor cannot store a success receipt, and the original actor can. The existing receipt foreign key enforces the rule. The original digest and publisher determine conflict on replay.

Both operations share an explicit 500 response. A confirmed missing or digest-mismatched reference uses the catalog JSON error, restricted to REGISTRY_CONTENT_DAMAGED. Unknown internal failures use generic plain text. The OpenAPI checks bind both operations to the shared response and verify the media types and schemas.

## Local verification

| Command | Exit | Elapsed ms |
| --- | --- | --- |
| `docker run --rm --pull never --network container:reg-fix1-pg-01a22c11 --mount type=bind,source=H:/.codex/worktrees/reg/IM-platform/contracts,target=/src/contracts,readonly --mount type=bind,source=H:/.codex/worktrees/reg/IM-platform/tests/database,target=/src/tests/database,readonly --workdir /src --env DB_TEST_ENABLE=1 --env PGUSER=postgres --env PGHOST=127.0.0.1 --env TZ=UTC --entrypoint python3 im-db-review-runtime:latest -B -m unittest discover -s tests/database -v` | 0 | 14219.0 |
| `node contracts/plugin-api/verify-registry.mjs` | 0 | 140.0 |
| `python -Xutf8 -B contracts/plugin-api/verify.py` | 0 | 78.0 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 0 | 6641.0 |
| `python -Xutf8 -B contracts/http/verify-group.py` | 0 | 359.0 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -p test_*.py -v` | 0 | 28718.0 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 985.0 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture -p test_*.py -v` | 0 | 22438.0 |

The architecture suite ran 99 cases with the POSIX symlink case skipped on Windows, which exercised the junction case. The group contract suite ran all 29 cases. The isolated PostgreSQL 16 database suite exercised all 13 cases without skips. The database container was stopped after its run. The oracle passed 5 signed positives, 28 package negatives, 19 reads and 19 registration transitions. The separate fix context is /root/contract_fix, Recorder R-REG-CONTRACT-FIX1, parent R-REG-01a22c11, related independent review R-REG-CONTRACT-REV1. The initial repository recovery reads preceded registration. No candidate was pushed. The next actions are fresh regular review and a different fresh error-handling review of the committed fix followed by applicable hosted acceptance, protected integration, actual-main verification and synchronization. S4 remains OPEN and REG active.
