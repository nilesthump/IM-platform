"""Load binding and isolated file delivery through the actual profile TLS sites."""

import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
import os
import re
import secrets
import socket
import subprocess
import time

from presentation_tls import PERMISSION, create_group, grants, request_id, snapshot, update
from registry_tls import HERE, POST, SURFACE, VOLUME, check, error, public_read

ROOT = HERE.parents[1]
CONTRACT = json.loads((ROOT / "contracts/http/render.openapi.json").read_text(encoding="utf-8"))
FRAME = CONTRACT["x-render-binding"]["frame"]
ENTRY, CSS, BMP = "ui/render.bundle.js", "ui/render.css", "ui/assets/icon.bmp"
SCRIPT = {"Sec-Fetch-Dest": "script", "Sec-Fetch-Mode": "no-cors"}
NAV = {"Sec-Fetch-Dest": "iframe", "Sec-Fetch-Mode": "navigate"}


def install(call, sql, users, tokens, change_core):
    """Register a new version through HTTPS and grant only the owner access in a new group."""
    req = json.loads(subprocess.check_output(["node", str(HERE / "registry_sign.mjs"), "renderer"]))
    expected = next(v["receipt"] for v in SURFACE["positive"] if v["name"] == "custom")
    manifest = req["package"]["manifest"]
    plugin, version = manifest["pluginId"], manifest["version"]
    entry = next(f["sha256"] for f in req["package"]["files"] if f["path"] == ENTRY)
    receipt = dict(expected, requestId=req["requestId"], packageHash=req["packageHash"],
                   version=version, rendererHash=entry)
    change_core(False, writes21=True)
    check(call("POST", POST, tokens[1], req) == (201, receipt), "classic surface registration")
    change_core(False)
    group = create_group(call, tokens[0], users[1])
    sql(f"""INSERT INTO registry_version_access VALUES ('{plugin}','{version}','{users[1]}','{users[2]}');
            INSERT INTO registry_grants VALUES ('{users[0]}','{group}','{plugin}','{version}','PUBLIC',true,false,false);
            INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status,grants)
            VALUES ('{group}','{plugin}','{version}','ENABLED','{grants(version)}')""")
    target = {"pluginId": plugin, "version": version}
    put = update(0, target)
    path = f"/v1/groups/{group}/presentation"
    check(call("PUT", path, tokens[0], put) ==
          (200, {"requestId": put["requestId"], "conversationId": group, "revision": 1}), "select renderer")
    view = {**target, "purpose": "PUBLIC", "packageHash": req["packageHash"], "permissions": [PERMISSION]}
    snapshot(call, group, tokens[0], 1, view)
    public_read(call, group, tokens[0], req)
    return group, view, req


def request(port, context, path, headers, *, site="render.localhost", method="GET", body=None):
    # Resolve both local sites to the test listener without changing SNI or certificate checks.
    with socket.create_connection(("127.0.0.1", port), timeout=15) as raw:
        with context.wrap_socket(raw, server_hostname=site) as tls:
            conn = http.client.HTTPConnection(site, port)
            conn.sock = tls
            conn.request(method, path, headers=headers, body=body)
            with conn.getresponse() as response:
                data = response.read()
                check(response.getheader("Cache-Control") == "no-store" and
                      response.getheader("Access-Control-Allow-Origin") is None and
                      response.getheader("Location") is None, "cache, CORS or redirect")
                if response.status == 200:
                    check(response.getheader("X-Content-Type-Options") == "nosniff" and
                          response.getheader("Referrer-Policy") == "no-referrer", "file isolation headers")
                elif site == "render.localhost" or response.status == 204:
                    check(not data, "renderer rejection or release disclosed content")
                if not (response.status == 200 and path.startswith("/boot/")):
                    check("Set-Cookie" not in response.headers, "unexpected cookie")
                return response.status, response.headers, data


def exercise_outages(profile, port, context, compose):
    """Run last. Stop only this temporary project's upstream services before cleanup."""
    fixture = json.loads((ROOT / "contracts/fixtures/registry/render.json").read_text(encoding="utf-8"))
    group, message, rid = request_id(), request_id(), request_id()
    load, proof, bearer, digest = (secrets.token_hex(32) for _ in range(4))
    markers = (group, message, rid, load, proof, bearer, digest)
    payload = dict(fixture["bind"], loadId=load, requestId=rid, rendererHash=digest)
    loads = f"/v1/groups/{group}/presentation/loads"
    history = f"/v1/conversations/{group}/messages/{message}/plugin-history?requestId={rid}"
    auth = {"Authorization": "Bearer " + bearer}
    files = {**SCRIPT, "Cookie": "__Secure-im-render=" + proof}
    for role in ("core", "gateway"):
        compose("stop", role + "-" + profile)
        for method, path, headers, body in (
            ("GET", "/frame", NAV, None),
            ("GET", f"/boot/{load}.js", SCRIPT, None),
            ("GET", f"/r/{load}/{digest}", files, None),
            ("GET", history, auth, None),
            ("POST", loads, {**auth, "Content-Type": "application/json"}, json.dumps(payload).encode()),
            ("DELETE", f"{loads}/{load}?requestId={rid}", auth, None),
        ):
            site = "localhost" if path.startswith("/v1/") else "render.localhost"
            status, response, raw = request(port, context, path, headers, site=site, method=method, body=body)
            check(all(s not in str(response) for s in markers), "outage leaked request data in headers")
            check(status == 502 and not raw, f"{role} unavailable, expected empty 502, got {status}")
        logs = compose("logs", "--no-color", "tls-" + profile, "gateway-" + profile)
        check(all(s.encode() not in logs for s in markers), "outage leaked request data")
        print(f"PASS {profile} TLS six uncached, empty failures with {role} stopped", flush=True)


def release(port, context, loads, token, load_id):
    path = loads + "/" + load_id + "?requestId=" + request_id()
    status, _, _ = request(port, context, path, {"Authorization": "Bearer " + token},
                           site="localhost", method="DELETE")
    check(status == 204, f"release returned {status}")


def exercise(profile, port, context, call, sql, users, tokens, compose, pipe, change_core, desktop):
    group, view, req = install(call, sql, users, tokens, change_core)
    package = req["package"]
    digest = {f["path"]: f["sha256"] for f in package["files"]}
    files = {p["path"]: base64.b64decode(p["base64"], validate=True) for p in package["payloads"]}
    check({p: hashlib.sha256(b).hexdigest() for p, b in files.items()} == digest, "fixture integrity")
    path = f"/v1/groups/{group}/presentation"
    loads = path + "/loads"
    owner = tokens[0]
    parent = os.getenv("IM_RENDER_PARENT", f"https://localhost:{port}")
    boot = (ROOT / "clients/web/src/plugin/bootstrap.ts").read_bytes()
    ids, proofs = set(), set()

    def send(target, headers, **opts):
        return request(port, context, target, headers, **opts)

    def reject(target, headers=SCRIPT, **opts):
        status, _, _ = send(target, headers, **opts)
        check(status == 403, f"expected renderer denial, received {status}")

    def frame():
        status, h, data = send("/frame", NAV)
        check(status == 200 and h.get_content_type() == "text/html", f"frame returned {status}")
        policies = [s.strip() for c in h.get_all("Content-Security-Policy") for s in c.split(",")]
        check(sorted(policies) == sorted([FRAME["signedCsp"],
              FRAME["additionalCsp"].replace("https://api.example.invalid", parent)]), "frame policies")
        match = re.fullmatch('<!doctype html><meta charset="utf-8"><main id="view"></main>'
                             '<script src="/boot/([a-f0-9]{64})[.]js" data-parent="' +
                             re.escape(parent) + '"></script>', data.decode())
        check(match and match[1] not in ids, "frame identity or template")
        ids.add(match[1])
        return match[1]

    def bootstrap(load):
        url = f"/boot/{load}.js"
        status, h, data = send(url, SCRIPT)
        check(status == 200 and h.get_content_type() == "text/javascript" and data == boot, "bootstrap")
        cookies = h.get_all("Set-Cookie")
        match = re.fullmatch("(__Secure-im-render=[a-f0-9]{64}); Secure; HttpOnly; SameSite=None; "
                             f"Partitioned; Path=/r/{load}/", cookies[0])
        check(len(cookies) == 1 and match and match[1] not in proofs and load not in match[1], "proof")
        proofs.add(match[1])
        return match[1]

    def body(load):
        return {"requestId": request_id(), "loadId": load, "presentation": view,
                "revision": 1, "rendererHash": digest[ENTRY]}

    def bind(load):
        data = body(load)
        check(call("POST", loads, owner, data) ==
              (200, {"requestId": data["requestId"], "loadId": load}), "bind correlation")

    def opened():
        load = frame()
        cookie = bootstrap(load)
        bind(load)
        return load, cookie

    def read(pair, asset=ENTRY, dest="script"):
        load, cookie = pair
        status, h, data = send(f"/r/{load}/{digest[asset]}", {**SCRIPT, "Sec-Fetch-Dest": dest, "Cookie": cookie})
        if status == 200:
            check(data == files[asset] and h.get_content_type() == CONTRACT["x-render-binding"]["files"][dest],
                  "changed signed bytes or MIME")
        return status

    def deny_bind(data, token=owner):
        denied = {"code": "AUTHORIZATION_DENIED", "message": "Conversation access is denied."}
        check(call("POST", loads, token, data) == (403, {"requestId": data["requestId"], "error": denied}),
              "inconsistent or disclosing surface denial")

    expiry = opened()
    expires = time.monotonic() + CONTRACT["x-render-binding"]["lifetimeSeconds"]
    for url in ("/v1/groups", loads, "/__infra/health", "/frame?", "/%66rame", "/a/../frame", "//frame"):
        reject(url, NAV)
    for headers in ({}, SCRIPT, {**NAV, "Cookie": "extra=1"}, {**NAV, "Authorization": "Bearer invalid"}):
        reject("/frame", headers)
    reject("/frame", {**NAV, "X-IM-Render-Site": "1"}, site="localhost")
    reject("/frame", NAV, method="HEAD")
    reject("/frame", NAV, body=b"x")
    pending = frame()
    deny_bind(body(pending))
    pending = frame()
    bootstrap(pending)
    release(port, context, loads, owner, pending)
    deny_bind(body(pending))

    for edit in ({"revision": 2}, {"rendererHash": "f"*64},
                 {"presentation": dict(view, purpose="TEST")},
                 {"presentation": dict(view, packageHash="0"*64)}):
        load = frame()
        bootstrap(load)
        deny_bind({**body(load), **edit})
    for token in tokens[1:]:
        load = frame()
        bootstrap(load)
        deny_bind(body(load), token)
    load = frame()
    bootstrap(load)
    data = body(load)
    rid = data["requestId"]
    error(call("POST", loads, None, data), 401, "AUTH_REQUIRED", rid)
    error(call("POST", loads, desktop, data), 401, "AUTH_CLIENT_TYPE_MISMATCH", rid)
    for payload in (dict(data, loadId=load+"\n"), dict(data, unknown=1), dict(data, revision=True),
                    b'{"revision":1,"revision":2}', b"\xff", b"x"*16385):
        code, obj = call("POST", loads, owner, payload)
        check(code == 400 and obj["error"]["code"] == "VALIDATION_FAILED", "strict bind parsing")
    error(call("POST", loads, owner, data, headers={"Cookie": "foreign=1"}), 400, "VALIDATION_FAILED", rid)
    error(call("POST", loads+"?x", owner, data), 400, "VALIDATION_FAILED", rid)
    error(call("POST", loads, owner, data, headers={"Cookie": "extra=1", "Connection": "Cookie"}),
          400, "VALIDATION_FAILED", rid)
    error(call("POST", loads+"?", owner, data), 400, "VALIDATION_FAILED", rid)
    for method, endpoint, payload in (("POST", loads, data), ("DELETE", loads+"/"+load+"?requestId="+rid, None)):
        error(call(method, endpoint, owner, payload, headers={"Range": "bytes=0-1"}), 400, "VALIDATION_FAILED", rid)
    error(call("POST", loads.replace(group, "bad"), owner, data), 400, "VALIDATION_FAILED", rid)
    for invalid in ("bad", "F"*64):
        error(call("DELETE", loads+"/"+invalid+"?requestId="+rid, owner), 400, "VALIDATION_FAILED", rid)
    status, _, raw = request(port, context, loads+"/"+load+"?requestId="+rid,
                             {"Content-Type": "application/x-www-form-urlencoded", "Authorization": "Bearer "+owner},
                             method="DELETE", site="localhost", body=b"arg=1")
    error((status, json.loads(raw)), 400, "VALIDATION_FAILED", rid)
    for suffix in ("", "?requestId="+rid+"&requestId="+rid):
        status, obj = call("DELETE", loads+"/"+load+suffix, owner)
        check(status == 400 and obj["error"]["code"] == "VALIDATION_FAILED", "release query")

    load = frame()
    cookie = bootstrap(load)
    pair = load, cookie
    reject(f"/boot/{load}.js")
    check(read(pair) == 403, "unbound file")
    # A rejected application target must neither bind nor retire this live load.
    data = body(load)
    for method in ("POST", "DELETE"):
        target = loads if method == "POST" else loads + "/" + load
        query = "" if method == "POST" else "?requestId=" + data["requestId"]
        payload = json.dumps(data).encode() if method == "POST" else None
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + owner}
        aliases = ["/." + target, target.replace("/v1/", "/v1/./"), "/%2e" + target,
                   target.replace("/presentation", "//presentation"), target + "/",
                   target.replace("/loads", "/./loads"), target.replace("/loads", "/a/../loads"),
                   target.replace("/loads", "/%6coads"), target.replace("/loads", "%2Floads")]
        if method == "DELETE":
            aliases += [loads + "//" + load, loads + "/%2e/" + load, loads + "/" + load + "/.."]
        for n, alias in enumerate(aliases):
            status, response, raw = send(alias + query, headers, site="localhost", method=method, body=payload)
            check(status == 400 and not raw and load not in str(response), f"{method} alias {n} returned {status}")
        reject(target + query, {}, method=method, body=payload)
        if method == "POST":
            bind(load)
    deny_bind(body(load))
    release(port, context, loads, tokens[1], load)
    url = f"/r/{load}/{digest[ENTRY]}"
    valid = {**SCRIPT, "Cookie": cookie}
    for headers in (SCRIPT, {**valid, "Cookie": expiry[1]}, {**valid, "Cookie": cookie+"; "+cookie},
                    {**valid, "Cookie": cookie+"; x=1"}, {**valid, "Authorization": "Bearer invalid"},
                    {**valid, "Range": "bytes=0-3"}, {**valid, "Sec-Fetch-Mode": "cors"},
                    {**valid, "Sec-Fetch-Dest": "style"}):
        reject(url, headers)
    for alias in (url+"?", url+"?x", url.replace("/r/", "/%72/"), url.replace(load, load.upper()),
                  url.replace(load, expiry[0]), url.replace(digest[ENTRY], "0"*64)):
        reject(alias, valid)
    reject(url, {**valid, "X-IM-Render-Site": "1"}, site="localhost")
    check(read(pair, "ui/assets/title.txt") == 403, "literal exposed")
    with ThreadPoolExecutor(max_workers=4) as pool:
        check(sorted(pool.map(read, [pair]*4)) == [200, 403, 403, 403], "entry consumption")
    for asset, dest in ((CSS, "style"), (BMP, "image")):
        check([read(pair, asset, dest) for _ in range(2)] == [200, 403], "resource replay")
    pair = opened()
    for _ in range(2):
        release(port, context, loads, owner, pair[0])
    check(read(pair) == 403, "release failed")
    deny_bind(body(pair[0]))

    # Recheck live authorities independently of the presentation revision. A retired
    # record must stay dead even if its original authority subsequently returns.
    scope = f"conversation_id='{group}'"
    session = f"user_id='{users[0]}' AND client_type='WEB'"
    key = f"plugin_id='{view['pluginId']}' AND publisher_id='{users[1]}' AND public_key=decode('{package['manifest']['signerKey']}','base64')"
    for table, where, change, restore in (
        ("registry_grants", scope, "granted=false", "granted=true"),
        ("plugin_instances", scope, "status='DISABLED'", "status='ENABLED'"),
        ("plugin_instances", scope, f"grants='{grants(view['version'], permissions=[])}'",
         f"grants='{grants(view['version'])}'"),
        ("conversation_members", scope+f" AND user_id='{users[0]}'", "left_at=now()", "left_at=NULL"),
        ("registry_publishers", key, "active=false", "active=true"),
        ("sessions", session, "session_epoch=session_epoch+1", "session_epoch=session_epoch-1"),
    ):
        pair = opened()
        sql(f"UPDATE {table} SET {change} WHERE {where}")
        try:
            check(read(pair) == 403, "authority change " + table)
        finally:
            sql(f"UPDATE {table} SET {restore} WHERE {where}")
        check(read(pair, CSS, "style") == 403, "retired load revived " + table)

    pair = opened()
    pending = frame()
    bootstrap(pending)
    core = "core-" + profile
    content = VOLUME + "/" + req["packageHash"]
    original = compose("exec", "-T", core, "cat", content)
    check(hashlib.sha256(original).hexdigest() == req["packageHash"], "stored package")
    write = ["exec", "-T", core, "sh", "-c", 'cat > "$1"', "sh", content]
    pipe(write, b"damaged")
    try:
        check(read(pair) == 500, "damaged file")
        data = body(pending)
        error(call("POST", loads, owner, data), 500, "REGISTRY_CONTENT_DAMAGED", data["requestId"])
    finally:
        pipe(write, original)

    # Real monotonic expiry, with all other permissions restored.
    time.sleep(max(0, expires - time.monotonic()))
    snapshot(call, group, owner, 1, view)
    check(read(expiry) == 403, "expired load")
    pair = opened()
    check(read(pair) == 200, "control after expiry")
    logs = compose("logs", "--no-color", "tls-"+profile, "gateway-"+profile, core)
    check(all(s.encode() not in logs for s in ids | proofs), "load or proof in logs")
    change_core(False)
    check(read(pair, BMP, "image") == 403, "Core restart")
    pair = opened()
    check(call("PUT", path, owner, update(1, None))[0] == 200, "restore default")
    check(read(pair) == 403, "changed presentation")
    print(f"PASS renderer {profile} TLS two sites, exact CSP and signed bytes, scoped proof, one-use binding, "
          "concurrency, release, live authorization, damage, expiry and restart", flush=True)
