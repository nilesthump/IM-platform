"""Shared presentation wire and transition vectors. Actual transactions run in the profile suites."""
import json
from pathlib import Path
import runpy
import unittest

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"
API = CONTRACTS / "http/presentation.openapi.json"
GROUP = runpy.run_path(str(CONTRACTS / "http/verify-group.py"))
ROUTE = "/v1/groups/{conversationId}/presentation"
PERMISSION = "ui.conversation_surface"


def load(path):
    return json.loads((CONTRACTS / path).read_text(encoding="utf8"))


def validate(value, schema, source=API):
    GROUP["validate"](value, GROUP["resolve_schema"](schema, source))


def update_result(case, revision, pinned, prior):
    # One group and actor. Role, consent and installation purpose may change between calls.
    request = case["request"]
    if case.get("revoked"):
        return 401, "AUTH_SESSION_REVOKED"
    if (case.get("kind", "GROUP") != "GROUP" or not case.get("active", True)
            or case.get("role", "OWNER") != "OWNER"):
        return 403, "AUTHORIZATION_DENIED"
    if prior:
        if prior["request"] != request:
            return 409, "PRESENTATION_CONFLICT"
        return 200, (prior["revision"], pinned, True)
    if request["expectedRevision"] != revision:
        return 409, "PRESENTATION_CONFLICT"
    target = request["selection"]
    if target is not None:
        if not case.get("eligible", True):
            return 403, "AUTHORIZATION_DENIED"
        target = {**target, "purpose": case.get("purpose", "TEST")}
    if case.get("abort"):
        return 500, None
    return 200, (revision + int(target != pinned), target, False)


class PresentationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = load("http/presentation.openapi.json")
        cls.operations = cls.document["paths"][ROUTE]
        cls.schemas = cls.document["components"]["schemas"]
        cls.vectors = load("fixtures/group/presentation.json")

    def test_https_statuses_and_identity(self):
        GROUP["structural_lint"](self.document)
        self.assertEqual(self.document["servers"], [{"url": "https://api.example.invalid"}])
        self.assertEqual(set(self.document["paths"]), {ROUTE})
        self.assertEqual(set(self.operations), {"get", "put"})
        bearer = {"$ref": "./auth-user-friend.openapi.json#/components/securitySchemes/bearerAuth"}
        self.assertEqual(self.document["components"]["securitySchemes"], {"bearerAuth": bearer})
        binding = self.document["x-presentation-binding"]
        self.assertEqual(binding["identity"], ["actorId", "conversationId", "requestId"])
        self.assertEqual(binding["input"], ["expectedRevision", "selection"])
        self.assertEqual(binding["notification"]["kind"], "plugin.changed")
        self.assertEqual(binding["notification"]["subjectId"], "conversationId")
        catalog = load("errors/http-errors.schema.json")["$defs"]["ErrorCode"]["enum"]
        for verb, op in self.operations.items():
            self.assertEqual(op["security"], [{"bearerAuth": []}])
            params = [("conversationId", "path")]
            codes = {"400": ["VALIDATION_FAILED"], "401": GROUP["AUTH"], "403": ["AUTHORIZATION_DENIED"]}
            if verb == "get":
                params.append(("requestId", "query"))
                self.assertNotIn("requestBody", op)
                success = "Snapshot"
            else:
                codes["409"] = ["PRESENTATION_CONFLICT"]
                self.assertEqual(op["requestBody"], {"required": True, "content": {"application/json": {
                    "schema": {"$ref": "#/components/schemas/Update"}}}})
                success = "Receipt"
            self.assertEqual(op["parameters"], [
                {"name": name, "in": location, "required": True,
                 "schema": {"$ref": "./auth-user-friend.openapi.json#/components/schemas/Id"}}
                for name, location in params])
            responses = op["responses"]
            self.assertEqual(set(responses), {"200", "default", *codes})
            self.assertEqual(responses["200"]["content"]["application/json"]["schema"],
                             {"$ref": "#/components/schemas/" + success})
            self.assertNotIn("content", responses["default"])
            for status, response in responses.items():
                self.assertEqual(response["headers"]["Cache-Control"],
                                 {"required": True, "schema": {"type": "string", "const": "no-store"}})
                if status in codes:
                    self.assertEqual(response["x-error-codes"], codes[status])
                    self.assertTrue(set(codes[status]) <= set(catalog))
                    self.assertEqual(response["content"]["application/json"]["schema"],
                                     {"$ref": "../errors/http-errors.schema.json#/$defs/ErrorResponse"})

    def test_member_projection(self):
        sample = load("fixtures/registry/surface-v2.1.json")["positive"][0]["request"]
        manifest = sample["package"]["manifest"]
        selected = self.vectors["selected"]
        for key in ("pluginId", "version"):
            self.assertEqual(selected[key], manifest[key])
        self.assertEqual(selected["packageHash"], sample["packageHash"])
        self.assertIn("conversation_surface", manifest["slots"])
        self.assertIn("ui", manifest["capabilities"])
        self.assertEqual(selected["permissions"], [PERMISSION])
        grant_path = CONTRACTS / "plugin-api/instance-grants-v2.schema.json"
        grant_schema = load("plugin-api/instance-grants-v2.schema.json")
        for case in self.vectors["reads"]:
            with self.subTest(case=case["id"]):
                grant = case.get("grant", self.vectors["grant"])
                try:
                    validate(grant, grant_schema, grant_path)
                except GROUP["Invalid"]:
                    # Legacy or invalid grants carry no authority under Registry 2.1.
                    grant = None
                visible = (case.get("selected", True) and case.get("eligible", True)
                           and case.get("status", "ENABLED") == "ENABLED"
                           and case.get("activeVersion", selected["version"]) == selected["version"]
                           and grant is not None and grant["pluginVersion"] == selected["version"]
                           and grant["purpose"] == selected["purpose"]
                           and PERMISSION in grant["permissions"]
                           and set(grant["permissions"]) <= set(manifest["permissions"]))
                self.assertEqual(case["projection"], selected if visible else None)
                validate({"requestId": sample["requestId"], "conversationId": self.vectors["conversationId"],
                          "revision": case["revision"], "presentation": case["projection"]},
                         self.schemas["Snapshot"])

    def test_serialized_updates_receipts_and_invalidation(self):
        revision, pinned, receipts = 0, None, {}
        group = self.vectors["conversationId"]
        event = self.vectors["notification"]
        sync = load("websocket/sync-v1.schema.json")
        GROUP["ORACLE"]["validate"](event, sync["$defs"]["UserEvent"], sync)
        self.assertEqual((event["kind"], event["subjectId"]), ("plugin.changed", group))
        notifications = []
        for case in self.vectors["updates"]:
            with self.subTest(case=case["id"]):
                request = case["request"]
                validate(request, self.schemas["Update"])
                request_id = request["requestId"]
                status, result = update_result(case, revision, pinned, receipts.get(request_id))
                self.assertEqual(status, case["status"])
                if status == 500:
                    self.assertTrue(case["abort"])
                    continue
                if status != 200:
                    self.assertEqual(result, case["code"])
                    response = self.operations["put"]["responses"][str(status)]
                    self.assertIn(result, response["x-error-codes"])
                    validate({"requestId": request_id, "error": {"code": result, "message": "Rejected"}},
                             response["content"]["application/json"]["schema"])
                    continue
                recorded, target, replay = result
                self.assertEqual((recorded, replay), (case["revision"], case["replay"]))
                validate({"requestId": request_id, "conversationId": group, "revision": recorded},
                         self.schemas["Receipt"])
                changed = target != pinned
                self.assertEqual(case["changed"], changed)
                if not replay:
                    receipts[request_id] = {"request": request, "revision": recorded}
                    revision, pinned = recorded, target
                    if changed:
                        notifications.extend(self.vectors["activeMembers"])
        self.assertEqual(notifications, ["owner", "member", "unqualified"] * 4)
        self.assertEqual((event["revision"], revision), (17, 4))

    def test_closed_data_and_revision_boundaries(self):
        valid = self.vectors["updates"][0]["request"]
        validate({**valid, "expectedRevision": 9007199254740991}, self.schemas["Update"])
        for revision in (-1, 9007199254740992, 1.5, True, "0"):
            with self.assertRaises(GROUP["Invalid"]):
                validate({**valid, "expectedRevision": revision}, self.schemas["Update"])
        for suffix in ("\n", "\r", "\r\n", "\u2028", "\u2029"):
            invalid_version = {**valid["selection"], "version": valid["selection"]["version"] + suffix}
            with self.assertRaises(GROUP["Invalid"]):
                validate({**valid, "selection": invalid_version}, self.schemas["Update"])
        for invalid in ({"actorId": self.vectors["conversationId"]}, {"role": "OWNER"},
                        {"selection": {}}, {"selection": {**valid["selection"], "purpose": "PUBLIC"}},
                        {"selection": {**valid["selection"], "version": "latest"}}):
            with self.assertRaises(GROUP["Invalid"]):
                validate({**valid, **invalid}, self.schemas["Update"])
        receipt = {"conversationId": self.vectors["conversationId"], "requestId": valid["requestId"], "revision": 1}
        with self.assertRaises(GROUP["Invalid"]):
            validate({**receipt, "pluginId": valid["selection"]["pluginId"]}, self.schemas["Receipt"])
        with self.assertRaises(GROUP["Invalid"]):
            validate({**receipt, "presentation": {**self.vectors["selected"], "permissions": [PERMISSION, "ui.panel"]}},
                     self.schemas["Snapshot"])
