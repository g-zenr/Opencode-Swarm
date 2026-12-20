"""Optional native CLI integration. Run with an OpenCode 2.6 executable on PATH."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".opencode/skills/opencode-swarm/scripts"))
import supervisor


class LocalProvider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        tools = {item["function"]["name"] for item in data.get("tools", [])}
        if tools:
            self.server.tools.append(tools)
        if self.server.mode == "quota":
            self.send_response(429)
            self.send_header("Retry-After", "120")
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"error":{"message":"rate limit","type":"rate_limit_exceeded"}}')
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for delta, reason in [({"role":"assistant", "content":"Synthetic observation.\nPASS"}, None), ({}, "stop")]:
            chunk = dict(id="sample", object="chat.completion.chunk", created=1, model="probe",
                         choices=[dict(index=0, delta=delta, finish_reason=reason)])
            if reason:
                chunk["usage"] = dict(prompt_tokens=20, completion_tokens=5, total_tokens=25)
            self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
            self.wfile.flush()
            if self.server.mode == "interrupt":
                return
        self.wfile.write(b"data: [DONE]\n\n")


def run():
    binary = shutil.which("opencode")
    if not binary:
        raise SystemExit("Install the native OpenCode CLI to run this optional test")
    with tempfile.TemporaryDirectory() as home, ThreadingHTTPServer(("127.0.0.1", 0), LocalProvider) as server:
        server.tools = []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        root = Path(home) / "project"
        shutil.copytree(ROOT / ".opencode/agents", root / ".opencode/agents")
        provider = dict(name="Local", env=["PROBE_KEY"], package="@opencode/ai/providers/openai-compatible",
                        settings=dict(baseURL=f"http://127.0.0.1:{server.server_port}/v1"),
                        models={"probe":{"name":"Local probe"}})
        (root / "opencode.json").write_text(json.dumps(dict(providers={"probe":provider}, model="probe/probe")))
        env = dict(PATH=os.environ["PATH"], HOME=home, PROBE_KEY="local", NO_PROXY="localhost,127.0.0.1",
                   OPENCODE_DISABLE_AUTOUPDATE="1")
        for key in ("SYSTEMROOT", "TEMP", "TMP"):
            if key in os.environ:
                env[key] = os.environ[key]
        print(subprocess.check_output([binary, "--version"], env=env, cwd=root, text=True).strip())
        from unittest.mock import patch
        with patch.dict(os.environ, env, clear=True):
            for mode, expected in [("success","OK"), ("interrupt","WORKER_ERROR"), ("quota","QUOTA")]:
                server.mode = mode
                task = dict(id="probe", goal="Inspect the fixture", writes=[], after=[])
                status, tokens, _ = supervisor.worker(task, root, dict(model="probe/probe", timeout=20), [binary])
                print(mode, status, tokens)
                if status != expected or (mode == "success" and tokens != 25):
                    raise SystemExit("unexpected provider event sequence")
        server.shutdown()
        if not server.tools or any(tools - {"read", "grep", "glob"} for tools in server.tools):
            raise SystemExit("unexpected auditor tool access")


if __name__ == "__main__":
    run()
