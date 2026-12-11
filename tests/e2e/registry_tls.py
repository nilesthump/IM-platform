"""Registry contract goldens through verified TLS and the real PostgreSQL/A01 pair."""

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import quote, urlencode
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
FIXTURE = json.loads(
    (HERE.parents[1] / "contracts/fixtures/registry/golden.json").read_text(
        encoding="utf-8"
    )
)
VECTORS = {v["name"]: v for v in FIXTURE["positive"]}
SURFACE = json.loads((HERE.parents[1] / "contracts/fixtures/registry/surface-v2.1.json").read_text(encoding="utf-8"))
POST = "/v1/registry/artifacts"
VOLUME = "/var/lib/im/registry"


def check(value, reason):
    if not value:
        raise AssertionError(reason)


def exchange(
    port, context, method, path, token=None, body=None, abandon=None, headers=None
):
    connection = http.client.HTTPSConnection(
        "localhost", port, context=context, timeout=20
    )
    request_headers = dict(headers or {}, **{"Content-Type": "application/json"})
    if token is not None:
        request_headers["Authorization"] = "Bearer " + token
    try:
        raw = (
            body
            if isinstance(body, bytes) or body is None
            else json.dumps(body).encode()
        )
        connection.request(method, path, body=raw, headers=request_headers)
        if abandon:
            abandon()  # Observe commit independently, discard the response.
            return None, None
        with connection.getresponse() as response:
            data = response.read()
            check(
                response.getheader("Cache-Control") == "no-store",
                f"{method} {path} {response.status} cache",
            )
            media = (response.getheader("Content-Type") or "").split(";")[0]
            if media == "application/json":
                return response.status, json.loads(data)
            check(
                media == "text/plain"
                and response.status == 500
                and data == b"Internal Server Error",
                "unexpected internal-error response",
            )
            return response.status, data
    finally:
        connection.close()


def error(reply, status, code, rid):
    actual, obj = reply
    check(
        actual == status
        and obj.get("requestId") == rid
        and obj["error"]["code"] == code,
        f"expected {status}/{code} for {rid}, received {reply}",
    )
    if status == 403:
        check(
            obj
            == {"requestId": rid, "error": {"code": code, "message": "Access denied"}},
            "403 disclosure",
        )


def read_path(conv, plugin, version, rid, purpose, expected=None):
    query = {"requestId": rid, "purpose": purpose}
    if expected is not None:
        query["expectedHash"] = expected
    return f"/v1/conversations/{conv}/registry/{plugin}/{quote(version, safe='')}?" + urlencode(query)


def legacy_versions():
    base = FIXTURE["legacyFetch"]
    yield dict(base)
    for version in ("release/2025", "release%2F2025", "registry/registry",
                    "2025\\spring", "2025%5Cspring", "2025\u2028spring", "2025\u0085fall"):
        manifest = dict(base["manifest"], version=version)
        # Preserve both historical components and put the exact version in the ZIP itself.
        output = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(base["packageBase64"]))) as source:
            with zipfile.ZipFile(output, "w") as target:
                for item in source.infolist():
                    data = source.read(item)
                    if item.filename == "manifest.json":
                        data = json.dumps(manifest, separators=(",", ":")).encode()
                    target.writestr(item, data)
        package = output.getvalue()
        yield dict(base, version=version, manifest=manifest,
                   packageHash=hashlib.sha256(package).hexdigest(),
                   packageBase64=base64.b64encode(package).decode())


def install_legacy(sql, write, user, reviewer, conv, old):
    plugin, ver = old["pluginId"], old["version"]
    write(old["packageHash"].lower(), base64.b64decode(old["packageBase64"], validate=True))
    manifest = json.dumps(old["manifest"]).replace("'", "''")
    sql(f"""INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status)
        VALUES ('{plugin}','{ver}','{old["packageHash"]}','{old["backendHash"]}','{old["rendererHash"]}','{manifest}','VERIFIED');
        INSERT INTO registry_version_access VALUES ('{plugin}','{ver}','{user}','{reviewer}');
        INSERT INTO registry_grants VALUES ('{user}','{conv}','{plugin}','{ver}','PUBLIC',true,false,false)""")


def surface_controls():
    return json.loads(subprocess.check_output(["node", str(HERE / "registry_sign.mjs"), "surface"]))


def public_read(call, conv, token, req, *, allowed=True):
    manifest = req["package"]["manifest"]
    rid = str(uuid.uuid4())
    path = read_path(conv, manifest["pluginId"], manifest["version"], rid, "PUBLIC", req["packageHash"])
    reply = call("GET", path, token)
    if allowed:
        check(reply == (200, dict(requestId=rid, packageHash=req["packageHash"], package=req["package"])),
              "exact public fetch " + manifest["pluginId"] + "/" + manifest["version"])
    else:
        error(reply, 403, "AUTHORIZATION_DENIED", rid)


def exercise_surface(profile, call, sql, users, tokens, conv, read_blob, change_core):
    declarative = SURFACE["positive"][0]
    seed = declarative["request"]
    controls = surface_controls()
    fresh20 = controls["fresh20"]

    def totals():
        return [int(n) for n in sql("SELECT (SELECT count(*) FROM plugin_artifacts)||','||"
                                    "(SELECT count(*) FROM registry_receipts)").split(",")]

    start_artifacts, start_receipts = totals()
    error(call("POST", POST, tokens[0], seed), 503, "REGISTRY_WRITES_DISABLED", seed["requestId"])
    change_core(False, writes21=True)
    error(call("POST", POST, tokens[0], fresh20), 503, "REGISTRY_WRITES_DISABLED", fresh20["requestId"])
    for case in controls["invalid"]:
        req = case["request"]
        error(call("POST", POST, tokens[0], req), 400, "VALIDATION_FAILED", req["requestId"])
    collision = SURFACE["collidingVersion"]["request"]
    error(call("POST", POST, tokens[0], collision), 409, "REGISTRY_CONFLICT", collision["requestId"])
    public_read(call, conv, tokens[0], VECTORS["declarative"]["request"])

    # Read as the opposite DIRECT member, who holds no publisher binding for this plugin.
    for vector in SURFACE["positive"]:
        req, receipt = vector["request"], vector["receipt"]
        publisher = 1 if vector["name"] == "custom" else 0
        member = 1 - publisher
        plugin, version, digest = receipt["pluginId"], receipt["version"], receipt["packageHash"]
        check(call("POST", POST, tokens[publisher], req) == (201, receipt), "2.1 receipt " + vector["name"])
        row = f"plugin_id='{plugin}' AND version='{version}'"
        check(sql(f"SELECT registry_format||','||validator_version||','||publisher_id||','||package_hash "
                  f"FROM plugin_artifacts WHERE {row}") == f"2.1,registry-2.1.0,{users[publisher]},{digest}",
              "2.1 published metadata " + vector["name"])
        check(hashlib.sha256(read_blob(digest)).hexdigest() == digest, "2.1 persisted A01 " + vector["name"])
        public_read(call, conv, tokens[member], req, allowed=False)
        sql(f"INSERT INTO registry_version_access VALUES ('{plugin}','{version}','{users[publisher]}','{users[2]}');"
            f"INSERT INTO registry_grants VALUES ('{users[member]}','{conv}','{plugin}','{version}','PUBLIC',true,false,false)")
        public_read(call, conv, tokens[member], req)

    change_core(True)
    check(call("POST", POST, tokens[0], seed) == (201, declarative["receipt"]), "2.1 authorized replay after stop")
    new_identity = dict(seed, requestId=str(uuid.uuid4()))
    error(call("POST", POST, tokens[0], new_identity), 503, "REGISTRY_WRITES_DISABLED", new_identity["requestId"])
    check(call("POST", POST, tokens[0], fresh20) == (201, dict(VECTORS["declarative"]["receipt"],
          requestId=fresh20["requestId"], packageHash=fresh20["packageHash"], version=fresh20["package"]["manifest"]["version"])),
          "fresh signed 2.0 write with 2.1 stopped")
    for vector in SURFACE["positive"]:
        public_read(call, conv, tokens[0 if vector["name"] == "custom" else 1], vector["request"])

    plugin, version = declarative["receipt"]["pluginId"], declarative["receipt"]["version"]
    grant = (f"actor_id='{users[1]}' AND conversation_id='{conv}' AND plugin_id='{plugin}' "
             f"AND version='{version}' AND purpose='PUBLIC'")
    sql(f"UPDATE registry_grants SET granted=false WHERE {grant}")
    public_read(call, conv, tokens[1], seed, allowed=False)
    sql(f"UPDATE registry_grants SET granted=true WHERE {grant}")
    key = seed["package"]["manifest"]["signerKey"]
    binding = f"plugin_id='{plugin}' AND publisher_id='{users[0]}' AND public_key=decode('{key}','base64')"
    sql(f"UPDATE registry_publishers SET active=false WHERE {binding}")
    public_read(call, conv, tokens[1], seed, allowed=False)
    error(call("POST", POST, tokens[0], seed), 403, "AUTHORIZATION_DENIED", seed["requestId"])
    sql(f"UPDATE registry_publishers SET active=true WHERE {binding}")
    public_read(call, conv, tokens[1], seed)
    check(totals() == [start_artifacts + 4, start_receipts + 4], "mixed-format durable artifact/receipt counts")
    change_core(False)
    print(f"PASS Registry {profile} TLS 2.1 three signed execution types, nine rejection cases, immutable versions, "
          "member grants, original publisher, durable replay and independent 2.0/2.1 stops", flush=True)


def exercise(
    profile, port, context, sql, users, tokens, conv, compose, pipe, change_core
):
    core = "core-" + profile
    actors = dict(zip(("alice", "bob", "carol"), range(3), strict=True))

    def call(method, path, token=None, body=None, **opts):
        return exchange(port, context, method, path, token, body, **opts)

    def read_blob(h):
        return compose("exec", "-T", core, "cat", VOLUME + "/" + h)

    def put_blob(h, data):
        check(re.fullmatch("[0-9a-f]{64}", h), "fixture digest")
        pipe(
            ["exec", "-T", core, "sh", "-c", 'cat > "$1"', "sh", VOLUME + "/" + h], data
        )

    for b in FIXTURE["publisherBindings"]:
        key = f"decode('{b['key']}','base64')"
        sql(
            f"INSERT INTO registry_keys(public_key) VALUES ({key}) ON CONFLICT DO NOTHING;"
            f"INSERT INTO registry_publishers(plugin_id,publisher_id,public_key) VALUES ('{b['pluginId']}','{users[actors[b['actor']]]}',{key})"
        )
    seed = VECTORS["declarative"]["request"]
    plugin, ver, h = (
        seed["package"]["manifest"]["pluginId"],
        seed["package"]["manifest"]["version"],
        seed["packageHash"],
    )
    for case in json.loads(
        subprocess.check_output(["node", str(HERE / "registry_sign.mjs")])
    ):
        req = case["request"]
        error(
            call("POST", POST, tokens[case["actor"]], req),
            400,
            "VALIDATION_FAILED",
            req["requestId"],
        )
    for malformed in (
        b"\xff{}",
        b"\xef\xbb\xbf{}",
        b'{"k":1,"\\u006b":2}',
        b'{"s":"\\ud800"}',
        b" " * 8388609,
    ):
        status, response = call("POST", POST, tokens[0], malformed)
        check(
            status == 400
            and str(uuid.UUID(response["requestId"])) == response["requestId"],
            "malformed JSON",
        )
    error(
        call("POST", POST, tokens[0], seed, headers={"Cookie": "registry=invalid"}),
        400,
        "VALIDATION_FAILED",
        seed["requestId"],
    )

    writes = False

    def committed():
        for _ in range(100):
            if sql("SELECT count(*) FROM registry_receipts") == "1":
                return
            time.sleep(0.05)
        raise AssertionError("unread TLS response lacked committed receipt")

    codes = {
        401: "AUTH_REQUIRED",
        403: "AUTHORIZATION_DENIED",
        409: "REGISTRY_CONFLICT",
        503: "REGISTRY_WRITES_DISABLED",
    }
    for step in FIXTURE["registrationSequence"]:
        vector = VECTORS[step["package"]]
        req = dict(vector["request"])
        req["requestId"] = step.get("requestId", req["requestId"])
        rid = req["requestId"]
        requested_writes = not step.get("disableWrites", False)
        if requested_writes != writes:
            change_core(requested_writes)
            writes = requested_writes
        token = None if step["actor"] is None else tokens[actors[step["actor"]]]
        key = req["package"]["manifest"]["signerKey"]
        if step.get("revoked"):
            sql(
                f"UPDATE registry_keys SET revoked=true WHERE public_key=decode('{key}','base64')"
            )
        fault = step.get("failure")
        if fault == "volume":
            change_core(writes, readonly=True)
            reply = call("POST", POST, token, req)
            change_core(writes)
        elif fault == "metadata":
            sql("""CREATE FUNCTION reg_test_abort() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'test deferred commit failure'; END $$;
                CREATE CONSTRAINT TRIGGER reg_test_abort AFTER INSERT ON registry_receipts
                DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION reg_test_abort()""")
            try:
                reply = call("POST", POST, token, req)
            finally:
                sql(
                    "DROP TRIGGER reg_test_abort ON registry_receipts; DROP FUNCTION reg_test_abort()"
                )
            check(hashlib.sha256(read_blob(h)).hexdigest() == h, "orphan content")
            denied_path = read_path(conv, plugin, ver, rid, "PREVIEW")
            error(call("GET", denied_path, tokens[0]), 403, "AUTHORIZATION_DENIED", rid)
        elif fault == "lost-response":
            reply = call("POST", POST, token, req, abandon=committed)
        else:
            reply = call("POST", POST, token, req)
        if step.get("revoked"):
            sql(
                f"UPDATE registry_keys SET revoked=false WHERE public_key=decode('{key}','base64')"
            )
        status = step["expect"]["status"]
        if fault in ("volume", "metadata"):
            check(reply == (500, b"Internal Server Error"), step["name"])
        elif fault != "lost-response":
            if status == 201:
                check(
                    reply == (201, dict(vector["receipt"], requestId=rid)), step["name"]
                )
            else:
                error(reply, status, codes[status], rid)
        counts = [
            int(n)
            for n in sql(
                "SELECT (SELECT count(*) FROM plugin_artifacts)||','||(SELECT count(*) FROM registry_receipts)"
            ).split(",")
        ]
        files = compose("exec", "-T", core, "ls", "-1", VOLUME).splitlines()
        check(
            counts + [len(files)] == step["expect"]["counts"],
            step["name"] + " durable counts",
        )
    new = dict(seed, requestId=str(uuid.uuid4()))
    before = int(sql("SELECT count(*) FROM registry_receipts"))
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(
            pool.map(lambda _: call("POST", POST, tokens[0], new), range(4))
        )
    check(
        responses
        == [(201, dict(VECTORS["declarative"]["receipt"], requestId=new["requestId"]))]
        * 4
        and int(sql("SELECT count(*) FROM registry_receipts")) == before + 1,
        "concurrent registration",
    )

    rid = str(uuid.uuid4())
    path, query = read_path(conv, plugin, ver, rid, "PUBLIC").split("?")
    for invalid_query in ("unexpected=1&" + query, query + "&unexpected=1",
                          "purpose=TEST&" + query, query + "&expectedHash="):
        error(call("GET", path + "?" + invalid_query), 400, "VALIDATION_FAILED", rid)
    second = str(uuid.uuid4())
    for invalid_query in (query + "&requestId=" + second, query + "&requestId=" + rid,
                          query.replace(rid, "invalid")):
        status, obj = call("GET", path + "?" + invalid_query)
        fresh = obj["requestId"]
        check(str(uuid.UUID(fresh)) == fresh and fresh not in (rid, second), "fresh request ID")
        error((status, obj), 400, "VALIDATION_FAILED", fresh)
    good = read_blob(h)
    signer = f"public_key=decode('{seed['package']['manifest']['signerKey']}','base64')"
    user, reviewer, other = users
    row = f"plugin_id='{plugin}' AND version='{ver}'"

    def provision():
        sql(f"""INSERT INTO registry_preview_spaces VALUES ('{conv}','{user}') ON CONFLICT(conversation_id) DO UPDATE SET owner_id=excluded.owner_id;
            INSERT INTO registry_version_access VALUES ('{plugin}','{ver}','{user}','{reviewer}')
            ON CONFLICT(plugin_id,version) DO UPDATE SET publisher_id=excluded.publisher_id,approved_by=excluded.approved_by;
            INSERT INTO registry_grants SELECT '{user}','{conv}','{plugin}','{ver}',p,true,p='TEST',p='TEST'
            FROM unnest(ARRAY['PREVIEW','TEST','PUBLIC']) p ON CONFLICT(actor_id,conversation_id,plugin_id,version,purpose)
            DO UPDATE SET granted=true,invited=excluded.invited,consented=excluded.consented""")

    for case in FIXTURE["fetch"]:
        purpose, change, expected = case["purpose"], case["change"], case["expected"]
        provision()
        target, version, space, token, expect = plugin, ver, conv, tokens[0], None
        grant = f"{row} AND purpose='{purpose}' AND actor_id='{user}'"
        unbind = f"plugin_id='{plugin}' AND publisher_id='{user}' AND {signer}"
        updates = {
            "missing-grant": f"DELETE FROM registry_grants WHERE {grant}",
            "missing-preview-space": f"DELETE FROM registry_preview_spaces WHERE conversation_id='{conv}'",
            "other-owner": f"UPDATE registry_preview_spaces SET owner_id='{reviewer}' WHERE conversation_id='{conv}'",
            "invitation-ended": f"UPDATE registry_grants SET invited=false WHERE {grant}",
            "withdrew-consent": f"UPDATE registry_grants SET consented=false WHERE {grant}",
            "not-approved": f"UPDATE registry_version_access SET approved_by=NULL WHERE {row}",
            "revoked-grant": f"UPDATE registry_grants SET granted=false WHERE {grant}",
            "revoked-key": f"UPDATE registry_keys SET revoked=true WHERE {signer}",
            "inactive-binding": f"UPDATE registry_publishers SET active=false WHERE {unbind}",
            "left-space": f"UPDATE conversation_members SET left_at=now() WHERE conversation_id='{conv}' AND user_id='{user}'",
        }
        if change in updates:
            sql(updates[change])
        elif change == "missing-session":
            token = None
        elif change == "other-publisher":
            # Different member has their own grant and trusted preview space, but did not publish.
            token = tokens[1]
            sql(
                f"UPDATE registry_preview_spaces SET owner_id='{reviewer}' WHERE conversation_id='{conv}';"
                f"INSERT INTO registry_grants VALUES ('{reviewer}','{conv}','{plugin}','{ver}','PREVIEW',true,false,false)"
            )
        elif change == "self-reviewed":
            # DB forbids a reviewer equal to the declared publisher. A mismatched
            # operating publisher must not qualify when the reviewer is the real publisher.
            sql(
                f"UPDATE registry_version_access SET publisher_id='{reviewer}',approved_by='{user}' WHERE {row}"
            )
        elif change == "missing-key":
            # Registry FK disallows removing a referenced signing key.
            check(
                sql(f"SELECT count(*) FROM registry_keys WHERE {signer}") == "1",
                "key provenance",
            )
            sql(f"UPDATE registry_publishers SET active=false WHERE {unbind}")
        elif change == "absent":
            version = "absent"
        elif change == "different-space":
            space = str(uuid.uuid4())
        elif change == "different-hash":
            expect = "0" * 64
        elif change in ("missing-blob", "unauthorized-and-damaged"):
            compose("exec", "-T", core, "rm", VOLUME + "/" + h)
            if change == "unauthorized-and-damaged":
                sql(f"UPDATE registry_grants SET granted=false WHERE {grant}")
        elif change == "damaged-blob":
            put_blob(h, b"corrupt")
        elif change != "none":
            raise AssertionError(change)
        reply = call(
            "GET", read_path(space, target, version, rid, purpose, expect), token
        )
        if expected == 200:
            check(
                reply
                == (
                    200,
                    {"requestId": rid, "packageHash": h, "package": seed["package"]},
                ),
                change,
            )
        else:
            error(
                reply,
                expected,
                "REGISTRY_CONTENT_DAMAGED" if expected == 500 else codes[expected],
                rid,
            )
        if change in ("missing-blob", "damaged-blob"):
            error(
                call("POST", POST, tokens[0], seed),
                500,
                "REGISTRY_CONTENT_DAMAGED",
                seed["requestId"],
            )
        if change in ("missing-blob", "damaged-blob", "unauthorized-and-damaged"):
            put_blob(h, good)
        if change == "revoked-key":
            sql(f"UPDATE registry_keys SET revoked=false WHERE {signer}")
        if change in ("inactive-binding", "missing-key"):
            sql(f"UPDATE registry_publishers SET active=true WHERE {unbind}")
        if change == "left-space":
            sql(
                f"UPDATE conversation_members SET left_at=NULL WHERE conversation_id='{conv}' AND user_id='{user}'"
            )
    provision()
    fetch = read_path(conv, plugin, ver, rid, "PUBLIC")
    entry = VOLUME + "/" + h
    compose("exec", "-T", core, "rm", entry)
    compose("exec", "-T", core, "mkdir", entry)
    error(call("GET", fetch, tokens[0]), 500, "REGISTRY_CONTENT_DAMAGED", rid)
    error(call("GET", fetch, tokens[1]), 403, "AUTHORIZATION_DENIED", rid)
    compose("exec", "-T", core, "rmdir", entry)
    put_blob(h, good)
    # A missing configured volume supplies no evidence about any individual reference.
    change_core(False, volume=VOLUME + "/unavailable")
    check(call("GET", fetch, tokens[0]) == (500, b"Internal Server Error"),
          "unavailable registry volume must retain its internal failure")
    change_core(False)
    print(f"PASS Registry {profile} TLS directory damage, grant denial and unavailable volume", flush=True)
    for old in legacy_versions():
        if profile == "java":
            old["packageHash"] = old["packageHash"].upper()
        install_legacy(sql, put_blob, user, reviewer, conv, old)
        legacy_path = read_path(conv, old["pluginId"], old["version"], rid, "PUBLIC")
        check(call("GET", legacy_path, tokens[0]) == (200, dict(old, requestId=rid)),
              "legacy bytes for " + old["version"])
        error(call("GET", legacy_path, tokens[1]), 403, "AUTHORIZATION_DENIED", rid)
    if profile == "java":
        # Tomcat rejects encoded separators outside the GET version segment.
        for character, separator in (("/", "%2f"), ("\\", "%5c")):
            version_path = read_path(conv, plugin, "year" + character + "part", rid, "PUBLIC")
            for method, target in (("POST", version_path), ("GET", "/v1/users" + separator + "me"),
                                   ("GET", version_path.replace(conv, conv + separator + "other")),
                                   ("GET", version_path.replace(plugin, plugin + separator + "other"))):
                connection = http.client.HTTPSConnection("localhost", port, context=context, timeout=20)
                try:
                    connection.request(method, target)
                    with connection.getresponse() as response:
                        check(response.status == 400, "encoded separator route boundary")
                        response.read()
                finally:
                    connection.close()
    check(
        call("POST", POST, tokens[0], seed) == (201, VECTORS["declarative"]["receipt"]),
        "stopped-writes replay",
    )
    print(
        f"PASS Registry {profile}: signed validation, registration, authorization, durability and v1/v2",
        flush=True,
    )
    exercise_surface(profile, call, sql, users, tokens, conv, read_blob, change_core)


def snapshot(destination, compose, conversation, username):
    # Writes have been stopped. Content is create-only and rollback retains references.
    destination.mkdir(exist_ok=True)
    (destination / "registry.dump").write_bytes(
        compose("exec", "-T", "postgres", "pg_dump", "-U", "im", "-Fc", "im")
    )
    (destination / "volume.tar").write_bytes(
        compose("exec", "-T", "core-go", "tar", "-C", VOLUME, "-cf", "-", ".")
    )
    (destination / "reader.json").write_text(
        json.dumps([conversation, username]), encoding="utf-8"
    )


def recover(
    snapshot_dir,
    temp,
    command,
    docker,
    compose,
    config,
    call,
    port,
    context,
    login_input,
    password,
    wait_core,
    wait_gateway,
):
    import copy

    conv, username = json.loads(
        (snapshot_dir / "reader.json").read_text(encoding="utf-8")
    )
    restored = temp / "restored-volume"
    restored.mkdir()
    database = "im_registry_recovered"
    compose("exec", "-T", "postgres", "createdb", "-U", "im", database)
    docker(
        command
        + [
            "exec",
            "-T",
            "postgres",
            "pg_restore",
            "-U",
            "im",
            "--exit-on-error",
            "-d",
            database,
        ],
        data=(snapshot_dir / "registry.dump").read_bytes(),
    )
    mount = restored.as_posix() + ":" + VOLUME
    owner = ["--user", f"{os.getuid()}:{os.getgid()}"] if os.name == "posix" else []
    docker(
        command
        + [
            "run",
            "--rm",
            "--no-deps",
            "-T",
            *owner,
            "-v",
            mount,
            "--entrypoint",
            "sh",
            "core-java",
            "-c",
            'tar -oxf - -C "$1"',
            "sh",
            VOLUME,
        ],
        data=(snapshot_dir / "volume.tar").read_bytes(),
    )
    cfg = config / "config.json"
    values = json.loads(cfg.read_text(encoding="utf-8"))
    values["postgresDatabase"] = database
    cfg.write_text(json.dumps(values), encoding="utf-8")
    override = temp / "restore.json"
    override.write_text(
        json.dumps(
            {
                "services": {
                    "core-java": {
                        "volumes": [mount],
                        "environment": {"IM_REGISTRY_WRITES": "false", "IM_REGISTRY_21_WRITES": "false"},
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    docker(
        command
        + [
            "-f",
            str(override),
            "up",
            "-d",
            "--no-deps",
            "--force-recreate",
            "core-java",
            "gateway-java",
        ]
    )
    wait_core()
    wait_gateway()
    # PostgreSQL emits these legacy labels as literal UTF-8 inside its JSON rows.
    raw_versions = compose("exec", "-T", "postgres", "psql", "-XAt", "-U", "im", "-d", database,
                           "-v", "ON_ERROR_STOP=1", "-c",
                           "SELECT to_json(version) FROM plugin_artifacts "
                           "WHERE strpos(version,chr(8232))>0 OR strpos(version,chr(133))>0")
    check(sorted(raw_versions.splitlines()) ==
          sorted(s.encode() for s in ('"2025\u2028spring"', '"2025\u0085fall"')),
          "restored literal Unicode version bytes in PostgreSQL")
    login = dict(copy.deepcopy(login_input), username=username, password=password)
    _, session = call("POST", "/v1/auth/login", login)
    token = session["tokens"]["accessToken"]
    seed = VECTORS["declarative"]["request"]
    rid = str(uuid.uuid4())
    plugin, version = (
        seed["package"]["manifest"]["pluginId"],
        seed["package"]["manifest"]["version"],
    )
    path = read_path(conv, plugin, version, rid, "PUBLIC")
    check(
        exchange(port, context, "GET", path, token)
        == (
            200,
            dict(
                requestId=rid, packageHash=seed["packageHash"], package=seed["package"]
            ),
        ),
        "restored 2.0",
    )
    declarative = SURFACE["positive"][0]
    signed = declarative["request"]
    check(exchange(port, context, "POST", POST, token, signed) == (201, declarative["receipt"]),
          "restored 2.1 receipt")
    fresh21 = dict(signed, requestId=str(uuid.uuid4()))
    error(exchange(port, context, "POST", POST, token, fresh21), 503, "REGISTRY_WRITES_DISABLED", fresh21["requestId"])
    custom = next(v for v in SURFACE["positive"] if v["name"] == "custom")
    public_read(lambda *args: exchange(port, context, *args), conv, token, custom["request"])
    for old in legacy_versions():
        legacy_path = read_path(conv, old["pluginId"], old["version"], rid, "PUBLIC")
        check(exchange(port, context, "GET", legacy_path, token) == (200, dict(old, requestId=rid)),
              "restored 1.0 " + old["version"])
    check(
        exchange(port, context, "POST", POST, token, seed)
        == (201, VECTORS["declarative"]["receipt"]),
        "restored receipt",
    )
    fresh = dict(seed, requestId=str(uuid.uuid4()))
    error(
        exchange(port, context, "POST", POST, token, fresh),
        503,
        "REGISTRY_WRITES_DISABLED",
        fresh["requestId"],
    )
    verify = command + [
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-v",
        mount + ":ro",
        "-e",
        "PGDATABASE=" + database,
        "migrate",
        "python",
        "verify_registry_volume.py",
        VOLUME,
    ]
    manifests = [VECTORS[name]["request"]["package"]["manifest"]
                 for name in ("declarative", "rotated", "business", "custom")]
    manifests.extend(v["request"]["package"]["manifest"] for v in SURFACE["positive"])
    manifests.append(surface_controls()["fresh20"]["package"]["manifest"])
    inventory = {(m["pluginId"], m["version"]): "ok" for m in manifests + list(legacy_versions())}

    def check_inventory(label, exit_code):
        raw = docker(verify, expected=exit_code)
        (snapshot_dir / f"verified-{label}.jsonl").write_bytes(raw)
        rows = [json.loads(line) for line in raw.splitlines()]
        check(len(rows) == len(inventory) and
              {(r["pluginId"], r["version"]): r["result"] for r in rows} == inventory,
              "restored reference inventory " + label)
        return rows

    check_inventory("intact", 0)
    # Mutate only the isolated backup replica; leave the live volume and dump intact.
    entry = restored / seed["packageHash"]
    entry.unlink()
    entry.mkdir()
    inventory[plugin, version] = "damaged"
    rows = check_inventory("directory", 1)
    bad = next(i for i, row in enumerate(rows) if row["result"] == "damaged")
    check(any(row["result"] == "ok" for row in rows[bad + 1:]), "healthy reference after directory")
    print("PASS restored directory reported as damaged and subsequent healthy references verified", flush=True)
    entry.rmdir()
    rotated_hash = VECTORS["rotated"]["request"]["packageHash"]
    docker(
        command
        + [
            "exec",
            "-T",
            "core-java",
            "sh",
            "-c",
            'cat > "$1"',
            "sh",
            VOLUME + "/" + rotated_hash,
        ],
        data=b"damaged",
    )
    inventory[plugin, version] = "missing"
    rotated = VECTORS["rotated"]["request"]["package"]["manifest"]
    inventory[rotated["pluginId"], rotated["version"]] = "damaged"
    check_inventory("damaged", 1)
    error(
        exchange(port, context, "GET", path, token),
        500,
        "REGISTRY_CONTENT_DAMAGED",
        rid,
    )
    check(
        exchange(port, context, "GET", legacy_path, token)
        == (200, dict(old, requestId=rid)),
        "intact legacy after damage",
    )
    print(
        f"PASS restored Go PostgreSQL and A01 backup into Java, verified {len(inventory)} versions and two independent faults",
        flush=True,
    )
