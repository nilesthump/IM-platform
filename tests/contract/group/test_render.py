"""Offline binding and byte vectors. HTTPS and browser acceptance also require real hosts."""
import base64
import hashlib
import json
from pathlib import Path
import runpy
import unittest

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"
API = CONTRACTS / "http/render.openapi.json"
HTTP = runpy.run_path(str(CONTRACTS / "http/verify-group.py"))
HOST = "/v1/groups/{conversationId}/presentation/loads"
BOOT = "/boot/{loadId}.js"
READ = "/r/{loadId}/{digest}"


def read_json(name):
    return json.loads((CONTRACTS / name).read_bytes())


def check_schema(value, schema):
    HTTP["validate"](value, HTTP["resolve_schema"](schema, API))


class SurfaceDeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read_json("http/render.openapi.json")
        cls.paths = cls.doc["paths"]
        cls.rules = cls.doc["x-render-binding"]
        cls.vectors = read_json("fixtures/registry/render.json")
        cls.sample = next(c for c in read_json("fixtures/registry/surface-v2.1.json")["positive"]
                          if c["name"] == "custom")

    def test_separate_https_authorities(self):
        HTTP["structural_lint"](self.doc)
        self.assertEqual(self.doc["servers"], [{"url": "https://api.example.invalid"}])
        auth = self.doc["components"]["securitySchemes"]
        self.assertEqual(auth, {
            "bearerAuth": {"$ref": "./auth-user-friend.openapi.json#/components/securitySchemes/bearerAuth"},
            "renderProof": {"type": "apiKey", "in": "cookie", "name": "__Secure-im-render"}})
        methods = {HOST: "post", HOST + "/{loadId}": "delete", "/frame": "get", BOOT: "get", READ: "get"}
        self.assertEqual(set(methods), set(self.paths))
        for path, method in methods.items():
            self.assertEqual(list(self.paths[path]), [method])
            op = self.paths[path][method]
            self.assertEqual("requestBody" in op, method == "post")
            names = {HOST: ["conversationId"], HOST + "/{loadId}": ["conversationId", "loadId", "requestId"],
                     "/frame": [], BOOT: ["loadId"], READ: ["loadId", "digest"]}
            self.assertEqual([p["name"] for p in op["parameters"]], names[path])
            for field in op["parameters"]:
                name = field["name"]
                self.assertTrue(field["required"])
                self.assertEqual(field["in"], "query" if name == "requestId" else "path")
                value = self.vectors["bind"]["rendererHash"] if name == "digest" else (
                    self.vectors["conversationId"] if name == "conversationId" else self.vectors["bind"][name])
                check_schema(value, field["schema"])
                with self.assertRaises(HTTP["Invalid"]):
                    check_schema(value + "0", field["schema"])
            if method == "get":
                self.assertEqual(op["servers"], [{"url": "https://renderer.invalid"}])
                self.assertEqual(op["security"], [{"renderProof": []}] if path == READ else [])
                self.assertEqual(set(op["responses"]), {"200", "403", "default"})
            else:
                self.assertNotIn("servers", op)
                self.assertEqual(op["security"], [{"bearerAuth": []}])
                codes = {"200", "400", "401", "403", "500", "default"} if method == "post" else {
                    "204", "400", "401", "default"}
                self.assertEqual(set(op["responses"]), codes)
            for status, response in op["responses"].items():
                resolved = HTTP["resolve_schema"](response, API)
                headers = resolved["headers"]
                self.assertEqual(headers["Cache-Control"]["schema"]["const"], "no-store")
                self.assertEqual("Set-Cookie" in headers, path == BOOT and status == "200")
                if method == "get":
                    if status == "200":
                        self.assertEqual(headers["X-Content-Type-Options"]["schema"]["const"], "nosniff")
                        self.assertEqual(headers["Referrer-Policy"]["schema"]["const"], "no-referrer")
                    else:
                        self.assertNotIn("content", resolved)
                self.assertFalse(any(h.lower().startswith("access-control-") for h in headers))

    def test_frame_and_file_constraints(self):
        frame = self.rules["frame"]
        self.assertIs(frame["credentialless"], True)
        self.assertEqual(frame["sandbox"], "allow-scripts")
        self.assertEqual(frame["signedCsp"], self.sample["request"]["package"]["manifest"]["csp"])
        self.assertEqual(frame["additionalCsp"], "worker-src 'none'; frame-src 'none'; object-src 'none'; "
                         "frame-ancestors https://api.example.invalid")
        self.assertEqual(self.rules["files"], {"script": "text/javascript", "style": "text/css", "image": "image/bmp"})
        self.assertEqual(set(self.paths[READ]["get"]["responses"]["200"]["content"]), set(self.rules["files"].values()))
        cookie = self.paths[BOOT]["get"]["responses"]["200"]["headers"]["Set-Cookie"]
        self.assertTrue(cookie["required"])
        self.assertEqual(cookie["schema"]["pattern"], "^__Secure-im-render=[a-f0-9]{64}; Secure; HttpOnly; "
                         "SameSite=None; Partitioned; Path=/r/[a-f0-9]{64}/$")

    def test_bound_host_body_and_signed_bytes(self):
        op = self.paths[HOST]["post"]
        schema = op["requestBody"]["content"]["application/json"]["schema"]
        bind = self.vectors["bind"]
        check_schema(bind, schema)
        check_schema(self.vectors["bound"], op["responses"]["200"]["content"]["application/json"]["schema"])
        self.assertEqual(self.vectors["bound"], {k: bind[k] for k in ("requestId", "loadId")})
        receipt = self.sample["receipt"]
        self.assertEqual(bind["rendererHash"], receipt["rendererHash"])
        for key in ("pluginId", "version", "packageHash"):
            self.assertEqual(bind["presentation"][key], receipt[key])
        package = self.sample["request"]["package"]
        self.assertEqual(self.vectors["files"], {f["path"]: f["sha256"] for f in package["files"]})
        for payload in package["payloads"]:
            data = base64.b64decode(payload["base64"], validate=True)
            self.assertEqual(hashlib.sha256(data).hexdigest(), self.vectors["files"][payload["path"]])
        for change in ({"sessionId": "x"}, {"loadId": "x"}, {"loadId": bind["loadId"] + "\n"},
                       {"rendererHash": "A" * 64}, {"presentation": None}, {"revision": -1},
                       {"presentation": {**bind["presentation"], "permissions": ["ui.panel"]}}):
            with self.subTest(change=change), self.assertRaises(HTTP["Invalid"]):
                check_schema({**bind, **change}, schema)
        for key in bind:
            missing = bind.copy()
            del missing[key]
            with self.subTest(key=key), self.assertRaises(HTTP["Invalid"]):
                check_schema(missing, schema)

    def test_independent_read_attempts(self):
        v = self.vectors
        bind = v["bind"]
        identity = dict(actorId="member", sessionId="web", sessionEpoch=7, conversationId=v["conversationId"],
                        revision=bind["revision"], rendererHash=bind["rendererHash"],
                        **{k: bind["presentation"][k] for k in ("pluginId", "version", "purpose", "packageHash")})
        self.assertCountEqual(self.rules["bind"], identity.keys())
        self.assertEqual(self.rules["lifetimeSeconds"], 60)
        dest = {"ui/render.bundle.js": "script", "ui/render.css": "style", "ui/assets/icon.bmp": "image"}
        authority = dict.fromkeys(("keyTrusted", "eligible", "member", "enabled", "permission", "validSession"), True)
        current = {**identity, **authority}
        changed = set()
        statuses = set()
        for case in v["reads"]:
            with self.subTest(case=case["id"]):
                live = case.get("live", {})
                changed.update(live)
                path = case.get("path", "ui/render.bundle.js")
                digest = case.get("digest", v["files"][path])
                allowed = (case.get("site", "renderer") == "renderer" and not case.get("authorization")
                           and case.get("proof", v["proof"]) == v["proof"]
                           and case.get("loadId", bind["loadId"]) == bind["loadId"]
                           and case.get("state", "bound") == "bound"
                           and case.get("age", 0) < self.rules["lifetimeSeconds"]
                           and {**current, **live} == current and dest.get(path) == case.get("dest", "script")
                           and digest == v["files"][path])
                status = 403
                if allowed:
                    status = 500 if case.get("damage") or case.get("storageError") else 200
                self.assertEqual(status, case["status"])
                statuses.add(status)
        self.assertEqual(changed, set(current))
        self.assertEqual(statuses, {200, 403, 500})

    def test_per_load_lifecycle(self):
        # One issued ID per vector. The second file remains unread when the first is consumed.
        for case in self.vectors["sequences"]:
            with self.subTest(case=case["case"]):
                state, used, statuses = "issued", set(), []
                for step in case["operations"]:
                    self.assertIn(step, {"boot", "bind", "delete", "foreignDelete", "revokedRead", "read", "otherFile"})
                    status = 403
                    if step == "boot" and state == "issued":
                        state, status = "booted", 200
                    elif step == "bind" and state == "booted":
                        state, status = "bound", 200
                    elif step == "revokedRead":
                        state = "retired"
                    elif step in ("delete", "foreignDelete"):
                        status = 204
                        if step == "delete":
                            state = "retired"
                    elif step in ("read", "otherFile") and state == "bound" and step not in used:
                        used.add(step)
                        status = 200
                    statuses.append(status)
                self.assertEqual(statuses, case["statuses"])
