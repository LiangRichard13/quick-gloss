# -*- coding: utf-8 -*-
"""开发验证脚本：冻结版 --smoke-test 配合本地 Mock Anthropic 服务，自检测试连接与流式翻译。"""

import json
import os
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "dist" / "WordTranslator" / "WordTranslator.exe"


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
        print("POST", self.path, "stream=", req.get("stream"), "anthropic-version=", self.headers.get("anthropic-version"), flush=True)

        def sse(event, data):
            self.wfile.write(
                f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")
            )
            self.wfile.flush()

        if req.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.end_headers()
            sse("message_start", {"type": "message_start", "message": {"id": "m", "type": "message", "role": "assistant", "content": []}})
            sse("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": ""}})
            sse("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "thinking_delta", "thinking": "skip me"}})
            sse("content_block_start", {"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": ""}})
            for piece in ("OK ", "**anthropic**", " $E=mc^2$"):
                sse("content_block_delta", {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": piece}})
            sse("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn"}})
            sse("message_stop", {"type": "message_stop"})
        else:
            body = json.dumps(
                {
                    "id": "m", "type": "message", "role": "assistant", "model": req.get("model", "mock"),
                    "content": [{"type": "text", "text": "ok"}], "stop_reason": "end_turn",
                },
                ensure_ascii=False,
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()

marker = ROOT / "_smoke_marker.txt"
if marker.exists():
    marker.unlink()
env = dict(os.environ)
env["WT_SMOKE_FILE"] = str(marker)
env["WT_SMOKE_ANTHROPIC_URL"] = f"http://127.0.0.1:{port}/anthropic"
env["NO_PROXY"] = "127.0.0.1,localhost"
env["no_proxy"] = env["NO_PROXY"]

proc = subprocess.Popen([str(EXE), "--smoke-test"], cwd=str(EXE.parent), env=env)
t0 = time.time()
while time.time() - t0 < 25:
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
