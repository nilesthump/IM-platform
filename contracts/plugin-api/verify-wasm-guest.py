"""Offline conformance checks for the additive guest ABI and its v1 dependencies."""
import copy
from decimal import Decimal
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
FIXTURES = HERE.parent / "fixtures" / "wasm-guest-v1"
v1 = runpy.run_path(str(HERE / "verify.py"))
Invalid = v1["Invalid"]


def read(path):
    return json.loads(path.read_bytes(), parse_float=Decimal)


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
                       parse_float=Decimal, parse_constant=reject_constant)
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
    # The reference expectations exercise authorization before receipt lookup.
    receipts = {}
    audit = []
    for attempt in fixture["authoritySequence"]:
        source = fixture["events"][attempt["sourceEvent"]]
        actor = source["actorId"]
        request = fixture["exchanges"][attempt["exchange"]]["request"]
        call = request["call"]
        same_keys(call, source, ("pluginId", "conversationId", "version"))
        key = (call["pluginId"], call["conversationId"], call["requestId"])
        operation = {"actor": actor, "action": call["action"], "args": request["args"]}
        if not attempt["currentMember"] or not attempt["currentlyGranted"]:
            outcome = "denied"
        elif key not in receipts:
            receipts[key] = operation
            outcome = "committed"
        else:
            outcome = "replayed" if equal_json(receipts[key], operation) else "conflict"
        audit.append({"eventId": source["eventId"], "actorId": actor,
                      "pluginId": call["pluginId"], "version": call["version"],
                      "conversationId": call["conversationId"], "action": call["action"],
                      "requestId": call["requestId"], "outcome": outcome})
        assert outcome == attempt["expected"]
    assert fixture["authorityObservation"] == {"effectCount": len(receipts), "audit": audit}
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
    print("PASS guest ABI v1 documents, typed exchanges, identity, Unicode and mailbox limits")


if __name__ == "__main__":
    main()
