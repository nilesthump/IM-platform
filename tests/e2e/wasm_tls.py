"""Exercise installed BUSINESS artifacts through the public Registry and WSS messaging."""

import base64
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import uuid

from registry_tls import POST, VECTORS, check, exchange, read_path


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "contracts/fixtures/wasm-guest-v1"
GOLDEN = json.loads((FIXTURES / "golden.json").read_text(encoding="utf-8"))
CONV = GOLDEN["events"][0]["conversationId"]
PLUGIN = GOLDEN["events"][0]["pluginId"]
VERSION = GOLDEN["events"][0]["version"]
CONTROL = "00000000-0000-4000-8000-000000000099"
PERMISSIONS = ["event.message.created", "query.members", "action.plugin_state", "action.send_message"]


def request_id(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:im:wasm-e2e:" + name))


QUOTA_SPACE = request_id("quota-space")
# JSON null costs four bytes. Replacing it with "abc" adds exactly one.
STORAGE_ACTIONS = {
    "EXACT": {"op": "put", "key": "票", "value": None},
    "OVER": {"op": "put", "key": "票", "value": "abc"},
    "EVEN": {"op": "put", "key": "票", "value": None},
    "SHRINK": {"op": "put", "key": "票", "value": 1},
    "DELETE": {"op": "delete", "key": "seed"},
}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def compile_guest(wat):
    compiler = shutil.which("wat2wasm")
    if compiler is None:
        raise RuntimeError("Wasm E2E requires wat2wasm (WABT) on PATH")
    # Emscripten-based WABT launchers can truncate binary stdout after a newline.
    with tempfile.TemporaryDirectory(prefix="im-wasm-guest-") as temp:
        output = Path(temp) / "guest.wasm"
        subprocess.run([compiler, "-", "-o", str(output)], input=wat.encode(), check=True, timeout=15)
        return output.read_bytes()


def scenario_guest():
    """Use real mailbox calls; an unexpected page or Action result traps the guest."""
    segments = []
    end = 66000

    def data(raw):
        nonlocal end
        raw = raw.encode() if isinstance(raw, str) else raw
        ptr = end
        end += len(raw)
        escaped = "".join(f"\\{b:02x}" for b in raw)
        segments.append(f'(data (i32.const {ptr}) "{escaped}")')
        return f"(i32.const {ptr}) (i32.const {len(raw)})"

    def contains(marker, n="$n"):
        return f"(call $contains (local.get {n}) {data(marker)})"

    def expect(marker, n="$n"):
        return f"(if (i32.eqz {contains(marker, n)}) (then unreachable))"

    def call(document):
        return f"(local.set $n (call $exchange {data(document)}))"

    action = GOLDEN["exchanges"][2]["request"]
    send_action = copy.deepcopy(GOLDEN["exchanges"][1]["request"])
    send_action["call"]["requestId"] = request_id("guest-send")
    upper_send = dict(send_action, call=dict(send_action["call"], requestId=request_id("guest-send").upper()))
    storage = json.loads((FIXTURES / "action-storage.json").read_text(encoding="utf-8"))
    def invalid(name):
        args = storage["inputs"][name]["argsJson"].encode()
        return b'{"call":' + canonical(action["call"]) + b',"args":' + args + b'}'
    query = GOLDEN["exchanges"][0]["request"]
    # pageToken is last so that the guest can append the serialized continuation.
    query = {k: v for k, v in query.items() if k != "pageToken"} | {"pageToken": ""}
    first_page = json.dumps(query, separators=(",", ":")).encode()
    prefix = first_page[:first_page.rindex(b'""')]
    query_code = f"""
        {call(first_page)}
        {expect("query.page")} {expect('"userId"')}
        (local.set $p (call $string_value (local.get $n) {data('"nextPageToken"')}))
        (local.set $size (call $quoted_length (local.get $p) (local.get $n)))
        (if (i32.le_u (local.get $size) (i32.const 2)) (then unreachable))
        (memory.copy (i32.const 131072) (local.get $p) (local.get $size))
        (local.set $p (call $string_value (local.get $n) {data('"userId"')}))
        (memory.copy (i32.const 90000) (local.get $p) (i32.const 38))
        (call $write {data(prefix)})
        (memory.copy (i32.const {len(prefix)}) (i32.const 131072) (local.get $size))
        (i32.store8 (i32.add (i32.const {len(prefix)}) (local.get $size)) (i32.const 125))
        (local.set $n (call $host (i32.add (i32.const {len(prefix) + 1}) (local.get $size))))
        {expect("query.page")} {expect('"userId"')}
        (local.set $p (call $string_value (local.get $n) {data('"nextPageToken"')}))
        (if (i32.ne (call $quoted_length (local.get $p) (local.get $n)) (i32.const 2)) (then unreachable))
        (local.set $p (call $string_value (local.get $n) {data('"userId"')}))
        (memory.copy (i32.const 0) (local.get $p) (i32.const 38))
        (if (call $contains (i32.const 38) (i32.const 90000) (i32.const 38)) (then unreachable))
    """
    storage_code = []
    for phase, args in STORAGE_ACTIONS.items():
        header = dict(action["call"], conversationId=QUOTA_SPACE, requestId=request_id("storage-" + phase))
        reply = "limit" if phase == "OVER" else "action.committed"
        storage_code.append(f"""(if {contains("WASM_STORE_" + phase)} (then
            {call(canonical({"call": header, "args": args}))} {expect(reply)} return))""")
    # Construct the long nested member name in the mailbox. The actual KV key is short.
    long_name_code = []
    header = dict(action["call"], requestId=request_id("long-member-name"))
    for phase, value, reply in (("VALID", True, "action.committed"), ("NUL", "a\0b", "invalid")):
        doc = {"call": header, "args": {"op": "put", "key": "long-field", "value": {"MARKER": value}}}
        before, after = canonical(doc).split(b"MARKER")
        end_name = len(before) + 50001
        long_name_code.append(f"""(if {contains("WASM_LONG_" + phase)} (then
            (call $write {data(before)})
            (memory.fill (i32.const {len(before)}) (i32.const 120) (i32.const 50001))
            (memory.copy (i32.const {end_name}) {data(after)})
            (local.set $n (call $host (i32.const {end_name + len(after)})))
            {expect(reply)} return))""")
    handler = f"""
      (func (export "im_v1_event") (param $n i32) (local $p i32) (local $size i32)
        (local $revoke i32)
        (if {contains("WASM_GROW")} (then (drop (memory.grow (i32.const 2))) return))
        {''.join(storage_code)}
        {''.join(long_name_code)}
        (if {contains("WASM_PAGES")} (then {query_code} return))
        (if {contains("WASM_SEND")} (then
            {call(canonical(upper_send))} {expect("action.committed")} {expect(upper_send["call"]["requestId"])}
            {call(canonical(send_action))} {expect("action.committed")} {expect(send_action["call"]["requestId"])} return))
        (if {contains("WASM_INVALID")} (then
            {call(invalid("nested-name-nul"))} {expect("invalid")}
            {call(invalid("too-large"))} {expect("invalid")} return))
        (local.set $revoke {contains("WASM_REVOKE")})
        (if (i32.or (local.get $revoke) {contains("WASM_RETRY")}) (then
            {call(canonical(action))} {expect("action.committed")}
            {call(canonical(action))}
            (if (local.get $revoke) (then {expect("denied")}) (else {expect("action.committed")})))))"""
    module = """
    (module
      (import "im_v1" "call" (func $host (param i32) (result i32)))
      (memory (export "memory") 3)
      (global (export "im_v1_mailbox") i32 (i32.const 0))
      (func $write (param $ptr i32) (param $size i32)
        (memory.copy (i32.const 0) (local.get $ptr) (local.get $size)))
      (func $exchange (param $ptr i32) (param $size i32) (result i32)
        (call $write (local.get $ptr) (local.get $size)) (call $host (local.get $size)))
      ;; Search the length-delimited mailbox. Return the end of the match or zero.
      (func $contains (param $n i32) (param $ptr i32) (param $size i32) (result i32)
        (local $i i32) (local $j i32)
        (block $end (loop $outer
          (br_if $end (i32.gt_u (i32.add (local.get $i) (local.get $size)) (local.get $n)))
          (local.set $j (i32.const 0))
          (block $mismatch (loop $inner
            (if (i32.eq (local.get $j) (local.get $size))
              (then (return (i32.add (local.get $i) (local.get $j)))))
            (br_if $mismatch (i32.ne
              (i32.load8_u (i32.add (local.get $i) (local.get $j)))
              (i32.load8_u (i32.add (local.get $ptr) (local.get $j)))))
            (local.set $j (i32.add (local.get $j) (i32.const 1))) (br $inner)))
          (local.set $i (i32.add (local.get $i) (i32.const 1))) (br $outer)))
        (i32.const 0))
      (func $string_value (param $n i32) (param $key i32) (param $size i32) (result i32)
        (local $p i32)
        (local.set $p (call $contains (local.get $n) (local.get $key) (local.get $size)))
        (if (i32.eqz (local.get $p)) (then unreachable))
        (loop $scan
          (if (i32.ge_u (local.get $p) (local.get $n)) (then unreachable))
          (if (i32.eq (i32.load8_u (local.get $p)) (i32.const 34)) (then (return (local.get $p))))
          (local.set $p (i32.add (local.get $p) (i32.const 1))) (br $scan))
        unreachable)
      (func $quoted_length (param $start i32) (param $n i32) (result i32)
        (local $p i32) (local $b i32) (local.set $p (local.get $start))
        (loop $scan
          (local.set $p (i32.add (local.get $p) (i32.const 1)))
          (if (i32.ge_u (local.get $p) (local.get $n)) (then unreachable))
          (local.set $b (i32.load8_u (local.get $p)))
          (if (i32.eq (local.get $b) (i32.const 34)) (then
            (return (i32.add (i32.sub (local.get $p) (local.get $start)) (i32.const 1)))))
          (if (i32.eq (local.get $b) (i32.const 92)) (then
            (local.set $p (i32.add (local.get $p) (i32.const 1))))) (br $scan))
        unreachable)
    """
    check(end < 90000, "guest constants overlap the page-token scratch space")
    return compile_guest(module + "".join(segments) + handler + ")")


def signed_business(plugin, module, permissions):
    package = copy.deepcopy(VECTORS["business"]["request"]["package"])
    manifest = package["manifest"]
    manifest.update(pluginId=plugin, permissions=["ui.panel", *permissions])
    if permissions == PERMISSIONS:
        manifest["capabilities"] += ["queries", "actions"]
    for file in package["files"]:
        if file["role"] == "BACKEND":
            file["sha256"] = hashlib.sha256(module).hexdigest()
    for payload in package["payloads"]:
        if payload["path"] == manifest["backendEntry"]:
            payload["base64"] = base64.b64encode(module).decode()
    # RFC 8032 section 7.1, the same public test vector used by registry_sign.mjs.
    sign = """
        const {createPrivateKey, sign} = require('node:crypto');
        const seed = '9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60';
        const key = createPrivateKey({format:'der', type:'pkcs8',
          key:Buffer.from('302e020100300506032b657004220420'+seed,'hex')});
        process.stdout.write(sign(null, require('node:fs').readFileSync(0), key).toString('base64'));
    """
    signed = canonical({"files": package["files"], "manifest": manifest})
    package["signature"] = subprocess.check_output(["node", "-e", sign], input=signed, timeout=10).decode()
    return {"requestId": request_id(plugin), "package": package,
            "packageHash": hashlib.sha256(canonical(package)).hexdigest()}


def socket_for(bind, token):
    ws, ack = bind(token)
    check(ack["payload"]["status"] == "bound", "Wasm E2E member failed to bind")
    return ws


def send(sender, receiver, conversation, text, name, actor, guest_messages=None):
    rid = request_id(name)
    content = {"kind": "TEXT", "text": text}
    start = time.monotonic()
    sender.send({"protocolVersion": "1.0", "type": "message.send", "requestId": rid,
                 "payload": {"conversationId": conversation, "content": content}})
    ack = sender.read()
    check(ack["type"] == "message.ack" and ack["requestId"] == rid
          and ack["payload"]["status"] == "committed"
          and ack["payload"]["conversationId"] == conversation, f"missing ACK for {name}: {ack}")
    message = receiver.read()
    if guest_messages is not None:
        second = receiver.read()
        if message["requestId"] != rid:
            message, second = second, message
        guest_messages.append(second)
    expected = {key: ack["payload"][key] for key in ("conversationId", "seq", "createdAt", "messageId")}
    expected.update(senderId=actor, content=content)
    check(message["type"] == "message.created" and message["requestId"] == rid
          and message["payload"] == expected, f"delivery differs for {name}: {message}")
    return ack["payload"]["messageId"], time.monotonic() - start


def exercise(profile, port, context, sql, call, bind, change_core, users, tokens, direct):
    actor, peer, owner = users
    primary = signed_business(PLUGIN, scenario_guest(), PERMISSIONS)
    check(primary["packageHash"] == "11d8dd59322b0d8e6bf195d8a7354e34645986fb0a685826466d2bf9a6ad596b",
          "signed E2E artifact differs from the shared fixed input")
    control = signed_business(CONTROL, compile_guest("""
        (module (memory (export "memory") 1)
         (global (export "im_v1_mailbox") i32 (i32.const 0))
         (func (export "im_v1_event") (param i32)))"""), ["event.message.created"])
    cases = [(primary, 0), (control, 0), (VECTORS["declarative"]["request"], 0),
             (VECTORS["custom"]["request"], 1)]
    change_core(True)
    try:
        for req, publisher in cases:
            manifest = req["package"]["manifest"]
            plugin, key = manifest["pluginId"], manifest["signerKey"]
            sql(f"""INSERT INTO registry_publishers(plugin_id,publisher_id,public_key)
                VALUES ('{plugin}','{users[publisher]}',decode('{key}','base64')) ON CONFLICT DO NOTHING""")
            status, receipt = exchange(port, context, "POST", POST, tokens[publisher], req)
            check(status == 201 and receipt["pluginId"] == plugin and receipt["version"] == VERSION
                  and receipt["packageHash"] == req["packageHash"] and receipt["result"] == "VERIFIED",
                  f"Registry failed to register {plugin}: {status} {receipt}")
    finally:
        change_core(False)

    # Lifecycle installation is a separate task. Seed only the trusted inputs
    # consumed by normal dispatch. The guest identity and signed bytes stay fixed.
    def create_space(space):
        sql(f"""INSERT INTO conversations(conversation_id,kind,created_by,group_create_request_id)
                VALUES ('{space}','GROUP','{owner}','{request_id("create-" + space)}');
                INSERT INTO conversation_members(conversation_id,user_id,role)
                VALUES ('{space}','{actor}','MEMBER'),('{space}','{owner}','OWNER')""")

    def install(space, req, publisher, grants):
        plugin = req["package"]["manifest"]["pluginId"]
        sql(f"""INSERT INTO registry_version_access(plugin_id,version,publisher_id,approved_by)
                VALUES ('{plugin}','{VERSION}','{users[publisher]}','{owner}')
                ON CONFLICT(plugin_id,version) DO UPDATE SET approved_by=excluded.approved_by;
                INSERT INTO registry_grants(actor_id,conversation_id,plugin_id,version,purpose,granted,invited,consented)
                SELECT '{actor}','{space}','{plugin}','{VERSION}',p,true,p='TEST',p='TEST'
                FROM unnest(ARRAY['PUBLIC','TEST']) p;
                INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status,grants)
                VALUES ('{space}','{plugin}','{VERSION}','ENABLED','{json.dumps(grants)}')""")

    def granted(permissions):
        return {"grantFormat": "1", "pluginVersion": VERSION, "purpose": "PUBLIC",
                "permissions": permissions}

    space = CONV
    create_space(space)
    for req, publisher in cases:
        manifest = req["package"]["manifest"]
        grants = ({"permissions": PERMISSIONS} if manifest["pluginId"] == PLUGIN else
                  granted(manifest["permissions"]))
        install(space, req, publisher, grants)

    sender, receiver = socket_for(bind, tokens[0]), socket_for(bind, tokens[2])
    instance = f"conversation_id='{CONV}' AND plugin_id='{PLUGIN}'"
    grant_row = f"{instance} AND actor_id='{actor}' AND version='{VERSION}' AND purpose='PUBLIC'"

    def emit(text, name, guest_messages=None):
        mid, _ = send(sender, receiver, space, text, name, actor, guest_messages)
        eid = sql(f"""SELECT s.event_id FROM wasm_event_sources s JOIN outbox_events o USING(event_id)
                  WHERE s.conversation_id='{space}' AND s.actor_id='{actor}'
                    AND o.event_type='message.created' AND o.message_id='{mid}'""")
        return str(uuid.UUID(eid))

    def outcome(eid, plugin):
        return sql(f"""SELECT outcome FROM wasm_execution_results WHERE conversation_id='{space}'
                       AND event_id='{eid}' AND plugin_id='{plugin}' AND version='{VERSION}'""")

    def expect_result(eid, plugin, expected):
        until = time.monotonic() + 25
        while True:
            actual = outcome(eid, plugin)
            if actual or time.monotonic() >= until:
                check(actual == expected, f"{profile} event {eid} plugin {plugin}: expected {expected}, got {actual!r}")
                return
            time.sleep(.08)

    def run(text, name, expected="success", guest_messages=None):
        eid = emit(text, name, guest_messages)
        expect_result(eid, PLUGIN, expected)
        return eid

    def audit(eid, expected, action="plugin_state", rid=GOLDEN["exchanges"][2]["request"]["call"]["requestId"]):
        rows = sql(f"""SELECT version,action,request_id,outcome FROM wasm_action_attempts
                   WHERE {instance} AND event_id='{eid}' ORDER BY attempt_id""").splitlines()
        prefix = f"{VERSION}|{action}|{rid}|"
        check(all(row.startswith(prefix) for row in rows), f"{profile} audit identity differs: {rows}")
        outcomes = [row.removeprefix(prefix) for row in rows]
        check(outcomes[:len(expected)] == expected, f"{profile} per-attempt audit differs: {outcomes}")
        # The completed guest fixes the minimum number and order of calls.
        # Redelivery can replay a receipt or repeat the same storage refusal.
        # Revocation in the first replay's transaction prevents a new claim.
        extra = outcomes[len(expected):]
        if extra:
            retry = {"committed": "replayed", "limit": "limit", "invalid": "invalid"}.get(expected[0])
            check(retry is not None and all(outcome == retry for outcome in extra),
                  f"{profile} unexpected additional audits for {eid}: {outcomes}")
            print(f"{profile} {eid} {action}: {len(outcomes)} audits, {len(extra)} additional {retry}",
                  flush=True)

    def state(expected):
        actual = sql(f"SELECT status,consecutive_violations FROM plugin_instances WHERE {instance}")
        check(actual == expected, f"{profile} instance state {actual!r}, expected {expected!r}")

    legacy = emit("WASM_IDLE", "legacy")
    expect_result(legacy, CONTROL, "success")
    check(outcome(legacy, PLUGIN) == "" and
          json.loads(sql(f"SELECT grants FROM plugin_instances WHERE {instance}")) == {"permissions": PERMISSIONS},
          "legacy grants changed or conferred execution authority")
    sql(f"UPDATE plugin_instances SET grants='{json.dumps(granted(PERMISSIONS))}' WHERE {instance}")
    run("WASM_PAGES", "granted-pages")
    guest_messages = []
    sent = run("WASM_SEND", "guest-send-event", guest_messages=guest_messages)
    guest_rid = request_id("guest-send")
    audit(sent, ["committed", "replayed"], "send_message", guest_rid)
    delivery = guest_messages[0]
    text = GOLDEN["exchanges"][1]["request"]["args"]["text"]
    check(delivery["type"] == "message.created" and delivery["payload"]["senderId"] == actor
          and delivery["payload"]["conversationId"] == space
          and delivery["payload"]["content"] == {"kind": "TEXT", "text": text}, "guest TEXT delivery differs")
    mid = str(uuid.UUID(delivery["payload"]["messageId"]))
    check(sql(f"""SELECT count(*) FROM wasm_action_receipts r JOIN messages m ON m.server_message_id=r.message_id
              JOIN outbox_events o ON o.message_id=m.server_message_id AND o.event_type='message.created'
              JOIN wasm_event_sources s ON s.event_id=o.event_id AND s.actor_id=m.sender_id
              WHERE r.event_id='{sent}' AND r.request_id='{guest_rid}' AND r.action='send_message'
                AND r.plugin_id='{PLUGIN}' AND r.conversation_id='{space}' AND m.conversation_id='{space}'
                AND m.server_message_id='{mid}' AND m.sender_id='{actor}' AND m.text_body='{text}'""") == "1"
          and sql(f"SELECT count(*) FROM messages WHERE conversation_id='{space}' AND text_body='{text}'") == "1",
          "guest send retry did not produce exactly one durable TEXT and one Outbox event")
    # A plugin-originated TEXT can also be pushed to the actor's sockets.
    # Start the next independent exchange after observing its receipt and fan-out.
    sender.close()
    sender = socket_for(bind, tokens[0])
    audit(run("WASM_RETRY", "granted-retry"), ["committed", "replayed"])
    audit(run("WASM_INVALID", "invalid-storage"), ["invalid", "invalid"])
    audit(run("WASM_LONG_VALID", "long-field-committed"), ["committed"], rid=request_id("long-member-name"))
    audit(run("WASM_LONG_NUL", "long-field-invalid"), ["invalid"], rid=request_id("long-member-name"))
    state("ENABLED|0")

    # Revoke only PUBLIC at the first replay's actual transaction boundary.
    # The second guest call reuses the identical immutable event, Action and key.
    sql(f"""CREATE FUNCTION e2e_wasm_revoke() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN UPDATE registry_grants SET granted=false WHERE {grant_row}; RETURN NEW; END $$;
            CREATE TRIGGER e2e_wasm_revoke AFTER INSERT ON wasm_action_attempts
            FOR EACH ROW WHEN (NEW.plugin_id='{PLUGIN}' AND NEW.conversation_id='{CONV}'
                               AND NEW.outcome='replayed') EXECUTE FUNCTION e2e_wasm_revoke()""")
    try:
        audit(run("WASM_REVOKE", "revoke-during-retry"), ["replayed", "denied"])
    finally:
        sql("DROP TRIGGER e2e_wasm_revoke ON wasm_action_attempts; DROP FUNCTION e2e_wasm_revoke()")
    check(sql(f"SELECT count(*) FROM wasm_action_receipts WHERE {instance}") == "3" and
          sql(f"SELECT count(*) FROM plugin_kv WHERE {instance}") == "2" and
          sql(f"SELECT value FROM plugin_kv WHERE {instance} AND key='票'") == "null" and
          sql(f"""SELECT value = jsonb_build_object(repeat('x',50001),true)
                  FROM plugin_kv WHERE {instance} AND key='long-field'""") == "t",
          "unexpected receipt or private state after replay, storage refusal or revocation")
    for purpose, expected in (("PUBLIC", 403), ("TEST", 200)):
        path = read_path(CONV, PLUGIN, VERSION, request_id(purpose), purpose)
        status, body = exchange(port, context, "GET", path, tokens[0])
        check(status == expected, f"{purpose} Registry fetch after revocation: {status}")
        if status == 200:
            check(body["packageHash"] == primary["packageHash"], "TEST returned different package")
    revoked = emit("WASM_IDLE", "public-revoked")
    expect_result(revoked, CONTROL, "success")
    check(outcome(revoked, PLUGIN) == "", "TEST eligibility substituted for revoked PUBLIC purpose")
    # Exercise quota isolation in a second installed instance of the same bytes.
    # PUBLIC remains revoked in the first space throughout.
    space = QUOTA_SPACE
    instance = f"conversation_id='{space}' AND plugin_id='{PLUGIN}'"
    create_space(space)
    install(space, primary, 0, granted(["event.message.created", "action.plugin_state"]))
    install(space, control, 0, granted(["event.message.created"]))

    cap = 4 * 1024 * 1024
    # The seed row costs 4 key bytes plus two JSON quotes plus its ASCII content.
    # Leave exactly 7 bytes for the three UTF-8 bytes of 票 and four of JSON null.
    payload_size = cap - 4 - 2 - 7
    sql(f"""INSERT INTO plugin_kv(conversation_id,plugin_id,key,value,schema_version)
            VALUES ('{space}','{PLUGIN}','seed',to_jsonb(repeat('x',{payload_size})),1)""")
    usage = f"SELECT sum(octet_length(key)+octet_length(value::text)) FROM plugin_kv WHERE {instance}"

    def storage_step(phase, name, size, value):
        denied = phase == "OVER"
        eid = run("WASM_STORE_" + phase, name, "limit" if denied else "success")
        rid = request_id("storage-" + phase)
        audit(eid, ["limit" if denied else "committed"], rid=rid)
        count = sql(f"SELECT count(*) FROM wasm_action_receipts WHERE {instance} AND request_id='{rid}'")
        actual = sql(f"SELECT value::text FROM plugin_kv WHERE {instance} AND key='票'")
        check(count == ("0" if denied else "1") and actual == value and int(sql(usage)) == size,
              f"{profile} storage {name}: receipts={count}, value={actual}, expected {size} bytes")

    check(int(sql(usage)) == cap - 7, "fixture usage before the boundary put")
    storage_step("EXACT", "storage-at-cap", cap, "null")
    state("ENABLED|0")
    storage_step("OVER", "storage-above-cap", cap, "null")
    state("ENABLED|1")
    # Pre-existing state may be over quota. Authorized operations can hold
    # usage steady, reduce it while still over, or delete their private state.
    sql(f"UPDATE plugin_kv SET value=to_jsonb(repeat('x',{payload_size + 10})) WHERE {instance} AND key='seed'")
    storage_step("OVER", "storage-legacy-growth", cap + 10, "null")
    state("ENABLED|2")
    storage_step("EVEN", "storage-legacy-equal", cap + 10, "null")
    state("ENABLED|0")
    storage_step("SHRINK", "storage-legacy-shrink", cap + 7, "1")
    storage_step("DELETE", "storage-legacy-delete", 4, "1")
    state("ENABLED|0")

    run("WASM_GROW", "initial-growth", "limit")
    state("ENABLED|1")
    run("WASM_IDLE", "reset-growth")
    state("ENABLED|0")
    for n in (1, 2):
        run("WASM_GROW", f"growth-{n}", "limit")
        state(f"ENABLED|{n}")
    notice_floor = int(sql("SELECT coalesce(max(cursor_id),0) FROM user_sync_events"))
    peer_sender, peer_receiver = socket_for(bind, tokens[1]), socket_for(bind, tokens[3])
    started = threading.Event()

    def ordinary_im():
        samples = []
        for n in range(24):
            start = time.monotonic()
            _, duration = send(peer_sender, peer_receiver, direct, "independent TEXT", f"parallel-im-{n}", peer)
            samples.append((start, start + duration))
            started.set()
            time.sleep(.025)
        return samples

    with ThreadPoolExecutor(max_workers=1) as pool:
        concurrent = pool.submit(ordinary_im)
        if not started.wait(10):
            concurrent.result(timeout=1)
            raise AssertionError("independent WSS messaging did not start")
        start = time.monotonic()
        run("WASM_GROW", "growth-3", "limit")
        end = time.monotonic()
        state("AUTO_DISABLED|3")
        intervals = concurrent.result(timeout=30)
    check(any(a < end and b > start for a, b in intervals), "no independent WSS delivery during third invocation")
    latencies = [b - a for a, b in intervals]
    p95_ms = 1000 * sorted(latencies)[math.ceil(len(latencies) * .95) - 1]
    rids = [request_id(f"parallel-im-{i}") for i in range(24)]
    keys = ",".join(f"'{rid}'" for rid in rids)
    durable = sql(f"""SELECT m.request_id FROM messages m JOIN outbox_events o ON o.message_id=m.server_message_id
                  AND o.conversation_id=m.conversation_id AND o.event_type='message.created'
                  WHERE m.conversation_id='{direct}' AND m.sender_id='{peer}' AND m.request_id IN ({keys})
                    AND m.kind='TEXT' AND m.text_body='independent TEXT'""").splitlines()
    check(sorted(durable) == sorted(rids), "independent WSS ACK+delivery missing matching durable TEXT/Outbox")
    disabled = emit("WASM_IDLE", "disabled")
    expect_result(disabled, CONTROL, "success")
    check(outcome(disabled, PLUGIN) == "", "disabled instance still ran")

    notices = sql(f"""SELECT s.user_id,o.event_id FROM user_sync_events s JOIN outbox_events o
                  ON o.event_id=(s.payload->>'eventId')::uuid AND o.payload->'event'=s.payload
                  AND o.aggregate_id=s.user_id AND o.payload->>'userId'=s.user_id::text
                  WHERE s.cursor_id>{notice_floor} AND s.event_type='plugin.changed'
                    AND o.event_type=s.event_type""").splitlines()
    check(len(notices) == 1 and notices[0].split("|")[0] == owner, f"Owner notice differs: {notices}")
    check(sql(f"SELECT count(*) FROM user_sync_events WHERE cursor_id>{notice_floor} AND event_type='plugin.changed'") == "1",
          "extra or unmatched Owner notification")
    notice_id = notices[0].split("|")[1]
    sync = {"syncVersion": "1.0", "type": "sync.user.request", "requestId": request_id("owner-notice"),
            "cursor": "0", "limit": 100}
    status, page = call("POST", "/v1/sync/user", sync, token=tokens[2])
    check(status == 200 and [e["kind"] for e in page["events"] if e["eventId"] == notice_id] == ["plugin.changed"],
          "Owner could not retrieve the durable plugin.changed event")

    ui_plugins = [case[0]["package"]["manifest"]["pluginId"] for case in cases[2:]]
    ui_scope = f"conversation_id='{CONV}' AND plugin_id IN ('{ui_plugins[0]}','{ui_plugins[1]}')"
    check(sql(f"SELECT count(*) FROM wasm_execution_results WHERE event_id='{revoked}' AND plugin_id='{PLUGIN}'") == "0",
          "revoked PUBLIC dispatch ran later while only TEST qualified")
    for table in ("wasm_execution_results", "wasm_action_receipts", "wasm_action_attempts"):
        check(sql(f"SELECT count(*) FROM {table} WHERE {ui_scope}") == "0", f"pure UI produced {table}")
    print(f"PASS Wasm {profile} signed BUSINESS {primary['packageHash']}; "
          f"pages, grant replacement, reauthorized retry, denied/invalid audit, "
          f"4 MiB storage boundary and legacy recovery, memory limit/reset/third disable, Owner Sync, pure UI; "
          f"{len(latencies)} independent WSS ACK+delivery samples (ms), P95={p95_ms:.2f}: "
          f"{[round(latency * 1000, 2) for latency in latencies]}", flush=True)
