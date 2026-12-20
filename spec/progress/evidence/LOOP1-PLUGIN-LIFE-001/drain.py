"""Observe PostgreSQL 16 row-lock behavior using the six existing migrations."""
import json
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[4]
GROUP = "00000000-0000-0000-0000-000000000001"
ACTOR = "00000000-0000-0000-0000-000000000002"
TARGET = f"conversation_id='{GROUP}' AND plugin_id='target'"
LOCK = f"SELECT active_version FROM plugin_instances WHERE {TARGET} FOR UPDATE;"
VALUE = f"SELECT value FROM plugin_kv WHERE {TARGET} AND key='example';"


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def probe(cid):
    client = ["docker", "exec", "-i", cid, "psql", "-XqAt", "-U", "postgres",
              "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose"]

    def sql(query):
        return subprocess.run(client, input=query, text=True, stdout=subprocess.PIPE,
                              timeout=20, check=True).stdout.removesuffix("\n")

    def wait_for(query):
        limit = time.monotonic() + 10
        while True:
            value = sql(query)
            if value == "t":
                return
            require(value == "f", (query, value))
            require(time.monotonic() < limit, query)
            time.sleep(0.05)

    # The entrypoint runs a temporary server before it execs the final postmaster.
    startup = """
        read -r process < /proc/1/comm
        case "$process" in
            bash) echo initializing ;;
            postgres)
                if pg_isready -q -U postgres; then
                    echo ready
                else
                    rc=$?
                    case "$rc" in
                        1|2) echo pending ;;
                        *) exit "$rc" ;;
                    esac
                fi ;;
            *) echo "Unexpected PID 1: $process" >&2; exit 1 ;;
        esac
    """
    deadline = time.monotonic() + 30
    while True:
        status = subprocess.run(["docker", "exec", cid, "sh", "-ec", startup],
                                stdout=subprocess.PIPE, text=True, timeout=5)
        status.check_returncode()
        if status.stdout == "ready\n":
            break
        require(status.stdout in ("initializing\n", "pending\n"), status.stdout)
        require(time.monotonic() < deadline, "isolated server did not start")
        time.sleep(0.2)
    version = sql("SHOW server_version;")
    require(version.startswith("16."), version)
    migrations = [ROOT / "contracts/database/migrations" / name for name in (
        "0001_initial.up.sql", "0002_group_operations.up.sql", "0003_plugin_registry.up.sql",
        "0004_wasm_execution.up.sql", "0005_registry_2_1.up.sql", "0006_group_presentation.up.sql",
    )]
    sql("BEGIN;\n" + "\n".join(p.read_text("utf8") for p in migrations) + f"""
        INSERT INTO users VALUES ('{ACTOR}', 'probe', 'probe', 'unused');
        INSERT INTO conversations(conversation_id,kind,created_by,group_create_request_id)
            VALUES ('{GROUP}','GROUP','{ACTOR}',gen_random_uuid());
        INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status)
            SELECT id,'1','a','b','r','{{}}','VERIFIED' FROM (VALUES ('target'),('other')) p(id);
        INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status)
            SELECT '{GROUP}',plugin_id,version,'ENABLED' FROM plugin_artifacts;
        INSERT INTO plugin_kv VALUES ('{GROUP}','target','example','0',1);
        COMMIT;
    """)
    # Interactive psql lets the writer commit only after observing the reader blocked.
    with subprocess.Popen(client, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as writer:
        writer.stdin.write("BEGIN; SET LOCAL idle_in_transaction_session_timeout='35s';\n" + LOCK + f"""
            UPDATE plugin_kv SET value='1' WHERE {TARGET} AND key='example';
            SET application_name='life_holder';
        """)
        writer.stdin.flush()
        wait_for("SELECT EXISTS(SELECT FROM pg_stat_activity WHERE application_name='life_holder' "
                 "AND state='idle in transaction');")
        require(sql(VALUE) == "0", "uncommitted write leaked")
        begin = time.monotonic()
        refusal = subprocess.run(client, input="BEGIN; SET LOCAL lock_timeout='5s';\n" + LOCK,
                                 capture_output=True, text=True, timeout=12)
        elapsed = round((time.monotonic() - begin) * 1000)
        require(refusal.returncode == 3 and "55P03" in refusal.stderr and "lock timeout" in refusal.stderr,
                (refusal.returncode, refusal.stderr))
        require(sql(f"SELECT status,active_version FROM plugin_instances WHERE {TARGET};") == "ENABLED|1",
                "active version changed")
        with subprocess.Popen(client, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as reader:
            reader.stdin.write("BEGIN; SET LOCAL lock_timeout='15s'; SET application_name='life_reader';\n"
                               + LOCK + "\n" + VALUE + "\nCOMMIT;\n")
            reader.stdin.close()
            wait_for("SELECT EXISTS(SELECT FROM pg_stat_activity r JOIN pg_stat_activity w "
                     "ON w.pid=ANY(pg_blocking_pids(r.pid)) WHERE r.application_name='life_reader' "
                     "AND w.application_name='life_holder' AND r.wait_event_type='Lock');")
            other = sql(f"""BEGIN; SET LOCAL lock_timeout='1s';
                UPDATE plugin_instances SET updated_at=now() WHERE conversation_id='{GROUP}'
                    AND plugin_id='other' RETURNING active_version;
                UPDATE conversations SET next_seq=next_seq+1 WHERE conversation_id='{GROUP}' RETURNING next_seq;
                COMMIT;""")
            require(other.splitlines() == ["1", "2"], other)
            writer.stdin.write("COMMIT;\n")
            writer.stdin.close()
            require(writer.wait(timeout=10) == 0 and writer.stdout.read().strip() == "1", "writer failed")
            require(reader.wait(timeout=15) == 0, "reader failed")
            snapshot = reader.stdout.read().splitlines()
            require(snapshot == ["1", "1"], snapshot)
    sql("BEGIN;\n" + LOCK + f"\nUPDATE plugin_kv SET value='2' WHERE {TARGET}; COMMIT;")
    require(sql(VALUE) == "2", "late writer control failed")
    return dict(postgres=version, isolation=sql("SHOW default_transaction_isolation;"),
                migrations=[p.name for p in migrations], lockTimeoutMs=5000,
                observedTimeoutMs=elapsed, sqlstate="55P03", otherInstanceVersion=other.splitlines()[0],
                groupNextSeq=2, beforeCommit=0, afterLock=int(snapshot[1]), afterRelease=2)


if __name__ == "__main__":
    image = subprocess.check_output(["docker", "image", "inspect", "postgres:16",
                                     "--format", "{{.Id}}"], text=True, timeout=10).strip()
    container = subprocess.check_output(["docker", "run", "--pull=never", "--rm", "-d", "--network=none",
                                         "--tmpfs", "/var/lib/postgresql/data", "-e", "POSTGRES_HOST_AUTH_METHOD=trust",
                                         image, "postgres", "-c", "listen_addresses="], text=True, timeout=30).strip()
    try:
        result = probe(container)
    finally:
        subprocess.run(["docker", "stop", "--time", "5", container], check=True, timeout=25, stdout=subprocess.PIPE)
    print(json.dumps(dict(image=image, **result), indent=2))
