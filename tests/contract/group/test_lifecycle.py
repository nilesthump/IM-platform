"""Offline wire and lifecycle vectors. The profile suites must exercise real transactions."""
import json
from pathlib import Path
import runpy
import unittest


CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"
API = CONTRACTS / "http/lifecycle.openapi.json"
GROUP = runpy.run_path(str(CONTRACTS / "http/verify-group.py"))
BASE = "/v1/groups/{conversationId}/"
POST = BASE + "plugin-operations"


def load(name):
    return json.loads((CONTRACTS / name).read_text(encoding="utf8"))


class LifecycleContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load("http/lifecycle.openapi.json")
        cls.rules = cls.doc["x-lifecycle-binding"]
        cls.cases = load("fixtures/group/lifecycle.json")
        cls.schemas = GROUP["resolve_schema"](cls.doc["components"]["schemas"], API)

    def test_routes_authentication_and_error_catalog(self):
        GROUP["structural_lint"](self.doc)
        self.assertEqual(self.doc["servers"], [{"url": "https://api.example.invalid"}])
        self.assertEqual(self.rules["identity"], ["actorId", "conversationId", "requestId"])
        expected = {
            POST: ("post", ["conversationId"], "Receipt"),
            POST + "/{operationId}": ("get", ["conversationId", "operationId", "requestId"], "Receipt"),
            BASE + "plugins/{pluginId}": ("get", ["conversationId", "pluginId", "requestId"], "Instance"),
        }
        self.assertEqual(set(self.doc["paths"]), set(expected))
        codes = load("errors/http-errors.schema.json")["$defs"]["ErrorCode"]["enum"]
        for path, (method, names, reply) in expected.items():
            self.assertEqual(list(self.doc["paths"][path]), [method])
            op = self.doc["paths"][path][method]
            self.assertEqual(op["security"], [{"bearerAuth": []}])
            self.assertEqual([p["name"] for p in op["parameters"]], names)
            for p in op["parameters"]:
                self.assertTrue(p["required"])
                self.assertEqual(p["in"], "query" if p["name"] == "requestId" else "path")
            responses = op["responses"]
            self.assertEqual(responses["200"]["content"]["application/json"]["schema"],
                             {"$ref": "#/components/schemas/" + reply})
            self.assertEqual(responses["401"]["x-error-codes"], GROUP["AUTH"])
            self.assertEqual(responses["403"]["x-error-codes"], ["AUTHORIZATION_DENIED"])
            for response in responses.values():
                self.assertEqual(response["headers"]["Cache-Control"]["schema"]["const"], "no-store")
                for code in response.get("x-error-codes", []):
                    self.assertIn(code, codes)
        post = self.doc["paths"][POST]["post"]
        self.assertEqual(post["requestBody"]["content"]["application/json"]["schema"],
                         {"$ref": "#/components/schemas/Command"})
        self.assertEqual(post["responses"]["409"]["x-error-codes"], ["LIFECYCLE_CONFLICT"])
        self.assertEqual(post["responses"]["503"]["x-error-codes"], ["LIFECYCLE_UNCONFIRMED"])
        schema = post["responses"]["409"]["content"]["application/json"]["schema"]
        for field, reason in self.cases["conflicts"]:
            error = {"code": "LIFECYCLE_CONFLICT", "message": "Conflict",
                     "violations": [{"field": field, "reason": reason}]}
            GROUP["validate"]({"error": error, "requestId": self.cases["receipt"]["requestId"]},
                              GROUP["resolve_schema"](schema, API))

    def test_owner_commands_use_signed_packages_and_explicit_permissions(self):
        packages = [load("fixtures/registry/" + name)["positive"][0] for name in ("golden.json", "surface-v2.1.json")]
        commands, states = self.cases["commands"], self.cases["states"]
        self.assertEqual(len(states), len(commands) + 1)
        self.assertEqual(len({cmd["requestId"] for cmd in commands}), len(commands))
        self.assertEqual({cmd["operation"] for cmd in commands}, set(self.rules["from"]))
        for index, command in enumerate(commands):
            GROUP["validate"](command, self.schemas["Command"])
            self.assertEqual(command["expectedRevision"], index)
            op = command["operation"]
            self.assertIn(states[index], self.rules["from"][op])
            self.assertEqual(states[index + 1], {"UNINSTALL": "RETAINED", "DISABLE": "DISABLED"}.get(op, "ENABLED"))
            if op == "INSTALL":
                self.assertIs(command["confirmRetained"], states[index] == "RETAINED")
            if "target" in command:
                target = command["target"]
                package, = [p for p in packages if p["receipt"]["packageHash"] == target["packageHash"]]
                manifest = package["request"]["package"]["manifest"]
                self.assertEqual(command["pluginId"], manifest["pluginId"])
                self.assertEqual(target["version"], manifest["version"])
                self.assertLessEqual(set(target["permissions"]), set(manifest["permissions"]))

    def test_malformed_and_overbroad_requests_are_rejected(self):
        commands = self.cases["commands"]
        for changes in self.cases["invalid"]:
            with self.subTest(changes=changes), self.assertRaises(GROUP["Invalid"]):
                GROUP["validate"]({**commands[0], **changes}, self.schemas["Command"])
        for command in commands:
            for field in command:
                incomplete = {k: v for k, v in command.items() if k != field}
                with self.subTest(missing=field), self.assertRaises(GROUP["Invalid"]):
                    GROUP["validate"](incomplete, self.schemas["Command"])

    def test_receipts_and_instance_reads(self):
        receipt = self.cases["receipt"]
        self.assertEqual(receipt["operationId"], self.cases["commands"][0]["requestId"])
        self.assertNotEqual(receipt["operationId"], receipt["requestId"])
        for case in self.cases["replay"]:
            GROUP["validate"]({**receipt, "progress": case["progress"]}, self.schemas["Receipt"])
            self.assertEqual(case["retryEffects"], 0)
        GROUP["validate"](self.cases["instance"], self.schemas["Instance"])
        for name, changes in (("Receipt", {"revision": 0}), ("Receipt", {"progress": "UNKNOWN"}),
                              ("Instance", {"grants": []}), ("Instance", {"status": "PURGED"})):
            with self.assertRaises(GROUP["Invalid"]):
                GROUP["validate"]({**self.cases[name.lower()], **changes}, self.schemas[name])

    def test_unchanged_data_drain_and_event_boundaries(self):
        for case in self.cases["business"]:
            compatible = not case["kv"] or (case["sameBackend"] and case["schema"] == 1)
            self.assertEqual(case["compatible"], compatible)
        for case in self.cases["drain"]:
            outcome = "RECOVERY_REQUIRED"
            if not case["claim"]:
                if case["elapsedMs"] < 5000 and case["health"]:
                    outcome = "SUCCEEDED"
                elif case["oldVerified"]:
                    outcome = "FAILED"
            self.assertEqual(case["expected"], outcome)
        for case in self.cases["events"]:
            source, boundary = case["source"], case["after"]
            self.assertEqual(case["eligible"], source is not None and boundary is not None and source > boundary)
