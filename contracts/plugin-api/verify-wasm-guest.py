"""Offline conformance checks for the additive guest ABI and its v1 dependencies."""
import copy
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parent / "fixtures" / "wasm-guest-v1"
v1 = runpy.run_path(str(HERE / "verify.py"))
Invalid = v1["Invalid"]


def read(path):
    return json.loads(path.read_bytes(), parse_int=integer_token, parse_float=decimal_token)


# JSON syntax accepts exponents wider than Decimal's implementation. Within one
# mailbox a nonzero coefficient cannot bring such an exponent into jsonb range.
OUTSIDE_NUMERIC_RANGE = object()


def decimal_token(token):
    try:
        return Decimal(token)
    except InvalidOperation:
        coefficient, separator, _ = token.lower().partition("e")
        if not separator:
            raise
        return Decimal(0) if Decimal(coefficient).is_zero() else OUTSIDE_NUMERIC_RANGE


def integer_token(token):
    # Keep native ints for the bounded integer fields in the ABI schema.
    return int(token) if len(token) <= 20 else Decimal(token)


def storage_representable(value):
    if value is OUTSIDE_NUMERIC_RANGE:
        return False
    if isinstance(value, str):
        return "\0" not in value
    if isinstance(value, dict):
        return all(storage_representable(k) and storage_representable(v) for k, v in value.items())
    if isinstance(value, list):
        return all(storage_representable(item) for item in value)
    if isinstance(value, Decimal) and not value.is_zero():
        digits = value.as_tuple()
        excess_places = -16383 - digits.exponent
        return (value.adjusted() < 131072
                and (excess_places <= 0 or not any(digits.digits[-excess_places:])))
    return True  # null, booleans, zero and bounded native integers


def strict_message(data, capacity):
    if not 0 < len(data) <= capacity:
        raise Invalid("invalid mailbox message length")
    def pairs(entries):
        result = {}
        for name, value in entries:
            if name in result:
                raise Invalid("duplicate key")
            result[name] = value
        return result

    def reject_constant(name):
        raise Invalid(f"invalid number {name}")

    def scalars(value):
        if isinstance(value, str):
            value.encode("utf-8", errors="strict")
        elif isinstance(value, dict):
            for key, item in value.items():
                scalars(key)
                scalars(item)
        elif isinstance(value, list):
            for item in value:
                scalars(item)

    value = json.loads(data.decode("utf-8"), object_pairs_hook=pairs,
                       parse_int=integer_token, parse_float=decimal_token, parse_constant=reject_constant)
    if not isinstance(value, dict):
        raise Invalid("mailbox root must be an object")
    scalars(value)
    return value


def equal_json(left, right):
    """Compare JSON values as jsonb does, including nested booleans and numbers."""
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, dict):
        return (isinstance(right, dict) and left.keys() == right.keys()
                and all(equal_json(value, right[key]) for key, value in left.items()))
    if isinstance(left, list):
        return (isinstance(right, list) and len(left) == len(right)
                and all(equal_json(a, b) for a, b in zip(left, right)))
    return left == right


def linked_schema():
    """Resolve only these two exact versioned contract documents for the v1 oracle."""
    root = read(HERE / "wasm-guest-v1.schema.json")
    dependencies = {"v1.schema.json": "plugin_", "../websocket/sync-v1.schema.json": "sync_"}

    def link(node, local_prefix=""):
        if isinstance(node, list):
            return [link(part, local_prefix) for part in node]
        if not isinstance(node, dict):
            return node
        result = {key: link(value, local_prefix) for key, value in node.items()}
        if "$ref" in result:
            path, definition = result["$ref"].split("#/$defs/")
            prefix = dependencies[path] if path else local_prefix
            result["$ref"] = "#/$defs/" + prefix + definition
        return result

    root = link(root)
    for path, prefix in dependencies.items():
        for name, value in read(HERE / path)["$defs"].items():
            root["$defs"][prefix + name] = link(value, prefix)
    v1["lint"](root, root)
    return root


def expect_rejected(function, *args):
    try:
        function(*args)
    except (Invalid, UnicodeError, json.JSONDecodeError):
        return
    raise AssertionError("unexpected acceptance")


def main():
    schema = linked_schema()
    fixture = read(FIXTURES / "golden.json")
    descriptor = read(HERE / "wasm-guest-v1.json")
    capacity = descriptor["mailbox"]["capacityBytes"]
    assert capacity == 65536 and descriptor["memory"]["maxPages"] == 4

    def document(kind, data):
        v1["validate"](data, schema["$defs"][kind], schema)

    def same_keys(left, right, names):
        if any(left[key] != right[key] for key in names):
            raise Invalid("mismatched identity")

    def exchange(event, request, result):
        document("Request", request)
        document("Result", result)
        call = request.get("call", request)
        same_keys(call, event, ("pluginId", "conversationId", "version"))
        if call["type"] == "action" and not storage_representable(request["args"]):
            if result["type"] != "rejected" or result["reason"] not in ("denied", "invalid"):
                raise Invalid("unrepresentable arguments require an audited denial or invalid refusal")
        if result["type"] == "rejected":
            return
        if call["type"] == "query":
            if result["type"] != "query.page":
                raise Invalid("missing query page")
            same_keys(call, result, ("pluginId", "conversationId", "version", "query"))
            for row in result["items"]:
                if call["query"] == "conversation":
                    same_keys(row, event, ("conversationId",))
                if call["query"] == "friendship" and row["peerUserId"] == event["actorId"]:
                    raise Invalid("a direct friendship peer must differ from the initiating member")
            if (result["requestPageToken"] != call["pageToken"]
                    or len(result["items"]) > call["pageSize"]
                    or (result["hasMore"] and (not result["items"] or not result["nextPageToken"]
                                               or result["nextPageToken"] == call["pageToken"]))
                    or (not result["hasMore"] and result["nextPageToken"])):
                raise Invalid("invalid continuation")
        else:
            required = "MessageCommitted" if call["action"] == "send_message" else "ActionCommitted"
            document(required, result)
            same_keys(call, result, ("requestId",))

    versions = fixture["registeredArtifactVersions"]
    registry_version = read(HERE / "registry-v2.schema.json")["$defs"]["Version"]
    for version in versions:
        assert len(version) <= registry_version["maxLength"] and re.fullmatch(registry_version["pattern"], version)
    assert len({event["eventId"] for event in fixture["events"]}) == len(fixture["events"])
    for event in fixture["events"]:
        document("Event", event)
        assert event["version"] in versions
        if event["event"] == "message.created":
            same_keys(event, event["payload"], ("conversationId",))
            assert event["actorId"] == event["payload"]["senderId"]
    for item in fixture["exchanges"]:
        exchange(fixture["events"][item.get("sourceEvent", 0)], item["request"], item["result"])
    triggering_message = fixture["events"][0]["payload"]
    sent = fixture["exchanges"][1]["result"]
    assert sent["messageId"] != triggering_message["messageId"] and sent["seq"] > triggering_message["seq"]

    def action_attempt(source, request, authorized, receipts, audit):
        actor = source["actorId"]
        call = request["call"]
        same_keys(call, source, ("pluginId", "conversationId", "version"))
        key = (call["pluginId"], call["conversationId"], call["requestId"])
        operation = {"actor": actor, "action": call["action"], "args": request["args"]}
        if not authorized:
            outcome = "denied"
        elif not storage_representable(request["args"]):
            outcome = "invalid"
        elif key not in receipts:
            receipts[key] = operation
            outcome = "committed"
        else:
            outcome = "replayed" if equal_json(receipts[key], operation) else "conflict"
        audit.append({"eventId": source["eventId"], "actorId": actor,
                      "pluginId": call["pluginId"], "version": call["version"],
                      "conversationId": call["conversationId"], "action": call["action"],
                      "requestId": call["requestId"], "outcome": outcome})
        return outcome

    receipts, audit = {}, []
    for attempt in fixture["authoritySequence"]:
        source = fixture["events"][attempt["sourceEvent"]]
        request = fixture["exchanges"][attempt["exchange"]]["request"]
        authorized = attempt["currentMember"] and attempt["currentlyGranted"]
        assert action_attempt(source, request, authorized, receipts, audit) == attempt["expected"]
    assert fixture["authorityObservation"] == {"effectCount": len(receipts), "audit": audit}
    storage = read(FIXTURES / "action-storage.json")
    requests = {}
    for name, case in storage["inputs"].items():
        call = dict(fixture["exchanges"][1]["request"]["call"], action=case["action"])
        raw = '{"call":' + json.dumps(call) + ',"args":' + case["argsJson"] + '}'
        requests[name] = strict_message(raw.encode("utf-8"), capacity)
        document("Request", requests[name])
    for name, case in storage["inputs"].items():
        if "storageAs" in case:
            assert equal_json(requests[name]["args"], requests[case["storageAs"]]["args"])
    bad_text = requests["text-nul"]
    source = fixture["events"][0]
    expect_rejected(exchange, source, bad_text, fixture["exchanges"][1]["result"])
    for reason in ("conflict", "limit", "unavailable_slot"):
        expect_rejected(exchange, source, bad_text, {"type": "rejected", "reason": reason})
    for sequence in storage["sequences"]:
        receipts, audit = {}, []
        for attempt in sequence["attempts"]:
            request = requests[attempt["input"]]
            outcome = action_attempt(fixture["events"][0], request, attempt["authorized"], receipts, audit)
            assert outcome == attempt["expected"], attempt
            if outcome in ("invalid", "denied", "conflict"):
                exchange(fixture["events"][0], request, {"type": "rejected", "reason": outcome})
        assert [row["outcome"] for row in audit] == [step["expected"] for step in sequence["attempts"]]
        assert len(receipts) == sequence["effects"]

    # Use raw tokens to cover legal mailbox-sized integers and exponents
    # beyond the host language's default int/decimal conversion limits.
    for token, expected in [("9" * 5000, True), ("1e" + "9" * 5000, False),
                            ("0e-" + "9" * 5000, True)]:
        args = strict_message(('{"value":' + token + '}').encode(), capacity)
        assert storage_representable(args) == expected

    for item in fixture["invalidDocuments"]:
        expect_rejected(document, item["root"], item["value"])
    query = fixture["exchanges"][0]
    event = fixture["events"][0]
    queries = {item["request"]["query"]: item for item in fixture["exchanges"]
               if item["request"].get("type") == "query"}
    assert set(queries) == {"conversation", "members", "messages", "friendship"}
    for kind, item in queries.items():
        page = item["result"]
        row, = page["items"]
        expect_rejected(document, "Result", dict(page, items=[{}]))
        expect_rejected(document, "Result", dict(page, items=[dict(row, unlistedField="unexpected")]))
        for other_kind, other in queries.items():
            if kind != other_kind:
                expect_rejected(document, "Result", dict(page, items=other["result"]["items"]))
                expect_rejected(exchange, event, item["request"], other["result"])
    conversation = queries["conversation"]
    wrong_space = dict(conversation["result"]["items"][0], conversationId=event["actorId"])
    expect_rejected(exchange, event, conversation["request"], dict(conversation["result"], items=[wrong_space]))
    friendship = queries["friendship"]
    expect_rejected(exchange, event, friendship["request"],
                    dict(friendship["result"], items=[{"peerUserId": event["actorId"]}]))
    expect_rejected(exchange, event, dict(query["request"], pluginId=event["actorId"]), query["result"])
    expect_rejected(exchange, event, query["request"], dict(query["result"], hasMore=True, items=[]))
    action = fixture["exchanges"][1]
    expect_rejected(exchange, event, action["request"], dict(action["result"], requestId=event["eventId"]))

    for data in (b'', b'{} {}', b'{"a":{"x":1,"x":2}}', b'{"n":Infinity}', b'{"x":"\xff"}',
                 b'\xef\xbb\xbf{}', br'{"x":"\ud800"}', b'[]', b' ' * capacity + b'{}'):
        expect_rejected(strict_message, data, capacity)
    assert strict_message(b'{}' + b' ' * (capacity - 2), capacity) == {}
    largest = copy.deepcopy(event)
    largest["payload"]["content"]["text"] = "\U0001f642" * 4096
    document("Event", largest)
    data = json.dumps(largest, ensure_ascii=True).encode("utf-8")
    assert strict_message(data, capacity) == largest
    print("PASS guest ABI v1 documents, typed exchanges, identity, Action storage and replay, Unicode and mailbox limits")


if __name__ == "__main__":
    main()
