"""Offline compatibility and member-read vectors. Product HTTPS checks run separately."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[3]
CONTRACTS = ROOT / "contracts"
API = CONTRACTS / "http/plugin-history.openapi.json"
ROUTE = "/v1/conversations/{conversationId}/messages/{messageId}/plugin-history"
HTTP = runpy.run_path(str(CONTRACTS / "http/verify-group.py"))
SYNC = runpy.run_path(str(ROOT / "tools/verify_sync_transport.py"))
WSS = runpy.run_path(str(CONTRACTS / "websocket/verify.py"))
ID = {"$ref": "./auth-user-friend.openapi.json#/components/schemas/Id"}


def load(path):
    return json.loads((CONTRACTS / path).read_text(encoding="utf8"))


class PluginHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = load("http/plugin-history.openapi.json")
        cls.get = cls.api["paths"][ROUTE]["get"]
        cls.vectors = load("fixtures/sync-plugin/history.json")
        cls.history = HTTP["resolve_schema"](cls.get["responses"]["200"]["content"]["application/json"]["schema"], API)

    def test_authenticated_read_only_binding(self):
        HTTP["structural_lint"](self.api)
        self.assertEqual(self.api["servers"], [{"url": "https://api.example.invalid"}])
        self.assertEqual(set(self.api["paths"]), {ROUTE})
        self.assertEqual(set(self.api["paths"][ROUTE]), {"get"})
        self.assertEqual(self.api["components"]["securitySchemes"], {
            "bearerAuth": {"$ref": "./auth-user-friend.openapi.json#/components/securitySchemes/bearerAuth"}})
        for scope in (self.api, self.get):
            self.assertEqual(scope["security"], [{"bearerAuth": []}])
        self.assertNotIn("requestBody", self.get)
        self.assertEqual(self.get["parameters"], [
            {"name": name, "in": location, "required": True, "schema": ID}
            for name, location in (("conversationId", "path"), ("messageId", "path"), ("requestId", "query"))])
        codes = {"400": ["VALIDATION_FAILED"], "401": HTTP["AUTH"], "403": ["AUTHORIZATION_DENIED"]}
        catalog = load("errors/http-errors.schema.json")["$defs"]["ErrorCode"]["enum"]
        responses = self.get["responses"]
        self.assertEqual(set(responses), {"200", "default", *codes})
        for status, response in responses.items():
            self.assertEqual(response["headers"]["Cache-Control"],
                             {"required": True, "schema": {"type": "string", "const": "no-store"}})
            if status in codes:
                self.assertEqual(response["x-error-codes"], codes[status])
                self.assertLessEqual(set(codes[status]), set(catalog))
                self.assertEqual(response["content"]["application/json"]["schema"],
                                 {"$ref": "../errors/http-errors.schema.json#/$defs/ErrorResponse"})
        self.assertNotIn("content", responses["default"])
        self.assertNotIn("x-error-codes", responses["default"])

    def test_original_message_and_member_scope(self):
        v = self.vectors
        spaces = {space["conversationId"]: space for space in v["conversations"]}
        messages = {(m["conversationId"], m["messageId"]): m for m in v["messages"]}
        hashes = {(a["pluginId"], a["version"]): a["rendererHash"] for a in v["artifacts"]}
        business = load("fixtures/registry/surface-v2.1.json")["positive"]
        receipt = next(x["receipt"] for x in business if x["receipt"]["executionType"] == "BUSINESS")
        self.assertEqual(hashes[receipt["pluginId"], receipt["version"]], receipt["rendererHash"])
        self.assertEqual(hashes["legacy", "1"], "old-r")
        self.assertEqual(self.api["x-history-binding"]["identity"], ["conversationId", "messageId", "seq"])
        for case in v["reads"]:
            with self.subTest(case=case["case"]):
                if case.get("error") == "VALIDATION_FAILED":
                    with self.assertRaises(HTTP["Invalid"]):
                        HTTP["validate"](case["messageId"], ID)
                    continue
                actor = case.get("actorId", v["actorId"])
                space = spaces.get(case["conversationId"])
                row = messages.get((case["conversationId"], case["messageId"]))
                if case.get("sessionRevoked"):
                    self.assertEqual(case["error"], "AUTH_SESSION_REVOKED")
                elif not space or actor not in space["members"] or not row:
                    self.assertEqual(case["error"], "AUTHORIZATION_DENIED")
                else:
                    reference = None
                    if row["kind"] == "PLUGIN":
                        key = row["plugin_id"], row["plugin_version"]
                        reference = dict(pluginId=key[0], pluginVersion=key[1],
                                         rendererRef=hashes[key], fallbackText=row["fallback_text"])
                        if "activeVersion" in case:
                            self.assertNotEqual(hashes[key[0], case["activeVersion"]], reference["rendererRef"])
                        if space["kind"] == "GROUP":
                            self.assertGreater(space["actorJoinedAt"], row["createdAt"])
                            self.assertFalse(case["registryEligible"])
                    self.assertEqual(case["response"], dict(requestId=v["requestId"], conversationId=row["conversationId"],
                                                            messageId=row["messageId"], seq=row["seq"], plugin=reference))
                    HTTP["validate"](case["response"], self.history)
                    continue
                self.assertNotIn("response", case)

    def test_old_sync_page_across_plugin_row(self):
        projection = self.api["x-history-binding"]["projection"]
        self.assertEqual(projection, {"TEXT": "text_body", "PLUGIN": "fallback_text"})
        conversation = self.vectors["sync"][0]["request"]["conversationId"]
        rows = [m for m in self.vectors["messages"] if m["conversationId"] == conversation]
        self.assertEqual([m["kind"] for m in rows], ["TEXT", "PLUGIN", "TEXT"])
        steps = []
        for pair in self.vectors["sync"]:
            request, page = pair["request"], pair["page"]
            SYNC["check_page"]("conversation", request, page)
            self.assertEqual(request["afterSeq"], len(steps))
            self.assertEqual(request["conversationId"], conversation)
            for msg in page["messages"]:
                row = rows[len(steps)]
                self.assertEqual(msg["content"], {"kind": "TEXT", "text": row[projection[row["kind"]]]})
                for field in ("conversationId", "messageId", "senderId", "requestId", "seq", "createdAt"):
                    self.assertEqual(msg[field], row[field])
                steps.append({"op": "sync.message", "message": msg})
            self.assertEqual(page["hasMore"], len(steps) < len(rows))
        self.assertEqual(len(steps), len(rows))
        state = SYNC["ORACLE"]["run"]({"steps": steps + steps, "expect": ["contiguous", "messages", "sideEffects"]})
        self.assertEqual(state, {"contiguous": 3, "messages": {str(m["seq"]): m["messageId"] for m in rows}, "sideEffects": 0})

    def test_closed_detail_and_legacy_shapes(self):
        detail = next(c["response"] for c in self.vectors["reads"] if c["case"] == "legacy-after-upgrade")
        for patch in ({"pluginVersion": ""}, {"rendererRef": ""}, {"fallbackText": ""},
                      {"fallbackText": "x" * 4097}, {"packageHash": "0" * 64}, {"permissions": []}):
            with self.subTest(fields=list(patch)), self.assertRaises(HTTP["Invalid"]):
                HTTP["validate"]({**detail, "plugin": {**detail["plugin"], **patch}}, self.history)
        with self.assertRaises(HTTP["Invalid"]):
            HTTP["validate"]({**detail, "cursor": "0"}, self.history)
        pair = self.vectors["sync"][0]
        for patch in ({"kind": "PLUGIN"}, {"pluginVersion": "1"}, {"text": ""}, {"text": "x" * 4097}):
            page = deepcopy(pair["page"])
            page["messages"][1]["content"].update(patch)
            with self.subTest(fields=list(patch)), self.assertRaises(SYNC["Invalid"]):
                SYNC["check_page"]("conversation", pair["request"], page)
        for frame in (WSS["send"](), WSS["created"]()):
            frame["payload"]["content"]["kind"] = "PLUGIN"
            with self.assertRaises(WSS["Invalid"]):
                WSS["validate"](frame, WSS["SCHEMA"])
