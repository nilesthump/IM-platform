# Loop 1 infrastructure skeleton

From a clean checkout with Docker Compose, start exactly one backend profile:

```powershell
docker compose -f deploy/compose.yaml --profile go up -d --build
docker compose -f deploy/compose.yaml --profile go down
docker compose -f deploy/compose.yaml --profile java up -d --build
```

The HTTPS/WSS entrypoint is `https://localhost:8443`. Caddy creates a local development certificate; clients must explicitly trust its local CA or opt into insecure certificate verification for development smoke tests. Set `IM_HTTPS_PORT` if 8443 is occupied, and `IM_POSTGRES_PASSWORD` to replace the development-only database password. Only the proxy port is published. Do not run both profiles in one Compose project.

Each profile runs its own Core and Gateway. Core owns Auth/User HTTP, Session/Outbox writes and Registry. Gateway forwards HTTP to Core and owns `/v1/ws` binding, readonly Session validation and revocation connections. Each role retains `/__infra/health`; Gateway retains the `/__infra/ws` transport smoke probe. Go reads the external configuration directory named by `IM_GO_CONFIG_DIR` (see `backend/go/config.example.json`); no credentials are stored in Git. The independent `migrate` service applies the canonical `contracts/database` migration before profile services start. PostgreSQL is persistent in a named volume; `docker compose -f deploy/compose.yaml --profile go down --volumes` discards local data.

Run `tests/infrastructure/smoke.ps1 -Profile go` and then `-Profile java` from PowerShell 7 to build disposable isolated projects and verify running services, migration, Core NATS, HTTPS, and a WebSocket upgrade through actual TLS. The smoke cleans up its own projects and volumes.

## Registry deployment and recovery

Both Core profiles read the same PostgreSQL metadata and the Compose project's `registry-content` volume at `/var/lib/im/registry`. Each filename is the verified SHA-256 of the original bytes. Provision publisher accounts, keys, bindings and space-specific authorization through trusted operating data in migration 0003. Both Core profiles read versions 1.0, 2.0, and 2.1 after migration 0005. New registrations default to disabled in each format. After verifying retained references, set `IM_REGISTRY_WRITES=true` for 2.0 registrations or `IM_REGISTRY_21_WRITES=true` for 2.1 registrations and recreate the selected Core service. To withdraw new 2.1 writes, set only `IM_REGISTRY_21_WRITES=false` and recreate that service. Keep the upgraded readers while 2.1 artifacts exist. An authorized caller can still recover a committed receipt after content verification or retrieve an eligible version.

For a consistent backup, set both registration switches to `false`, recreate Core and quiesce trusted legacy writes and metadata provisioning. Keep the database dump and the immutable volume archive together. The following Linux shell commands use the selected Go profile and a private operator backup directory.

```sh
docker compose -f deploy/compose.yaml --profile go exec -T postgres pg_dump -U im -Fc im > registry.dump
docker compose -f deploy/compose.yaml --profile go exec -T core-go tar -C /var/lib/im/registry -cf - . > registry-volume.tar
```

Restore into an empty database and a fresh volume with both registration switches off. Restore the database with `pg_restore --exit-on-error`, and extract the trusted volume backup at its original root. Before opening new registrations, mount the restored volume read-only into the existing migration image and check every PostgreSQL reference. For a Compose project named `im-loop1` the command is

```sh
docker compose -f deploy/compose.yaml run --rm --no-deps -T -v im-loop1_registry-content:/restore:ro migrate python verify_registry_volume.py /restore
```

The verifier emits one JSON record per registered version, continues past missing or damaged bytes, and exits nonzero if any reference fails. Other database or storage errors cause the command to fail. Restore affected bytes from the verified backup before reopening writes. Only registered versions are retrievable. A file left by an interrupted publication can remain on the volume.
