"""Offline poll bindings. The live profile and client checks exercise actual delivery."""
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[3] / "contracts"
HTTP = runpy.run_path(str(ROOT / "http/verify-group.py"))
BASE = "/v1/groups/{conversationId}/messages/{messageId}/poll"
API = "http/poll.openapi.json"
ABI = "plugin-api/wasm-guest-v1.1.schema.json"


def read(name):
    return json.loads((ROOT / name).read_bytes())


def resolve(name, key=None):
    schema = read(name)
    if key:
        schema = schema["$defs"][key]
    return HTTP["resolve_schema"](schema, ROOT / name)


class PollContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(API)
        cls.v = read("fixtures/group/poll.json")
        cls.rules = cls.doc["x-poll-binding"]
        cls.schemas = HTTP["resolve_schema"](cls.doc["components"]["schemas"], ROOT / API)
        cls.package = read("fixtures/registry/poll-v2.2.json")
        cls.policy = read("plugin-api/registry-policy-v2.2.json")

    def rejects(self, value, schema):
        with self.assertRaises(HTTP["Invalid"]):
            HTTP["validate"](value, schema)

    def test_operations_are_bound_to_the_message(self):
        HTTP["structural_lint"](self.doc)
        self.assertEqual(self.doc["servers"], [{"url": "https://api.example.invalid"}])
        self.assertEqual(set(self.doc["paths"]), {BASE, BASE + "/loads"})
        self.assertEqual(set(self.doc["paths"][BASE]), {"get", "post"})
        self.assertEqual(set(self.doc["paths"][BASE + "/loads"]), {"post"})
        self.assertEqual(self.rules["identity"], ["actorId", "conversationId", "requestId"])
        self.assertEqual(self.rules["uniqueVote"], ["messageId", "actorId"])
        catalog = read("errors/http-errors.schema.json")["$defs"]["ErrorCode"]["enum"]
        for path, method, request, response in (
            (BASE, "get", None, "#/components/schemas/Poll"),
            (BASE, "post", "Vote", "#/components/schemas/Receipt"),
            (BASE + "/loads", "post", "Bind", "./render.openapi.json#/components/schemas/Bound"),
        ):
            op = self.doc["paths"][path][method]
            self.assertEqual(op["security"], [{"bearerAuth": []}])
            params = [("conversationId", "path"), ("messageId", "path")]
            if request:
                self.assertEqual(op["requestBody"]["content"]["application/json"]["schema"],
                                 {"$ref": "#/components/schemas/" + request})
            else:
                self.assertNotIn("requestBody", op)
                params.append(("requestId", "query"))
            self.assertEqual([(p["name"], p["in"]) for p in op["parameters"]], params)
            for param in op["parameters"]:
                self.assertTrue(param["required"])
                self.rejects("not-a-uuid", HTTP["resolve_schema"](param["schema"], ROOT / API))
            replies = op["responses"]
            self.assertEqual(replies["200"]["content"]["application/json"]["schema"], {"$ref": response})
            self.assertEqual(replies["401"]["x-error-codes"], HTTP["AUTH"])
            self.assertEqual(replies["403"]["x-error-codes"], ["AUTHORIZATION_DENIED"])
            for item in replies.values():
                resolved = HTTP["resolve_schema"](item, ROOT / API)
                self.assertEqual(resolved["headers"]["Cache-Control"]["schema"]["const"], "no-store")
                self.assertLessEqual(set(resolved.get("x-error-codes", [])), set(catalog))
        post = self.doc["paths"][BASE]["post"]["responses"]
        self.assertEqual(post["409"]["x-error-codes"], ["POLL_CONFLICT"])
        self.assertEqual(post["503"]["x-error-codes"], ["POLL_UNCONFIRMED"])

    def test_registration_does_not_promote_a_grant(self):
        m = self.package["request"]["package"]["manifest"]
        grants = dict(grantFormat="3", purpose="PUBLIC", pluginVersion=m["version"], permissions=m["permissions"])
        schema = resolve("plugin-api/instance-grants-v3.schema.json")
        HTTP["validate"](grants, schema)
        self.rejects(dict(grants, grantFormat="2"), schema)
        self.rejects(dict(grants, grantFormat="2"), resolve("plugin-api/instance-grants-v2.schema.json"))
        self.rejects(dict(grants, permissions=["action.plugin_state"]), schema)
        target = read("http/lifecycle.openapi.json")["components"]["schemas"]["Target"]
        HTTP["validate"](dict(version=m["version"], permissions=m["permissions"], purpose="PUBLIC",
                              packageHash=self.package["receipt"]["packageHash"]),
                         HTTP["resolve_schema"](target, ROOT / "http/lifecycle.openapi.json"))
        self.assertEqual(self.policy["permissionForSlot"]["message_renderer"], "ui.message_renderer")
        self.assertNotIn("ui.conversation_surface", grants["permissions"])
        binding = read("http/render.openapi.json")["x-render-binding"]
        self.assertIn("Never serve BACKEND", binding["business"])
        self.assertIn("conversation_surface", binding["eligibility"])

    def test_guest_and_action_binding(self):
        v = self.v
        for trigger, name, result in [("source", "create", "created"), ("voteEvent", "count", "counted")]:
            event, action = v[trigger], v[name]
            call = action["call"]
            for item, key in ((event, "Event"), (action, "Request"), (v[result], "Result")):
                HTTP["validate"](item, resolve(ABI, key))
            self.rejects(action, resolve("plugin-api/wasm-guest-v1.schema.json", "Request"))
            self.assertEqual(call["requestId"], event["eventId"])
            self.assertEqual(v[result]["requestId"], event["eventId"])
            for field in ("pluginId", "version", "conversationId"):
                self.assertEqual(call[field], event[field])
            self.assertIn(self.policy["permissionForAction"][call["action"]], self.policy["requiredDeclarations"])
            self.assertIn(self.policy["permissionForEvent"][event["event"]], self.policy["requiredDeclarations"])
        self.assertEqual(v["voteEvent"]["payload"], v["count"]["args"])
        self.assertEqual(v["voteEvent"]["payload"]["choice"], v["vote"]["choice"])
        self.assertNotEqual(v["vote"]["requestId"], v["count"]["call"]["requestId"])
        self.rejects(v["voteEvent"], resolve("plugin-api/wasm-guest-v1.schema.json", "Event"))
        for extra in ({"options": ["a", "a"]}, {"options": ["a"]}, {"options": ["a", "b", "c"]},
                      {"fallbackText": ""}, {"fallbackText": "x" * 4097}, {"senderId": v["source"]["actorId"]}):
            self.rejects(dict(v["create"], args={**v["create"]["args"], **extra}), resolve(ABI, "Create"))
        self.rejects(dict(v["count"], args={"key": "private", "value": 1}), resolve(ABI, "Count"))

    def test_old_clients_receive_the_same_message(self):
        v = self.v
        frame, row = v["realtime"], v["sync"]
        HTTP["validate"](frame, resolve("websocket/envelope.schema.json", "MessageCreated"))
        HTTP["validate"](row, resolve("websocket/sync-v1.schema.json", "Message"))
        self.assertEqual(row, dict(frame["payload"], requestId=frame["requestId"]))
        self.assertEqual(row["content"], {"kind": "TEXT", "text": v["create"]["args"]["fallbackText"]})
        self.assertEqual(row["senderId"], v["source"]["actorId"])
        self.assertNotEqual(row["requestId"], v["created"]["requestId"])
        for field in ("messageId", "seq"):
            self.assertEqual(row[field], v["created"][field])
        self.assertEqual(row["seq"], v["source"]["payload"]["seq"] + 1)
        self.rejects(dict(row, content={"kind": "PLUGIN"}), resolve("websocket/sync-v1.schema.json", "Message"))

    def vote_allowed(self, context):
        poll = self.v["before"]
        manifest = self.package["request"]["package"]["manifest"]
        grant = context["grant"]
        required = {self.policy["permissionForSlot"]["message_renderer"],
                    self.policy["permissionForEvent"]["poll.vote"],
                    self.policy["permissionForAction"]["record_vote"]}
        return (context["actorId"] in self.v["membersByGroup"][context["conversationId"]]
                and context["conversationId"] == poll["conversationId"] == self.v["sync"]["conversationId"]
                and context["messageId"] == poll["messageId"] == self.v["created"]["messageId"]
                and context["activeVersion"] == poll["version"] == manifest["version"]
                and context["packageHash"] == poll["packageHash"] == self.package["receipt"]["packageHash"]
                and context["status"] == "ENABLED" and not context["paused"]
                and context["consent"] and context["keyActive"]
                and grant["grantFormat"] == "3" and grant["pluginVersion"] == poll["version"]
                and grant["purpose"] == poll["purpose"]
                and required <= set(grant["permissions"]) <= set(manifest["permissions"]))

    def vote_attempt(self, request, context, accepted):
        HTTP["validate"](request, self.schemas["Vote"])
        if not self.vote_allowed(context):
            return 403, "denied"
        # The sequence exercises one voter's original message, with one durable intake.
        if accepted:
            return (200, "replayed") if accepted[0] == request else (409, "conflict")
        accepted.append(request)
        return 200, "accepted"

    def test_denials_before_intake_and_on_replay(self):
        v = self.v
        self.assertTrue(self.vote_allowed(v["authorization"]))
        self.assertEqual(v["authorization"]["actorId"], v["voteEvent"]["actorId"])
        HTTP["validate"](v["authorization"]["grant"], resolve("plugin-api/instance-grants-v3.schema.json"))
        self.assertEqual(set(v["denied"]), {"wrong-member", "other-group", "other-version", "old-grant",
                                             "surface-only", "wrong-message", "disabled", "consent-ended",
                                             "key-revoked", "paused", "other-package", "mixed-format", "no-renderer",
                                             "no-event", "no-action"})
        for name, case in v["denied"].items():
            context = dict(v["authorization"], **case["change"])
            for prior in ([], [v["vote"]]):
                with self.subTest(case=name, replay=bool(prior)):
                    accepted = prior.copy()
                    result = self.vote_attempt(v["vote"], context, accepted)
                    self.assertEqual(result, (case["status"], case["audit"]))
                    self.assertEqual(result, (403, "denied"))
                    self.assertEqual(accepted, prior)

    def test_original_vote_replay_and_revocation(self):
        v = self.v
        accepted = []
        counts = v["before"]["counts"].copy()
        attempts = v["attempts"]
        self.assertEqual([a["audit"] for a in attempts],
                         ["accepted", "replayed", "conflict", "conflict", "denied"])
        self.assertEqual([a["input"] for a in attempts],
                         [{}, {}, {"choice": 1 - v["vote"]["choice"]}, {"requestId": v["before"]["requestId"]}, {}])
        self.assertNotEqual(v["before"]["requestId"], v["vote"]["requestId"])
        self.assertEqual(attempts[-1]["change"], v["denied"]["no-event"]["change"])
        for case in attempts:
            request = dict(v["vote"], **case["input"])
            context = dict(v["authorization"], **case.get("change", {}))
            result = self.vote_attempt(request, context, accepted)
            self.assertEqual(result, (case["status"], case["audit"]))
            if result == (200, "accepted"):
                # A count needs the separate committed action for this event.
                self.assertEqual(v["counted"]["requestId"], v["voteEvent"]["eventId"])
                self.assertEqual(v["counted"]["type"], "action.committed")
                self.assertEqual(v["count"]["args"], dict(messageId=context["messageId"], choice=request["choice"]))
                counts[request["choice"]] += 1
            self.assertEqual(accepted, [v["vote"]])
            self.assertEqual(counts, v["after"]["counts"])

    def test_exposure_and_confirmation(self):
        v = self.v
        for name in ("vote", "bind", "receipt"):
            HTTP["validate"](v[name], self.schemas[name.capitalize()])
        for name in ("before", "after"):
            poll = v[name]
            HTTP["validate"](poll, self.schemas["Poll"])
            self.assertEqual(poll["messageId"], v["sync"]["messageId"])
            for field in ("pluginId", "version", "packageHash", "rendererHash"):
                self.assertEqual(poll[field], self.package["receipt"][field])
                self.assertEqual(poll[field], v["bind"][field])
            for field in ("question", "options"):
                self.assertEqual(poll[field], v["create"]["args"][field])
            self.rejects(dict(poll, votes=[v["vote"]]), self.schemas["Poll"])
        self.assertEqual(v["receipt"]["status"], "ACCEPTED")
        self.assertEqual(v["receipt"]["requestId"], v["vote"]["requestId"])
        self.assertEqual(v["before"]["counts"], [0, 0])
        self.assertEqual(v["after"]["counts"], [0, 1])
        self.assertFalse(v["after"]["canVote"])
        for choice in (-1, 2, True, "0", None):
            self.rejects(dict(v["vote"], choice=choice), self.schemas["Vote"])
        for field in ("actorId", "messageId", "pluginId", "version", "script"):
            self.rejects(dict(v["vote"], **{field: "injected"}), self.schemas["Vote"])
        self.rejects(dict(v["bind"], revision=0), self.schemas["Bind"])
        self.rejects(dict(v["bind"], presentation={}), self.schemas["Bind"])
        self.rejects(v["bind"], HTTP["resolve_schema"](read("http/render.openapi.json")["components"]["schemas"]["Bind"],
                                                      ROOT / "http/render.openapi.json"))
