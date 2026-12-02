"""Check the persisted instance grant format and its purpose/permission vectors."""
import json
from pathlib import Path
import runpy

HERE = Path(__file__).resolve().parent
V1 = runpy.run_path(str(HERE / "verify.py"))
POLICY = V1["POLICY"]


def read(path):
    return json.loads(path.read_bytes())


def schema_for_verification():
    schema = read(HERE / "instance-grants-v1.schema.json")
    registry = read(HERE / "registry-v2.schema.json")["$defs"]
    # The repository's offline v1 validator only follows local references.
    # Resolve the two published Registry references without network access.
    props = schema["properties"]
    assert props["purpose"] == {"$ref": "registry-v2.schema.json#/$defs/Purpose"}
    assert props["permissions"]["items"] == {
        "$ref": "registry-v2.schema.json#/$defs/BUSINESS/properties/permissions/items"
    }
    props["purpose"] = registry["Purpose"]
    props["permissions"]["items"] = registry["BUSINESS"]["properties"]["permissions"]["items"]
    V1["lint"](schema, schema)
    return schema


def recognized(stored, schema):
    try:
        V1["validate"](stored, schema, schema)
    except V1["Invalid"]:
        # An unrecognized column value carries no execution authority.
        return False
    return True


def operation_granted(stored, fixture, case):
    manifest = fixture["manifest"]
    surface, name, *slot = case["operation"]
    mapping = {"event.subscribe": "permissionForEvent", "query": "permissionForQuery",
               "action": "permissionForAction"}
    required = {POLICY[mapping[surface]][name]}
    capabilities = case.get("capabilities", manifest["capabilities"])
    if surface == "action" and name == "ui":
        slot_name, = slot
        if slot_name not in manifest["slots"] or "ui" not in capabilities:
            return False
        required.add(POLICY["permissionForSlot"][slot_name])
    elif slot:
        raise ValueError("unexpected slot in contract fixture")
    actual = set(stored["permissions"])
    active = case.get("activeVersion", fixture["activeVersion"])
    scope = {**fixture["subject"], "version": active, "purpose": stored["purpose"]}
    eligible = any(fixture["registryRows"][label] == scope for label in case["eligibleRows"])
    return (stored["pluginVersion"] == active and eligible
            and POLICY["capabilityForType"][surface] in capabilities
            and actual <= set(manifest["permissions"]) and required <= actual)


def main():
    schema = schema_for_verification()
    fixture = read(HERE.parent / "fixtures/wasm-guest-v1/instance-grants.json")
    invalid = set(fixture["invalidShapes"])
    assert invalid <= fixture["grants"].keys()
    for label, stored in fixture["grants"].items():
        assert recognized(stored, schema) == (label not in invalid), label
    for case in fixture["cases"]:
        stored = fixture["grants"][case["stored"]]
        allowed = recognized(stored, schema) and operation_granted(stored, fixture, case)
        assert allowed is case["allowed"], case["name"]
    print(f"PASS {len(fixture['grants'])} stored grant shapes, {len(fixture['cases'])} purpose and permission cases")


if __name__ == "__main__":
    main()
