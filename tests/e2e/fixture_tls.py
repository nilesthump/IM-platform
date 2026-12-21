"""Signed cross-platform samples using real Registry, lifecycle, WSS and worker calls."""
import base64
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

from lifecycle_tls import command
from presentation_tls import PERMISSION, create_group, request_id, snapshot, update
from registry_tls import POST, SURFACE, check, error, read_path
from render_tls import ENTRY, NAV, SCRIPT, release, request
from wasm_tls import canonical, compile_guest, request_id as stable_id, send, socket_for

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SAMPLES = ROOT / "plugins/fixtures"
VECTORS = ROOT / "contracts/fixtures"
POLL = json.loads((VECTORS / "group/poll.json").read_text(encoding="utf8"))


def packages():
    """Plain LF inputs, fixed module bytes and no group IDs baked into the signature."""
    templates = {v["name"]: v["request"] for v in SURFACE["positive"]}
    templates["echo"] = templates["business"]
    templates["poll"] = json.loads((VECTORS / "registry/poll-v2.2.json").read_text(encoding="utf8"))["request"]
    mailbox = (SAMPLES / "mailbox.wat").read_text(encoding="utf8")
    requests = {}
    for name in ("declarative", "custom", "echo", "poll"):
        req = requests[name] = copy.deepcopy(templates[name])
        req["requestId"] = stable_id("register-" + name)
        pkg = req["package"]
        m = pkg["manifest"]
        m["pluginId"] = stable_id("fixture-" + name)
        m["version"] = "1.0.0"
        if name != "poll":
            m.update(slots=["conversation_surface"], permissions=[PERMISSION])
        if name == "echo":
            m["capabilities"].append("actions")
            m["permissions"].extend(["event.message.created", "action.send_message"])
        source = SAMPLES / name
        renderer = source / ("view.json" if name == "declarative" else "main.js")
        content = {m["rendererEntry"]: renderer.read_text(encoding="utf8").encode()}
        if name in ("echo", "poll"):
            guest = (source / (name + ".wat")).read_text(encoding="utf8")
            content[m["backendEntry"]] = compile_guest(f"(module\n{mailbox}\n{guest}\n)")
        if name == "custom":
            for item in pkg["payloads"]:
                if item["path"].endswith((".css", ".bmp")):
                    content[item["path"]] = base64.b64decode(item["base64"], validate=True)
        pkg["files"] = [dict(row, sha256=hashlib.sha256(content[row["path"]]).hexdigest())
                        for row in pkg["files"] if row["path"] in content]
        pkg["payloads"] = [{"path": path, "base64": base64.b64encode(content[path]).decode()}
                           for path in sorted(content)]
    # Same backend and changing renderer on upgrade. Referenced old messages
    # must never resolve to this version, even when the module is identical.
    upgrade = requests["upgrade"] = copy.deepcopy(requests["poll"])
    upgrade["requestId"] = stable_id("register-poll-upgrade")
    pkg = upgrade["package"]
    pkg["manifest"]["version"] = "1.0.1"
    script = next(row for row in pkg["payloads"] if row["path"] == ENTRY)
    body = base64.b64decode(script["base64"], validate=True).replace(b"'Poll'", b"'Poll 2'")
    script["base64"] = base64.b64encode(body).decode()
    next(row for row in pkg["files"] if row["path"] == ENTRY)["sha256"] = hashlib.sha256(body).hexdigest()
    raw = subprocess.check_output(["node", str(HERE / "registry_sign.mjs"), "life"],
                                  input=canonical(list(requests.values())), timeout=15)
    samples = dict(zip(requests, json.loads(raw), strict=True))
    # A profile, toolchain or line-ending change cannot silently change the
    # sample used by another host under the same plugin/version identity.
    expected = {
        "declarative": "7ee90013d9504478d83868119620136d7703a7b19d44105f5d2ec9b126b4ddbf",
        "custom": "76716c3cbd4ddbd232d702b0b93d044b184d17fb0918c12dec27eef8eff0295b",
        "echo": "8915f7d440e3e0b7b9b11e6d1d58c46318800f46cfa654af0edd1f8878430e83",
        "poll": "d4bd7d0704f59ed09639ff4520deb5be694f386dbbf8a84594f276d5783500d4",
        "upgrade": "b27634c9b72d35680ec865c63c361cb059473ec76cb4f540463cd00b67626bbd",
    }
    for name, digest in expected.items():
        check(samples[name]["packageHash"] == digest, f"{name} package bytes differ from the shared input")
    return samples


def identity(req):
    m = req["package"]["manifest"]
    return {key: m[key] for key in ("pluginId", "version")}


def renderer_hash(req):
    return next(f["sha256"] for f in req["package"]["files"] if f["role"] == "RENDERER")


def purpose(req):
    return "TEST" if req["package"]["manifest"]["apiVersion"] == "2.2" else "PUBLIC"


def manage(call, group, owner, req, operation, revision, *, permissions=None):
    body = command(req, operation, revision)
    if "target" in body:
        body["target"]["purpose"] = purpose(req)
        if permissions is not None:
            body["target"]["permissions"] = permissions
    reply = call("POST", f"/v1/groups/{group}/plugin-operations", owner, body)
    check(reply == (200, dict(requestId=body["requestId"], operationId=body["requestId"],
                              pluginId=body["pluginId"], conversationId=group, revision=revision + 1,
                              progress="SUCCEEDED")), f"sample {operation} failed: {reply}")


def install(call, sql, group, users, tokens, change_core, *, pure_only=False):
    """Use a new group. The first three users are owner, publisher and independent approver."""
    owner, publisher = tokens[:2]
    samples = packages()
    key = samples["poll"]["package"]["manifest"]["signerKey"]
    sql(f"INSERT INTO registry_keys(public_key) VALUES (decode('{key}','base64')) ON CONFLICT DO NOTHING")
    for name, req in samples.items():
        if name != "upgrade":
            plugin = identity(req)["pluginId"]
            sql(f"""INSERT INTO registry_publishers(plugin_id,publisher_id,public_key)
                VALUES ('{plugin}','{users[1]}',decode('{key}','base64'))""")
    poll = samples["poll"]
    error(call("POST", POST, publisher, poll), 503, "REGISTRY_WRITES_DISABLED", poll["requestId"])
    change_core(False, writes21=True, writes22=True)
    try:
        for name, req in samples.items():
            m = req["package"]["manifest"]
            plugin, version = m["pluginId"], m["version"]
            receipt = dict(identity(req), requestId=req["requestId"], result="VERIFIED",
                           executionType=m["executionType"], packageHash=req["packageHash"],
                           validatorVersion="registry-" + m["apiVersion"] + ".0", rendererHash=renderer_hash(req))
            reply = call("POST", POST, publisher, req)
            check(reply == (201, receipt), f"sample {name} registration: {reply[0]}")
            # Only platform trust and consent records are seeded. Every
            # instance, revision, message and vote goes through its public API.
            sql(f"""INSERT INTO registry_version_access VALUES ('{plugin}','{version}','{users[1]}','{users[2]}');
                INSERT INTO registry_grants
                SELECT user_id,'{group}','{plugin}','{version}','PUBLIC',true,false,false
                FROM conversation_members WHERE conversation_id='{group}' AND left_at IS NULL""")
    finally:
        change_core(False)
    install_instances(call, sql, group, owner, samples, ("declarative", "custom"))
    if not pure_only:
        install_instances(call, sql, group, owner, samples, ("echo", "poll"))
    return samples


def install_instances(call, sql, group, owner, samples, names):
    for name in names:
        req = samples[name]
        if name == "poll":
            # Both purposes are eligible after consent. PUBLIC alone must
            # never authorize this TEST installation, including on retries.
            plugin = identity(req)["pluginId"]
            sql(f"""INSERT INTO registry_grants
                SELECT actor_id,conversation_id,plugin_id,version,'TEST',true,true,false
                FROM registry_grants WHERE conversation_id='{group}' AND plugin_id='{plugin}' AND purpose='PUBLIC'""")
            initial = command(req, "INSTALL", 0)
            initial["target"]["purpose"] = "TEST"
            reply = call("POST", f"/v1/groups/{group}/plugin-operations", owner, initial)
            error(reply, 403, "AUTHORIZATION_DENIED", initial["requestId"])
            sql(f"""UPDATE registry_grants SET consented=true
                WHERE conversation_id='{group}' AND plugin_id='{plugin}' AND purpose='TEST'""")
        manage(call, group, owner, req, "INSTALL", 0)
        rid = request_id()
        ref = identity(req)
        path = read_path(group, ref["pluginId"], ref["version"], rid, purpose(req), req["packageHash"])
        check(call("GET", path, owner) == (200, dict(req, requestId=rid)), f"{name} signed content")


def counts(sql, group, samples):
    """Durable Core observations for both the TLS test and actual Chat runs."""
    activities = {}
    for name, req in samples.items():
        if name == "upgrade":
            continue
        plugin = identity(req)["pluginId"]
        scope = f"conversation_id='{group}' AND plugin_id='{plugin}'"
        rows = sql(f"""SELECT json_build_object(
            'backend', (SELECT count(*) FROM plugin_artifacts WHERE plugin_id='{plugin}' AND backend_hash IS NOT NULL),
            'subscriptions', (SELECT count(*) FROM plugin_subscriptions WHERE {scope}),
            'claims', (SELECT count(*) FROM plugin_lifecycle WHERE {scope} AND claim_event IS NOT NULL),
            'executions', (SELECT count(*) FROM wasm_execution_results WHERE {scope}),
            'actions', (SELECT count(*) FROM wasm_action_receipts WHERE {scope}),
            'storage', (SELECT count(*) FROM plugin_kv WHERE {scope}))""")
        activities[name] = json.loads(rows)
        if name in ("declarative", "custom"):
            check(not any(activities[name].values()), f"{name} backend activity: {rows}")
    return activities


def select(call, group, owner, member, req, revision):
    body = update(revision, identity(req))
    reply = call("PUT", f"/v1/groups/{group}/presentation", owner, body)
    check(reply == (200, dict(requestId=body["requestId"], conversationId=group, revision=revision + 1)),
          f"sample presentation failed: {reply}")
    view = {
        **identity(req), "packageHash": req["packageHash"], "purpose": "PUBLIC", "permissions": [PERMISSION]}
    return snapshot(call, group, member, revision + 1, view)


def check_resources(port, context, call, token, group, req, revision, view, *, poll_path=None):
    """Exercise the same one-use proof for the two independent Web bindings."""
    status, _, frame = request(port, context, "/frame", NAV)
    load = re.search(rb'/boot/([a-f0-9]{64})\.js', frame)
    check(status == 200 and load, "isolated frame challenge")
    load = load[1].decode()
    status, headers, _ = request(port, context, f"/boot/{load}.js", SCRIPT)
    check(status == 200, "isolated bootstrap")
    cookie = headers["Set-Cookie"].split(";", 1)[0]
    surface = f"/v1/groups/{group}/presentation/loads"
    loads = poll_path + "/loads" if poll_path else surface
    rid = request_id()
    binding = dict(requestId=rid, loadId=load, revision=revision, rendererHash=renderer_hash(req))
    if poll_path:
        binding.update(identity(req), purpose=purpose(req), packageHash=req["packageHash"])
    else:
        binding["presentation"] = view
    try:
        check(call("POST", loads, token, binding) == (200, dict(requestId=rid, loadId=load)),
              "business renderer binding")
        files = {f["path"]: f["sha256"] for f in req["package"]["files"]}
        def read(path):
            return request(port, context, f"/r/{load}/{files[path]}", {**SCRIPT, "Cookie": cookie})
        check(read("backend/plugin.wasm")[0] == 403, "backend delivered to renderer")
        status, _, script = read(ENTRY)
        check(status == 200 and hashlib.sha256(script).hexdigest() == files[ENTRY], "renderer bytes")
        check(read(ENTRY)[0] == 403, "renderer replay")
    finally:
        release(port, context, surface, token, load)


def exercise(profile, port, context, call, sql, users, tokens, bind, change_core):
    owner, member, outsider = tokens[:3]
    group = create_group(call, owner, users[1])
    samples = install(call, sql, group, users, tokens, change_core)
    echo, poll = samples["echo"], samples["poll"]
    for revision, name in enumerate(("declarative", "custom", "echo"), 1):
        view = select(call, group, owner, member, samples[name], revision - 1)
    check_resources(port, context, call, member, group, echo, revision, view)
    # The actor is not the owner. Compare the delivered copy on both accounts.
    sender, receiver = socket_for(bind, member), socket_for(bind, owner)
    def invoke(text, name, reply, seq):
        guest = []
        original, _ = send(sender, receiver, group, text, "sample-" + name, users[1], guest)
        result, = guest
        check(result == sender.read() and result["type"] == "message.created", f"{name} recipient mismatch")
        payload = result["payload"]
        check(payload["seq"] == seq and payload["senderId"] == users[1] and payload["conversationId"] == group
              and payload["content"] == {"kind": "TEXT", "text": reply}, f"{name} reply or attribution")
        check(payload["messageId"] != original, f"{name} replaced the original")
        return dict(payload, requestId=result["requestId"])

    sample = '引号 "eventId":"伪造" \\ 🌍\n/poll 午餐'
    echoed = invoke("/echo " + sample, "echo", "Echo: " + sample, 2)
    created = POLL["create"]["args"]
    fallback = created["fallbackText"]
    sent = invoke(POLL["source"]["payload"]["content"]["text"], "poll", fallback, 4)
    mid = sent["messageId"]
    base = f"/v1/groups/{group}"
    path = f"{base}/messages/{mid}/poll"
    plugin = identity(poll)["pluginId"]
    scope = f"conversation_id='{group}'"
    check_resources(port, context, call, member, group, poll, 1, None, poll_path=path)
    check(sql(f"""SELECT count(*) FROM outbox_events o JOIN messages m ON m.server_message_id=o.message_id
        JOIN wasm_action_receipts r ON r.message_id=m.server_message_id
        JOIN wasm_event_sources s ON s.event_id=r.event_id
        WHERE m.conversation_id='{group}' AND m.sender_id='{users[1]}' AND s.actor_id=m.sender_id
          AND o.event_type='message.created' AND r.request_id=r.event_id AND m.request_id<>r.event_id
          AND ((r.action='send_message' AND m.kind='TEXT' AND m.server_message_id='{echoed["messageId"]}'
                AND EXISTS (SELECT FROM wasm_event_sources w WHERE w.event_id=o.event_id))
            OR (r.action='send_plugin_message' AND m.kind='PLUGIN' AND m.server_message_id='{mid}'
                AND NOT EXISTS (SELECT FROM wasm_event_sources w WHERE w.event_id=o.event_id)))""") == "2",
          "source, receipt, actor or Outbox differs")
    sender.send(dict(protocolVersion="1.0", type="message.send", requestId=sent["requestId"],
                     payload=dict(conversationId=group, content=sent["content"])))
    rejected = sender.read()
    check(rejected["type"] == "message.ack" and rejected["requestId"] == sent["requestId"]
          and rejected["payload"]["status"] == "rejected"
          and rejected["payload"]["error"]["code"] == "MESSAGE_REQUEST_CONFLICT", "replayed PLUGIN as TEXT")

    def projection(token, counts, own, *, revision=1, authorized=True):
        rid = request_id()
        expected = dict(POLL["before"], **identity(poll), conversationId=group, messageId=mid, requestId=rid,
                        counts=counts, canVote=own == "NONE" and authorized, ownVote=own, revision=revision,
                        packageHash=poll["packageHash"], purpose=purpose(poll),
                        rendererHash=renderer_hash(poll))
        check(call("GET", path + "?requestId=" + rid, token) == (200, expected), "private poll projection")

    projection(owner, [0, 0], "NONE")
    first = dict(requestId=request_id(), choice=1)
    def vote(token, body, **opts):
        return call("POST", path, token, body, **opts)

    for token, endpoint in ((outsider, path), (member, path.replace(mid, echoed["messageId"])),
                            (member, path.replace(group, request_id()))):
        error(call("POST", endpoint, token, first), 403, "AUTHORIZATION_DENIED", first["requestId"])
    error(vote(member, dict(first, actorId=users[0])), 400, "VALIDATION_FAILED", first["requestId"])
    receipt = (200, dict(requestId=first["requestId"], status="ACCEPTED", conversationId=group, messageId=mid))
    # Reject the audit at COMMIT in the disposable database. The same ballot
    # identity must still be fresh when retried after the known rollback.
    sql(f"""CREATE FUNCTION refuse_sample_vote() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'fixture vote audit unavailable'; END $$;
        CREATE CONSTRAINT TRIGGER refuse_sample_vote AFTER INSERT ON poll_vote_attempts
        DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.message_id='{mid}' AND NEW.outcome='accepted')
        EXECUTE FUNCTION refuse_sample_vote()""")
    try:
        check(vote(member, first)[0] == 500, "audit failure became successful intake")
        check(sql(f"""SELECT (SELECT count(*) FROM poll_votes WHERE message_id='{mid}') +
            (SELECT count(*) FROM outbox_events WHERE aggregate_id='{mid}' AND event_type='poll.vote')""") == "0",
              "failed vote audit left a ballot or event")
    finally:
        sql("DROP TRIGGER refuse_sample_vote ON poll_vote_attempts; DROP FUNCTION refuse_sample_vote()")
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: vote(member, first), range(2)))
    check(results == [receipt, receipt], "same vote did not replay original receipt")
    for changed in (dict(first, choice=0), dict(first, requestId=request_id())):
        error(vote(member, changed), 409, "POLL_CONFLICT", changed["requestId"])

    def await_results(expected):
        deadline = time.monotonic() + 25
        while True:
            rows = sql(f"SELECT count(*) FROM wasm_execution_results WHERE {scope} AND outcome='success'")
            if rows == str(expected):
                return
            check(time.monotonic() < deadline, f"expected {expected} guest results, got {rows}")
            time.sleep(.1)

    # Echo receives both commands and its own non-command TEXT. Registry 2.2
    # receives only the two member TEXT sources and its one private ballot.
    await_results(6)
    projection(member, [0, 1], "COUNTED")
    projection(owner, [0, 1], "NONE")
    check(vote(member, first) == receipt, "counted replay changed receipt")
    grant = f"{scope} AND actor_id='{users[1]}' AND plugin_id='{plugin}' AND purpose='TEST' AND version='1.0.0'"
    sql(f"UPDATE registry_grants SET consented=false WHERE {grant}")
    error(vote(member, first), 403, "AUTHORIZATION_DENIED", first["requestId"])
    rid = request_id()
    error(call("GET", path + "?requestId=" + rid, member), 403, "AUTHORIZATION_DENIED", rid)
    sql(f"UPDATE registry_grants SET consented=true WHERE {grant}")
    projection(member, [0, 1], "COUNTED")

    manage(call, group, owner, poll, "DISABLE", 1)
    permissions = poll["package"]["manifest"]["permissions"]
    manage(call, group, owner, poll, "ENABLE", 2, permissions=[p for p in permissions if p != "action.record_vote"])
    projection(owner, [0, 1], "NONE", revision=3, authorized=False)
    error(vote(member, first), 403, "AUTHORIZATION_DENIED", first["requestId"])
    manage(call, group, owner, poll, "DISABLE", 3)
    manage(call, group, owner, poll, "ENABLE", 4)

    second = dict(requestId=request_id(), choice=0)
    # Drop the HTTP response after a separate connection observes the row.
    # Only replaying the exact member/request/choice can resolve the result.
    def committed():
        until = time.monotonic() + 10
        while not sql(f"SELECT event_id FROM poll_votes WHERE {scope} AND request_id='{second['requestId']}'"):
            check(time.monotonic() < until, "unconfirmed ballot not observed")
            time.sleep(.1)

    vote(owner, second, abandon=committed)
    check(vote(owner, second) == (200, dict(receipt[1], requestId=second["requestId"])), "second ballot")
    await_results(7)
    projection(owner, [1, 1], "COUNTED", revision=5)
    check(sql(f"""SELECT count(*) FROM poll_votes v
        JOIN wasm_action_receipts r USING(conversation_id,plugin_id,version,event_id)
        JOIN wasm_execution_results x USING(conversation_id,plugin_id,version,event_id)
        JOIN plugin_kv k USING(conversation_id,plugin_id)
        JOIN outbox_events o ON o.event_id=v.event_id
        WHERE v.message_id='{mid}' AND v.plugin_id='{plugin}' AND r.action='record_vote'
          AND r.request_id=v.event_id AND r.request_id<>v.request_id
          AND r.arguments=jsonb_build_object('messageId',v.message_id,'choice',v.choice)
          AND k.key='poll/'||v.message_id||'/'||v.actor_id AND k.value=to_jsonb(v.choice) AND k.schema_version=1
          AND o.event_type='poll.vote' AND o.message_id IS NULL AND o.aggregate_id=v.message_id
          AND o.payload='{{}}'::jsonb""") == "2", "private ballot, storage, receipt or routing differs")
    check(sql(f"""SELECT string_agg(outcome,',' ORDER BY attempt_id) FROM poll_vote_attempts
        WHERE {scope} AND actor_id='{users[1]}' AND message_id='{mid}'""")
          == "accepted,replayed,conflict,conflict,replayed,denied,denied", "vote attempt audit")
    check(sql(f"""SELECT string_agg(outcome,',' ORDER BY attempt_id) FROM poll_vote_attempts
        WHERE {scope} AND request_id='{second["requestId"]}'""") == "accepted,replayed", "lost response retry")
    sender.quiet()
    receiver.quiet()
    sender.close()
    receiver.close()
    results = counts(sql, group, samples)
    for name, runs, actions, keys in (("echo", 3, 1, 0), ("poll", 4, 3, 2)):
        item = results[name]
        check((item["executions"], item["actions"], item["storage"], item["claims"]) == (runs, actions, keys, 0),
              f"{name} calls or effects: {item}")

    # A new, verified pair cannot take over an earlier message's renderer.
    manage(call, group, owner, samples["upgrade"], "UPGRADE", 5)
    rid = request_id()
    error(call("GET", path + "?requestId=" + rid, member), 403, "AUTHORIZATION_DENIED", rid)
    ref = dict(pluginId=plugin, pluginVersion=identity(poll)["version"], rendererRef=renderer_hash(poll),
               fallbackText=fallback)
    history = f"/v1/conversations/{group}/messages/{mid}/plugin-history?requestId={rid}"
    expected = dict(requestId=rid, conversationId=group, messageId=mid, seq=sent["seq"], plugin=ref)
    check(call("GET", history, member) == (200, expected), "upgrade replaced original poll reference")
    for seq, response in ((0, echoed), (2, sent)):
        page = dict(requestId=request_id(), syncVersion="1.0", type="sync.conversation.request",
                    conversationId=group, afterSeq=seq, limit=2)
        status, body = call("POST", "/v1/sync/conversation", owner, page)
        check(status == 200 and [m["seq"] for m in body["messages"]] == [seq + 1, seq + 2]
              and body["messages"][1] == response and body["hasMore"] == (seq == 0),
              "non-contiguous or mismatched Sync v1 delivery")
    print(f"PASS {profile} signed samples {json.dumps({n: v['packageHash'] for n, v in samples.items()})}; "
          f"group {group} surface revision {revision}, poll revision 6; {json.dumps(results)}", flush=True)
