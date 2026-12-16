# -*- coding: utf-8 -*-
"""开发验证脚本：冻结版 --smoke-test 配合本地 Mock，自检 openai 导入、test_connection 与流式调用。"""

import json
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "dist" / "WordTranslator" / "WordTranslator.exe"
ANSWER = "OK **mock** $E=mc^2$"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("HTTP:", fmt % args, flush=True)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        try:
            req = json.loads(raw or b"{}")
        except Exception:
            req = {}
        print("POST", self.path, "stream=", req.get("stream"), flush=True)
        if req.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for i in range(0, len(ANSWER), 3):
                ch = ANSWER[i:i + 3]
                chunk = {
                    "id": "x", "object": "chat.completion.chunk", "created": int(time.time()), "model": "mock",
                    "choices": [{"index": 0, "delta": {"content": ch}, "finish_reason": None}],
                }
                self.wfile.write(b"data: " + json.dumps(chunk, ensure_ascii=False).encode() + b"\n\n")
                self.wfile.flush()
                time.sleep(0.01)
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        else:
            resp = {
                "id": "x", "object": "chat.completion", "created": int(time.time()), "model": "mock",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
            }
            b = json.dumps(resp).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()

marker = ROOT / "_smoke_marker.txt"
if marker.exists():
    marker.unlink()
env = dict(os.environ)
env["WT_SMOKE_FILE"] = str(marker)
env["WT_SMOKE_API_URL"] = f"http://127.0.0.1:{port}/v1"
env["NO_PROXY"] = "127.0.0.1,localhost"
env["no_proxy"] = env["NO_PROXY"]

proc = subprocess.Popen([str(EXE), "--smoke-test"], cwd=str(EXE.parent), env=env)
t0 = time.time()
while time.time() - t0 < 20:
    if marker.exists():
        break
    time.sleep(0.2)
time.sleep(0.6)
print("marker:", marker.read_text(encoding="utf-8") if marker.exists() else "MISSING", flush=True)
try:
    proc.terminate()
except Exception:
    pass
try:
    server.shutdown()
except Exception:
    pass
