"""Lifecycle commands and durable observations against the deployed Core and real Host."""
import base64
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import time
import uuid

from presentation_tls import create_group, request_id, snapshot, update
from registry_tls import POST, SURFACE, check, error, public_read
from wasm_tls import GOLDEN, canonical, compile_guest, send, socket_for

HERE = Path(__file__).resolve().parent
CASES = json.loads((HERE.parents[1] / "contracts/fixtures/group/lifecycle.json").read_text(encoding="utf8"))


def package_versions(group):
    # Real mailbox write on a message. Calling this export for a health check
    # would leave observable state or cause a spurious execution failure.
    business = next(v["request"] for v in SURFACE["positive"] if v["name"] == "business")
    custom = next(v["request"] for v in SURFACE["positive"] if v["name"] == "custom")
    plugin = business["package"]["manifest"]["pluginId"]
    action = copy.deepcopy(GOLDEN["exchanges"][2]["request"])
    action["call"].update(pluginId=plugin, conversationId=group, version="1.3.0")
    data = canonical(action)
    next_action = copy.deepcopy(action)
    next_action["call"].update(version="1.3.1", requestId=request_id())
    next_action["args"]["value"] = "after-switch"
    changed = canonical(next_action)

    def data_segment(raw):
        return "".join(f"\\{n:02x}" for n in raw)

    # Both versions carry exactly the same backend. The guest reads the
    # bound version in the event and uses its own request ID for each write.
    write = compile_guest(f"""(module
        (import "im_v1" "call" (func $call (param i32) (result i32)))
        (memory (export "memory") 2)
        (global (export "im_v1_mailbox") i32 (i32.const 0))
        (data (i32.const 65536) "{data_segment(data)}")
        (data (i32.const 66560) "{data_segment(changed)}")
        (func (export "im_v1_event") (param $n i32) (local $i i32)
            (block $old (loop $find
                (br_if $old (i32.gt_u (i32.add (local.get $i) (i32.const 5)) (local.get $n)))
                (if (i32.and
                    (i32.eq (i32.load (local.get $i)) (i32.const 0x2e332e31))
                    (i32.eq (i32.load8_u offset=4 (local.get $i)) (i32.const 49))) (then
                        (memory.copy (i32.const 0) (i32.const 66560) (i32.const {len(changed)}))
                        (drop (call $call (i32.const {len(changed)}))) return))
                (local.set $i (i32.add (local.get $i) (i32.const 1)))
                br $find))
            (memory.copy (i32.const 0) (i32.const 65536) (i32.const {len(data)}))
            (drop (call $call (i32.const {len(data)})))))""")
    fails_start = compile_guest("""(module
        (memory (export "memory") 1)
        (global (export "im_v1_mailbox") i32 (i32.const 0))
        (func $start unreachable) (start $start)
        (func (export "im_v1_event") (param i32)))""")
    fails_event = compile_guest("""(module
        (memory (export "memory") 1)
        (global (export "im_v1_mailbox") i32 (i32.const 0))
        (func (export "im_v1_event") (param i32) unreachable))""")

    def variant(template, version, module=None):
        req = copy.deepcopy(template)
        req["requestId"] = request_id()
        package = req["package"]
        manifest = package["manifest"]
        manifest["version"] = version
        if module is not None:
            manifest["permissions"].append("action.plugin_state")
            manifest["capabilities"].append("actions")
            backend, = [f for f in package["files"] if f["role"] == "BACKEND"]
            payload, = [f for f in package["payloads"] if f["path"] == manifest["backendEntry"]]
            backend["sha256"] = hashlib.sha256(module).hexdigest()
            payload["base64"] = base64.b64encode(module).decode()
        return req

    cross_type = variant(custom, "1.3.4")
    cross_type["package"]["manifest"]["pluginId"] = plugin
    requests = [variant(custom, "1.3.0"), variant(business, "1.3.0", write),
                variant(business, "1.3.1", write), variant(business, "1.3.2", fails_start),
                variant(business, "1.3.3", fails_event), cross_type]
    raw = subprocess.check_output(["node", str(HERE / "registry_sign.mjs"), "life"],
                                  input=canonical(requests), timeout=15)
    return [custom, *json.loads(raw)]


def target(request):
    manifest = request["package"]["manifest"]
    return {"packageHash": request["packageHash"], "version": manifest["version"],
            "purpose": "PUBLIC", "permissions": manifest["permissions"]}


def command(request, op, revision, **extra):
    body = {"requestId": request_id(), "operation": op, "expectedRevision": revision,
            "pluginId": request["package"]["manifest"]["pluginId"]}
    if op not in ("UNINSTALL", "DISABLE"):
        body["target"] = target(request)
    if op == "INSTALL":
        body["confirmRetained"] = False
    if op in ("UPGRADE", "ROLLBACK"):
        body["expectedPresentationRevision"] = None
    return {**body, **extra}


def exercise(profile, call, sql, users, tokens, bind, direct, change_core, desktop, logout):
    owner, member, outsider = tokens[:3]
    group = create_group(call, owner, users[1])
    base = f"/v1/groups/{group}"
    post = base + "/plugin-operations"
    presentation = base + "/presentation"
    scope = f"conversation_id='{group}'"

    def submit(body, token=owner, **options):
        return call("POST", post, token, body, **options)

    def receipt(body, progress="SUCCEEDED"):
        rid = request_id()
        reply = call("GET", post + "/" + body["requestId"] + "?requestId=" + rid, owner)
        expected = {"requestId": rid, "operationId": body["requestId"], "pluginId": body["pluginId"],
                    "conversationId": group, "revision": body["expectedRevision"] + 1, "progress": progress}
        check(reply == (200, expected), f"{profile} operation read: {reply} vs {expected}")
        return {**expected, "requestId": body["requestId"]}

    def completed(body, progress="SUCCEEDED"):
        answer = submit(body)
        check(answer[0] == 200, f"{profile} {body['operation']} rejected: {answer}")
        expected = receipt(body, progress)
        check(answer[1] == expected, f"{profile} command receipt: {answer} vs {expected}")

    def instance(plugin, revision, state, version=None):
        rid = request_id()
        response = call("GET", f"{base}/plugins/{plugin}?requestId={rid}", owner)
        status, payload = response
        check(status == 200 and payload.get("progress") in (None, "SUCCEEDED", "FAILED") and payload == {
            "requestId": rid, "pluginId": plugin, "conversationId": group, "status": state,
            "revision": revision, "activeVersion": version, "progress": payload.get("progress"),
        }, f"{profile} instance differs: {response}")

    def conflict(body, field, reason, reply=None):
        if reply is None:
            reply = submit(body)
        error(reply, 409, "LIFECYCLE_CONFLICT", body["requestId"])
        check(reply[1]["error"]["violations"] == [{"field": field, "reason": reason}],
              f"wrong conflict: {reply}")

    def total(table, extra=""):
        return int(sql(f"SELECT count(*) FROM {table} WHERE {scope} {extra}"))

    def failure_reason(conversation, body, expected):
        actual = sql(f"""SELECT reason FROM plugin_operation_steps
            JOIN plugin_operations USING(conversation_id,plugin_id,revision)
            WHERE conversation_id='{conversation}' AND actor_id='{users[0]}' AND request_id='{body["requestId"]}'
              AND progress IN ('FAILED','RECOVERY_REQUIRED') ORDER BY step_id DESC LIMIT 1""")
        check(actual == expected, f"{profile} lifecycle failure: {actual} vs {expected}")

    def notice_pairs():
        return int(sql(f"""SELECT count(*) FROM user_sync_events s
            JOIN outbox_events o ON o.event_id=(s.payload->>'eventId')::uuid
            WHERE s.event_type='plugin.changed' AND s.payload->>'subjectId'='{group}'
              AND o.event_type=s.event_type AND o.aggregate_id=s.user_id AND o.payload->'event'=s.payload"""))

    def effects():
        return (total("plugin_operations"), total("plugin_operation_steps"), notice_pairs(),
                total("outbox_events", "AND event_type='plugin.lifecycle'"))

    first, *rest = CASES["commands"]
    ui = first["pluginId"]
    instance(ui, 0, "ABSENT")
    for token in (member, outsider):
        error(submit(first, token), 403, "AUTHORIZATION_DENIED", first["requestId"])
        rid = request_id()
        error(call("GET", f"{base}/plugins/{ui}?requestId={rid}", token), 403, "AUTHORIZATION_DENIED", rid)
    error(submit(first), 403, "AUTHORIZATION_DENIED", first["requestId"])
    ineligible = dict(first, requestId=request_id(), expectedRevision=1)
    error(submit(ineligible), 403, "AUTHORIZATION_DENIED", ineligible["requestId"])
    for case in CASES["invalid"]:
        malformed = {**first, **case}
        status, result = submit(malformed)
        check(status == 400 and result["error"]["code"] == "VALIDATION_FAILED", "malformed command accepted")
    check(total("plugin_operations") == 0 and not notice_pairs(), "denied command had effects")
    sql(f"""INSERT INTO registry_grants
        SELECT '{users[0]}','{group}','{ui}',v,'TEST',true,true,false
        FROM unnest(ARRAY['1.0.0','1.1.0']) v""")
    error(submit(first), 403, "AUTHORIZATION_DENIED", first["requestId"])
    sql(f"UPDATE registry_grants SET consented=true WHERE {scope} AND plugin_id='{ui}'")
    # Rejecting the audit at commit must also roll back installation and notification.
    sql(f"""CREATE FUNCTION refuse_life_audit() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'test audit unavailable'; END $$;
        CREATE CONSTRAINT TRIGGER refuse_life_audit AFTER INSERT ON plugin_operation_steps
        DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.conversation_id='{group}')
        EXECUTE FUNCTION refuse_life_audit()""")
    try:
        check(submit(first)[0] == 500, "injected audit failure must fail the command")
        check(not total("plugin_instances") and not total("plugin_operations")
              and not total("plugin_operation_steps") and not notice_pairs(), "audit failure committed effects")
    finally:
        sql("DROP TRIGGER refuse_life_audit ON plugin_operation_steps; DROP FUNCTION refuse_life_audit()")

    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(submit, [first, first]))
    original = receipt(first)
    for status, result in replies:
        check(status == 200 and result["progress"] in ("PREPARING", "CHECKING", "SUCCEEDED")
              and result == dict(original, progress=result["progress"]), f"duplicate receipt: {result}")
    check(total("plugin_operations") == 1 and notice_pairs() == 4, "duplicate installation or fanout")
    counts = sql(f"""SELECT user_id,count(*) FROM user_sync_events
        WHERE event_type='plugin.changed' AND payload->>'subjectId'='{group}' GROUP BY user_id""")
    check(sorted(counts.splitlines()) == sorted(f"{uid}|2" for uid in users[:2]), "incomplete member fanout")
    instance(ui, 1, "ENABLED", "1.0.0")
    rid = request_id()
    error(call("GET", post + "/" + first["requestId"] + "?requestId=" + rid, member),
          403, "AUTHORIZATION_DENIED", rid)
    conflict(dict(first, confirmRetained=True), "requestId", "DIFFERENT_INPUT")
    conflict(dict(first, requestId=request_id()), "expectedRevision", "1")
    for body, state in zip(rest, CASES["states"][2:], strict=True):
        completed(body)
        revision = body["expectedRevision"] + 1
        instance(ui, revision, state, body["target"]["version"] if state == "ENABLED" else None)
    check(submit(first) == (200, original), "old receipt was replaced on reinstall")
    current = rest[-1]
    reordered = dict(current, target=dict(current["target"], permissions=current["target"]["permissions"][::-1]))
    check(submit(reordered) == (200, receipt(current)), "permission set ordering changed identity")
    check(total("plugin_operations") == len(CASES["commands"]), "replay created a second operation")

    # Distinct IDs race for one revision. Use exact integer spellings beyond
    # the default Jackson number limit, including on replay of the winner.
    contenders = [dict(rest[2], requestId=request_id(), expectedRevision=8) for _ in range(2)]

    def spell(body, number):
        return canonical(dict(body, expectedRevision="number")).replace(b'"number"', number)

    before = effects()
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(submit, [spell(c, b"8." + b"0" * 1200) for c in contenders]))
    check(sorted(r[0] for r in replies) == [200, 409], f"same revision race: {replies}")
    for body, reply in zip(contenders, replies, strict=True):
        if reply[0] == 409:
            conflict(body, "expectedRevision", "9", reply)
            continue
        check(reply == (200, receipt(body)) and submit(body) == reply
              and submit(spell(body, b"8e" + b"0" * 1200)) == reply, "revision spelling changed receipt")
        error(submit(spell(body, b"8." + b"0" * 1200 + b"1")), 400, "VALIDATION_FAILED", body["requestId"])
    instance(ui, 9, "DISABLED")
    check(effects() == tuple(n + d for n, d in zip(before, (1, 1, 2, 1), strict=True)),
          "competing commands or replay duplicated receipts, audit or fanout")

    custom, custom2, normal, upgrade, broken, trap, cross_type = package_versions(group)
    change_core(False, writes21=True)
    try:
        for req in (custom2, normal, upgrade, broken, trap, cross_type):
            publisher = 1 if req is custom2 else 0
            status, published = call("POST", POST, tokens[publisher], req)
            check(status == 201 and published["packageHash"] == req["packageHash"]
                  and published["result"] == "VERIFIED", f"lifecycle fixture registration: {status} {published}")
            sql(f"""INSERT INTO registry_version_access VALUES
                ('{published["pluginId"]}','{published["version"]}','{users[publisher]}','{users[2]}')""")
    finally:
        change_core(False)
    custom_id = custom["package"]["manifest"]["pluginId"]
    business = normal["package"]["manifest"]["pluginId"]
    for req in (custom, custom2, normal, upgrade, broken, trap, cross_type):
        manifest = req["package"]["manifest"]
        sql(f"""INSERT INTO registry_grants
            SELECT user_id,'{group}','{manifest["pluginId"]}','{manifest["version"]}','PUBLIC',true,false,false
              FROM conversation_members WHERE {scope} AND left_at IS NULL""")

    def select(revision, selection):
        body = update(revision, selection)
        check(call("PUT", presentation, owner, body) ==
              (200, {"requestId": body["requestId"], "conversationId": group, "revision": revision + 1}),
              "owner selection failed")

    def view(req, revision):
        snapshot(call, group, member, revision, dict(target(req), pluginId=custom_id, permissions=['ui.conversation_surface']))

    install = command(custom, "INSTALL", 0)
    completed(install)
    select(0, {"pluginId": custom_id, "version": target(custom)["version"]})
    view(custom, 1)
    conflict(command(custom2, "UPGRADE", 1, expectedPresentationRevision=0),
             "expectedPresentationRevision", "1")
    view(custom, 1)
    completed(command(custom2, "UPGRADE", 1, expectedPresentationRevision=1))
    view(custom2, 2)
    completed(command(custom, "ROLLBACK", 2, expectedPresentationRevision=2))
    view(custom, 3)
    stop = command(custom, "DISABLE", 3)
    sql(f"UPDATE registry_grants SET granted=false WHERE {scope} AND plugin_id='{custom_id}'")

    def observe():
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if total("plugin_operation_steps", f"AND plugin_id='{custom_id}' AND revision=4 AND progress='SUCCEEDED'"):
                return
            time.sleep(.08)
        raise AssertionError("unconfirmed stop did not commit")

    submit(stop, abandon=observe)
    recovered = receipt(stop)
    check(submit(stop) == (200, recovered), "lost stop response replay")
    snapshot(call, group, member, 3, None)
    conflict(command(custom, "UNINSTALL", 4), "operation", "INVALID_STATE")
    select(3, None)
    completed(command(custom, "UNINSTALL", 4))
    instance(custom_id, 5, "RETAINED")
    for table in ("plugin_subscriptions", "plugin_kv", "wasm_execution_results",
                  "wasm_action_attempts", "wasm_action_receipts"):
        check(not total(table), f"pure UI allocated business records in {table}")

    # A module with a trapping start is signed and compiles. Only real
    # instantiation can distinguish it from a trap in the event handler.
    failed = command(broken, "INSTALL", 0)
    completed(failed, "FAILED")
    failure_reason(group, failed, "PREFLIGHT_PANIC")
    instance(business, 1, "INSTALL_FAILED")
    check(submit(failed) == (200, receipt(failed, "FAILED")), "failed install was retried")
    sender, receiver = socket_for(bind, owner), socket_for(bind, member)
    active = f"{scope} AND plugin_id='{business}'"

    def message(name):
        mid, _ = send(sender, receiver, group, "life " + name, "life-" + name, users[0])
        return str(uuid.UUID(sql(f"""SELECT s.event_id FROM wasm_event_sources s JOIN outbox_events o USING(event_id)
            WHERE s.conversation_id='{group}' AND o.message_id='{mid}' AND s.actor_id='{users[0]}'""")))

    def result(event, version, expected):
        deadline = time.monotonic() + 25
        while True:
            actual = sql(f"SELECT version,outcome FROM wasm_execution_results WHERE {active} AND event_id='{event}'")
            if actual or time.monotonic() >= deadline:
                check(actual == f"{version}|{expected}", f"{profile} event {event}: {actual}")
                return
            time.sleep(.1)

    before = message("before-install")
    completed(command(normal, "INSTALL", 1))
    instance(business, 2, "ENABLED", "1.3.0")
    check(not total("plugin_kv") and not total("wasm_action_attempts"), "health check ran an Action")
    # Both targets are signed and available for this plugin and purpose.
    # Empty KV ensures no storage incompatibility masks the type check.
    public_read(call, group, owner, cross_type)
    public_read(call, group, owner, upgrade)
    before_rejections = effects()
    conflict(command(cross_type, "UPGRADE", 2), "target", "INCOMPATIBLE")
    excess = command(upgrade, "UPGRADE", 2)
    excess["target"]["permissions"] = [*excess["target"]["permissions"], "action.send_message"]
    error(submit(excess), 403, "AUTHORIZATION_DENIED", excess["requestId"])
    check(effects() == before_rejections and not total("plugin_kv"), "rejected target had effects")
    instance(business, 2, "ENABLED", "1.3.0")
    failed_upgrade = command(broken, "UPGRADE", 2)
    completed(failed_upgrade, "FAILED")
    failure_reason(group, failed_upgrade, "PREFLIGHT_PANIC")
    instance(business, 3, "ENABLED", "1.3.0")
    result(message("live"), "1.3.0", "success")
    check(total("wasm_action_receipts") == 1 and total("plugin_kv") == 1, "2.1 storage grant was not executed")
    check(not total("wasm_execution_results", f"AND event_id='{before}'"), "backfilled a pre-install event")
    original_kv = sql(f"SELECT key,value,schema_version FROM plugin_kv WHERE {active}")
    incompatible = command(trap, "UPGRADE", 3)
    conflict(incompatible, "target", "INCOMPATIBLE")
    # Hold the old invocation's result transaction, then request a switch.
    # The upgrade must still see the old committed KV and no outstanding claim.
    sql(f"""CREATE FUNCTION slow_life_result() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN PERFORM pg_sleep(1.5); RETURN NEW; END $$;
        CREATE TRIGGER slow_life_result BEFORE INSERT ON wasm_execution_results
        FOR EACH ROW WHEN (NEW.conversation_id='{group}' AND NEW.plugin_id='{business}')
        EXECUTE FUNCTION slow_life_result()""")
    try:
        real_call = message("last-before-switch")
        until = time.monotonic() + 10
        while not int(sql("""SELECT count(*) FROM pg_stat_activity WHERE wait_event='PgSleep'
                AND query ILIKE '%INSERT INTO wasm_execution_results%'""")):
            check(time.monotonic() < until, "did not observe old result in flight")
            time.sleep(.03)
        completed(command(upgrade, "UPGRADE", 3))
        result(real_call, "1.3.0", "success")
    finally:
        sql("DROP TRIGGER slow_life_result ON wasm_execution_results; DROP FUNCTION slow_life_result()")
    check(sql(f"SELECT key,value,schema_version FROM plugin_kv WHERE {active}") == original_kv,
          "same-module migration changed the store")
    instance(business, 4, "ENABLED", "1.3.1")
    result(message("after-switch"), "1.3.1", "success")
    switched_kv = sql(f"SELECT key,value,schema_version FROM plugin_kv WHERE {active}")
    check(switched_kv != original_kv and '"after-switch"' in switched_kv,
          "newly active version did not commit its own write")
    completed(command(normal, "ROLLBACK", 4))
    instance(business, 5, "ENABLED", "1.3.0")
    completed(command(normal, "DISABLE", 5))
    gap = message("disabled")
    completed(command(normal, "ENABLE", 6))
    result(message("again"), "1.3.0", "success")
    check(not total("wasm_execution_results", f"AND event_id='{gap}'"), "backfilled a disabled event")
    check(total("wasm_action_receipts") == 2, "repeated Action duplicated the committed receipt")
    check(sql(f"SELECT key,value,schema_version FROM plugin_kv WHERE {active}") == switched_kv,
          "rollback or restart lost the later committed write")

    # Restore a durable in-flight marker using a genuine, not-yet-dispatched
    # source. No real guest has been started for the fixture. A second IM
    # conversation must make progress during the full drain budget.
    sql(f"""UPDATE registry_grants SET granted=false WHERE {active} AND version='1.3.0'""")
    held = message("in-flight")
    sql(f"""BEGIN;
        SELECT 1 FROM plugin_instances WHERE {active} FOR UPDATE;
        UPDATE plugin_lifecycle SET claim_event='{held}',claim_version='1.3.0',claim_revision=7 WHERE {active};
        UPDATE registry_grants SET granted=true WHERE {active} AND version='1.3.0';
        COMMIT;""")
    # Use a fresh group to isolate automatic disablement from retained data.
    secondary = create_group(call, owner, users[1])
    other = f"conversation_id='{secondary}' AND plugin_id='{business}'"
    sql(f"""INSERT INTO registry_grants VALUES
            ('{users[0]}','{secondary}','{business}','1.3.3','PUBLIC',true,false,false)""")
    route = f"/v1/groups/{secondary}/plugin-operations"

    transition = command(upgrade, "UPGRADE", 7)
    receiver.close()
    sender.close()
    peer, contact = socket_for(bind, member), socket_for(bind, tokens[3])
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(submit, transition)
        deadline = time.monotonic() + 4
        while not total("plugin_operation_steps", f"AND plugin_id='{business}' AND revision=8 AND progress='DRAINING'"):
            check(not pending.done() and time.monotonic() < deadline, "drain did not start")
            time.sleep(.05)
        send(peer, contact, direct, "parallel lifecycle", "life-parallel", users[1])
        check(not pending.done(), "parallel IM blocked for the whole drain")
        check(call("POST", route, owner, command(trap, "INSTALL", 0))[1]["progress"] == "SUCCEEDED",
              "event-only trap ran during preflight")
        check(not pending.done(), "another instance blocked for the whole drain")
        answer = pending.result(timeout=12)
        check(answer[0] == 200 and answer[1]["progress"] == "RECOVERY_REQUIRED", f"unknown drain: {answer}")
    peer.close()
    contact.close()
    receipt(transition, "RECOVERY_REQUIRED")
    check(sql(f"""SELECT pending,active_version,claim_event FROM plugin_lifecycle
         JOIN plugin_instances USING(conversation_id,plugin_id)
         WHERE {active}""") == f"t|1.3.0|{held}", "timeout switched or erased a claim")
    check(sql(f"""SELECT extract(epoch FROM max(recorded_at)-min(recorded_at))>=4.9
        FROM plugin_operation_steps WHERE {active} AND revision=8""") == "t", "drain budget cut short")
    change_core(False)
    check(sql(f"SELECT pending,claim_event FROM plugin_lifecycle WHERE {active}") == f"t|{held}",
          "restart forgot the unknown claim")
    # This fixture is the trusted observer of the unstarted claim above and
    # confirms no prior effect for its event. Only the operator can reconcile.
    check(not total("wasm_action_attempts", f"AND event_id='{held}'"), "unexpected outstanding action")
    recovery = ",".join((users[0], group, transition["requestId"], held, "1.3.0", "7"))
    change_core(False, recovery=recovery)
    deadline = time.monotonic() + 24
    while True:
        paused = sql(f"SELECT pending FROM plugin_lifecycle WHERE {active}")
        if paused == "f":
            break
        check(paused == "t" and time.monotonic() < deadline, "verified operator recovery did not finish")
        time.sleep(.1)
    receipt(transition, "FAILED")
    instance(business, 8, "ENABLED", "1.3.0")
    result(held, "1.3.0", "success")
    check(sql(f"SELECT pending,snapshot IS NULL,claim_event IS NULL FROM plugin_lifecycle WHERE {active}")
          == "f|t|t", "recovery left a snapshot or in-flight marker")
    change_core(False)
    # Reject the snapshot audit, then the switch audit, then even the old
    # pair recovery audit. No rejected transaction may publish new state.
    for rev, blocked in [(8, "'CHECKING'"), (9, "'SUCCEEDED'"), (10, "'SUCCEEDED','FAILED'")]:
        attempt = command(upgrade, "UPGRADE", rev)
        notices = notice_pairs()
        sql(f"""CREATE FUNCTION block_stage() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'test step unavailable'; END $$;
            CREATE CONSTRAINT TRIGGER block_stage AFTER INSERT ON plugin_operation_steps
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.conversation_id='{group}'
              AND NEW.plugin_id='{business}' AND NEW.progress IN ({blocked}))
            EXECUTE FUNCTION block_stage()""")
        try:
            check(submit(attempt)[0] == 500, "rejected phase reported success")
        finally:
            sql("DROP TRIGGER block_stage ON plugin_operation_steps; DROP FUNCTION block_stage()")
        check(notice_pairs() == notices, "aborted switch sent a notification")
        if rev < 10:
            receipt(attempt, "FAILED")
            instance(business, rev + 1, "ENABLED", "1.3.0")
        else:
            check(sql(f"""SELECT pending,active_version,snapshot->>'version',snapshot->'kv' IS NOT NULL
                FROM plugin_lifecycle JOIN plugin_instances USING(conversation_id,plugin_id) WHERE {active}""")
                  == "t|1.3.0|1.3.0|t", "failed restore lost the pause, old version or snapshot")
            change_core(False)
            receipt(attempt, "RECOVERY_REQUIRED")
            recovery = ",".join((users[0], group, attempt["requestId"]))
            # The same valid operator instruction cannot bypass revocation.
            # A refused old-version check must leave the Core usable.
            refused = f"AND plugin_id='{business}' AND revision=11 AND progress='RECOVERY_REQUIRED'"
            count = total("plugin_operation_steps", refused)
            sql(f"UPDATE registry_grants SET granted=false WHERE {active} AND version='1.3.0'")
            change_core(False, recovery=recovery)
            deadline = time.monotonic() + 24
            while total("plugin_operation_steps", refused) == count:
                check(time.monotonic() < deadline, "no audit after recovery denial")
                time.sleep(.1)
            receipt(attempt, "RECOVERY_REQUIRED")
            failure_reason(group, attempt, "OPERATOR_VERIFIED+OLD_HEALTH_AUTHORIZATION_DENIED")
            check(sql(f"SELECT pending FROM plugin_lifecycle WHERE {active}") == "t", "revoked grant reopened")
            sql(f"UPDATE registry_grants SET granted=true WHERE {active} AND version='1.3.0'")
            change_core(False, recovery=recovery)
            deadline = time.monotonic() + 24
            while sql(f"SELECT pending FROM plugin_lifecycle WHERE {active}") == "t":
                check(time.monotonic() < deadline, "snapshot recovery did not finish")
                time.sleep(.1)
            receipt(attempt, "FAILED")
            instance(business, 11, "ENABLED", "1.3.0")
            change_core(False)
        check(sql(f"SELECT key,value,schema_version FROM plugin_kv WHERE {active}") == switched_kv,
              "aborted upgrade changed private data")
    completed(command(normal, "DISABLE", 11))
    completed(command(normal, "UNINSTALL", 12))
    instance(business, 13, "RETAINED")
    check(sql(f"SELECT key,value,schema_version FROM plugin_kv WHERE {active}") == switched_kv,
          "uninstall erased persistent state")
    check(total("wasm_action_receipts") == 2, "recovery rewrote committed actions")

    sender, receiver = socket_for(bind, owner), socket_for(bind, member)
    # Queue the switch behind an actual claim, then delay only its result
    # commit so a second owner session can log out during the drain.
    completed(command(normal, "INSTALL", 13, confirmRetained=True))
    revoked = command(upgrade, "UPGRADE", 14)
    before_loss = effects()
    sql(f"""CREATE FUNCTION delay_life_claim() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.claim_event IS NOT NULL THEN PERFORM pg_sleep(1);
          ELSIF NEW.pending THEN PERFORM pg_sleep(2);
          END IF;
          RETURN NEW;
        END $$;
        CREATE TRIGGER delay_life_claim AFTER UPDATE OF claim_event ON plugin_lifecycle
        FOR EACH ROW WHEN (NEW.conversation_id='{group}' AND NEW.plugin_id='{business}')
        EXECUTE FUNCTION delay_life_claim()""")
    try:
        mid, _ = send(sender, receiver, group, "revoking", "life-revoking", users[0])
        until = time.monotonic() + 10
        while not int(sql("""SELECT count(*) FROM pg_stat_activity WHERE wait_event='PgSleep'
                AND query ILIKE '%UPDATE plugin_lifecycle SET claim_event=%'""")):
            check(time.monotonic() < until, "did not observe old guest claim")
            time.sleep(.03)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(submit, revoked, desktop)
            while not total("plugin_operation_steps", f"AND plugin_id='{business}' AND revision=15 AND progress='DRAINING'"):
                check(not pending.done() and time.monotonic() < until, "revocation drain did not start")
                time.sleep(.03)
            check(logout(token=desktop)[0] == 204, "desktop logout failed")
            error(pending.result(timeout=10), 401, "AUTH_SESSION_REVOKED", revoked["requestId"])
    finally:
        sql("DROP TRIGGER delay_life_claim ON plugin_lifecycle; DROP FUNCTION delay_life_claim()")
    event = str(uuid.UUID(sql(f"SELECT event_id FROM outbox_events WHERE message_id='{mid}' AND event_type='message.created'")))
    result(event, "1.3.0", "success")
    check(total("wasm_action_attempts", f"AND event_id='{event}' AND outcome='denied'") == 1,
          "paused instance admitted the in-flight write")
    error(submit(revoked, desktop), 401, "AUTH_SESSION_REVOKED", revoked["requestId"])
    rid = request_id()
    error(call("GET", post + "/" + revoked["requestId"] + "?requestId=" + rid, desktop),
          401, "AUTH_SESSION_REVOKED", rid)
    check(submit(revoked) == (200, receipt(revoked, "RECOVERY_REQUIRED")), "original operation not paused")
    check(sql(f"""SELECT progress,reason FROM plugin_operation_steps
        WHERE {active} AND revision=15 ORDER BY step_id""") == "DRAINING|\nRECOVERY_REQUIRED|AUTHORITY_LOST",
          "session loss not audited against the accepted revision")
    check(sql(f"""SELECT pending,active_version,claim_event IS NULL,snapshot IS NULL FROM plugin_lifecycle
        JOIN plugin_instances USING(conversation_id,plugin_id) WHERE {active}""") == "t|1.3.0|t|t",
          "revoked switch changed the pair or lost the pause")
    check(effects() == tuple(n + d for n, d in zip(before_loss, (1, 2, 0, 0), strict=True))
          and sql(f"SELECT key,value,schema_version FROM plugin_kv WHERE {active}") == switched_kv
          and total("wasm_action_receipts") == 2, "revoked switch or replay had effects")

    for index in (1, 2, 3):
        send(sender, receiver, secondary, "trap", f"life-trap-{index}", users[0])
        deadline = time.monotonic() + 20
        while int(sql(f"SELECT count(*) FROM wasm_execution_results WHERE {other} AND outcome='panic'")) < index:
            check(time.monotonic() < deadline, "guest trap outcome not observed")
            time.sleep(.1)
    sender.close()
    receiver.close()
    status_query = f"""SELECT status,consecutive_violations,revision FROM plugin_instances
        JOIN plugin_lifecycle USING(conversation_id,plugin_id) WHERE {other}"""
    check(sql(status_query) == "AUTO_DISABLED|3|2", "third violation failed to disable")
    check(call("POST", route, owner, command(trap, "ENABLE", 2))[1]["progress"] == "SUCCEEDED",
          "authorized explicit restart rejected")
    check(sql(status_query) == "ENABLED|0|3", "violation counter was not reset on restart")
    # The registered 2.1 echo module lacks the business ABI. Revoking the
    # old pair also blocks recovery. Both causes belong to this one receipt.
    echo = next(v["request"] for v in SURFACE["positive"] if v["name"] == "business")
    sql(f"""INSERT INTO registry_grants VALUES
            ('{users[0]}','{secondary}','{business}','{target(echo)["version"]}','PUBLIC',true,false,false);
            UPDATE registry_grants SET granted=false WHERE {other} AND version='1.3.3'""")
    attempt = command(echo, "UPGRADE", 3)
    rejected = call("POST", route, owner, attempt)
    check(rejected[0] == 200 and rejected[1]["progress"] == "RECOVERY_REQUIRED"
          and call("POST", route, owner, attempt) == rejected, f"unverified old pair: {rejected}")
    failure_reason(secondary, attempt, "PREFLIGHT_INCOMPATIBLE+OLD_HEALTH_AUTHORIZATION_DENIED")
    check(sql(f"""SELECT pending,active_version,snapshot->>'version',consecutive_violations
        FROM plugin_lifecycle JOIN plugin_instances USING(conversation_id,plugin_id) WHERE {other}""")
          == "t|1.3.3|1.3.3|0", "failed pair recovery changed the old version, pause, snapshot or counter")
    print(f"PASS LIFE {profile}: signed UI and BUSINESS, owner scope, original receipts, atomic audit, "
          "selected switch, rollback, prospective events, retained data, real guest health, trusted recovery, "
          "parallel IM, automatic disablement and restart, revision race, exact numeric replay, "
          "cross-type and excess grant refusal, logout during real claim, distinct preflight and recovery causes", flush=True)
