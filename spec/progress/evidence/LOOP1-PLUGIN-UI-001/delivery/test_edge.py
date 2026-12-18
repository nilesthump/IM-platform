"""Synthetic Edge controls for the probe verdict only. No backend or user credentials."""
import base64
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time

import edge

# Each child gets fresh state, TLS keys and browser storage. The positive control must
# reach receipt creation. Every fault must fail at its specific guard before that point.
controls = {
    "ok": None,
    "500": "classic replay wrong status",
    "nonempty": "replay must have a complete empty response",
    "disconnect": "classic replay wrong status",
    "duplicate": "classic message: identity",
    "timeout": "TimeoutError: injected final flush",
    "late": "RuntimeError: injected late worker",
}


class Synthetic(edge.Handler):
    def do_POST(self):
        if self.path == "/result":
            super().do_POST()
            if fault == "timeout":
                flush = self.wfile.flush
                def fail_once():
                    self.wfile.flush = flush
                    raise TimeoutError("injected final flush")
                self.wfile.flush = fail_once
            if fault == "late":
                time.sleep(1)
                raise RuntimeError("injected late worker")
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        mode, load = data["mode"], data["load"]
        edge.order.append([mode, self.path[1:]])
        if self.path == "/bind":
            assert issued[load] is None
            issued[load] = mode
            edge.active[mode] = load
            hashes = {x["path"]: x["sha256"] for x in packages[mode]["package"]["files"]}
            return self.send(json.dumps(dict(entry=hashes[edge.render.ENTRY], style=hashes[edge.render.CSS],
                                             images=[hashes[edge.render.BMP]])).encode())
        assert self.path == "/release" and edge.active.pop(mode) == load
        self.send(b"{}")

    def do_GET(self):
        if self.headers["Host"] == edge.host[8:]:
            return super().do_GET()
        status = 200
        if self.path == "/frame":
            load = secrets.token_hex(32)
            issued[load] = None
            mime = "text/html"
            raw = (f"<!doctype html><main id=view></main><script src=/boot/{load}.js "
                   f"data-parent={edge.host}></script>").encode()
        elif self.path.startswith("/boot/"):
            raw = Path("clients/web/src/plugin/bootstrap.ts").read_bytes()
            mime = "text/javascript"
        else:
            _, _, load, digest = self.path.split("/")
            kind = self.headers["Sec-Fetch-Dest"]
            mime = {"script":"text/javascript", "style":"text/css", "image":"image/bmp"}[kind]
            raw = files[digest]
            if kind == "script" and issued[load] == "classic":
                if load in consumed:
                    if fault == "disconnect":
                        self.close_connection = True
                        return
                    status = 500 if fault == "500" else 403
                    raw = b"x" if fault == "nonempty" else b""
                consumed.add(load)
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if self.path == "/frame":
            self.send_header("Content-Security-Policy", edge.render.FRAME["signedCsp"])
            self.send_header("Content-Security-Policy", edge.render.FRAME["additionalCsp"].replace(
                "https://api.example.invalid", edge.host))
        self.end_headers()
        self.wfile.write(raw)


if len(sys.argv) == 1:
    with tempfile.TemporaryDirectory(prefix="edge-controls-") as t:
        for name, expected in controls.items():
            receipt = Path(t) / (name + ".json")
            result = subprocess.run([sys.executable, "-Xutf8", "-B", __file__, name, str(receipt)],
                                    capture_output=True, text=True, timeout=90)
            if expected is None:
                assert result.returncode == 0 and receipt.is_file(), result.stderr
            else:
                assert result.returncode != 0 and not receipt.exists() and expected in result.stderr, result.stderr
                if name == "duplicate":
                    assert "module message: identity" in result.stderr
            print("PASS synthetic", name, "exit", result.returncode, "receipt", receipt.exists(), flush=True)
else:
    fault, output = sys.argv[1:]
    packages = {
        "classic": json.loads(subprocess.check_output(["node", "tests/e2e/registry_sign.mjs", "renderer"])),
        "module": next(x["request"] for x in edge.registry.SURFACE["positive"] if x["name"] == "custom"),
    }
    issued, consumed, files = {}, set(), {}
    for mode, req in packages.items():
        edge.modes[mode] = (None, None, req)
        for obj in req["package"]["payloads"]:
            raw = base64.b64decode(obj["base64"], validate=True)
            files[hashlib.sha256(raw).hexdigest()] = raw
    if fault == "duplicate":
        # Host test fault after settlement in both modes. The signed guest bytes stay unchanged.
        edge.page = edge.page.replace("await result;", """await result;
        setTimeout(()=>message({source:frame.contentWindow,origin:'null',
          data:{type:'surface.ready',loadId:load,nonce},ports:[port]}),20);""")
    with tempfile.TemporaryDirectory(prefix="edge-mock-") as t:
        ctx, edge.spki = edge.cert(Path(t))
        with edge.ProbeServer(("127.0.0.1", 0), Synthetic) as edge.srv:
            edge.srv.socket = ctx.wrap_socket(edge.srv.socket, server_side=True)
            edge.srv.timeout = 0.2
            edge.host = f"https://localhost:{edge.srv.server_port}"
            edge.origin = f"https://render.localhost:{edge.srv.server_port}"
            edge.observe("synthetic", edge.spki)
    with Path(output).open("x", encoding="utf8") as f:
        json.dump(edge.result, f)
