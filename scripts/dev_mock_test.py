# -*- coding: utf-8 -*-
"""开发验证脚本：本地 Mock OpenAI 流式服务，端到端验证取词 -> 翻译 -> 渲染链路。"""

import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

ANSWER = (
    "**注意力机制**是 Transformer 的核心：给定查询 $Q$ 与键 $K$，有\n\n"
    "$$\\mathrm{softmax}\\!\\left(\\frac{QK^{\\top}}{\\sqrt{d_k}}\\right)V$$\n\n"
    "其中 $d_k$ 为键向量维度。"
)
CHUNKS = [ANSWER[i:i + 6] for i in range(0, len(ANSWER), 6)]
LAST_REQUEST = {}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        try:
            req = json.loads(raw)
        except Exception:
            req = {}
        LAST_REQUEST.update(req)
        if req.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            for ch in CHUNKS:
                chunk = {
                    "id": "cmpl-mock", "object": "chat.completion.chunk",
                    "created": int(time.time()), "model": req.get("model", "mock"),
                    "choices": [{"index": 0, "delta": {"content": ch}, "finish_reason": None}],
                }
                self.wfile.write(b"data: " + json.dumps(chunk, ensure_ascii=False).encode("utf-8") + b"\n\n")
                self.wfile.flush()
                time.sleep(0.02)
            done = {
                "id": "cmpl-mock", "object": "chat.completion.chunk",
                "created": int(time.time()), "model": req.get("model", "mock"),
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            }
            self.wfile.write(b"data: " + json.dumps(done).encode("utf-8") + b"\n\n")
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        else:
            resp = {
                "id": "cmpl-mock", "object": "chat.completion",
                "created": int(time.time()), "model": req.get("model", "mock"),
                "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            }
            data = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
PORT = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()

BASE = f"http://127.0.0.1:{PORT}/v1"
CFG = {
    "api_key": "test-key",
    "base_url": BASE,
    "model": "mock-model",
    "target_lang": "简体中文",
    "style_mode": "auto",
    "extra_prompt": "",
    "trigger_mode": "button",
    "hotkey": "Ctrl+Alt+T",
    "min_chars": 2,
    "delay_ms": 150,
    "max_chars": 5000,
    "font_size": "medium",
    "autostart": False,
    "provider": "自定义",
}

# ---- Part A: 直接测试 translator ----
from app.translator import build_messages, stream_translate, test_connection  # noqa: E402

ok, msg = test_connection(CFG)
print("test_connection:", ok, msg, flush=True)

cancel = threading.Event()
parts = []


def on_chunk(p):
    parts.append(p)


full = stream_translate(CFG, build_messages("hello", "简体中文", "English"), cancel, on_chunk)
print("stream chunks:", len(parts), "match:", full == ANSWER, flush=True)
print("system prompt in request:", LAST_REQUEST.get("messages", [{}])[0].get("role"), flush=True)

# ---- Part B: Qt 端到端 ----
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication, QLineEdit, QWidget, QVBoxLayout

QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
app = QApplication(sys.argv)
app.setStyle("Fusion")

import app.controller as controller_mod  # noqa: E402
from app.clipboard_util import get_clipboard_seq, snapshot_clipboard, restore_clipboard  # noqa: E402

controller_mod.load_config = lambda: dict(CFG)
ctrl = controller_mod.TranslatorApp(app)

# 剪贴板快照/恢复单测
app.clipboard().setText("ORIGINAL-CLIP")
s0 = get_clipboard_seq()
snap = snapshot_clipboard()
app.clipboard().setText("TEMP-NEW")
assert get_clipboard_seq() != s0, "clipboard seq should change"
restore_clipboard(snap)
print("clipboard snapshot/restore:", app.clipboard().text() == "ORIGINAL-CLIP", flush=True)

# 构造一个带选区的编辑器窗口，模拟用户选中文本
editor_host = QWidget()
editor_host.setWindowTitle("Mock Editor")
lay = QVBoxLayout(editor_host)
editor = QLineEdit("Attention is all you need. 这是用于模拟划词的英文文本。")
lay.addWidget(editor)
editor_host.resize(560, 80)
editor_host.move(200, 200)
editor_host.show()
editor_host.raise_()
editor_host.activateWindow()
editor.selectAll()
editor.setFocus()
print("editor selected:", repr(editor.selectedText()), flush=True)

win_holder = {"rw": None}


def start_flow():
    try:
        import ctypes
        ctypes.windll.user32.SetForegroundWindow(int(editor_host.winId()))
        editor.setFocus()
        editor.selectAll()
    except Exception:
        pass
    QTimer.singleShot(300, lambda: ctrl.trigger_translation(300, 300))


def poll_done(tries=0):
    rws = [w for w in ctrl.result_windows if not w._closed]
    if rws and rws[0]._raw and ctrl._active is None:
        rw = rws[0]
        win_holder["rw"] = rw
        print("window raw match:", rw._raw == ANSWER, "len:", len(rw._raw), flush=True)
        print("header:", rw._lang_label.text(), "size:", rw.width(), rw.height(), flush=True)
        QTimer.singleShot(900, lambda: inspect(rw))
        return
    if tries > 100:
        print("FLOW TIMEOUT; windows:", len(ctrl.result_windows), "active:", bool(ctrl._active), flush=True)
        finish()
        return
    QTimer.singleShot(100, lambda: poll_done(tries + 1))


def inspect(rw):
    def cb(val):
        print("js innerText length:", val, flush=True)
        out = os.path.join(ROOT, "_shots", "mock_result.png")
        pix = app.primaryScreen().grabWindow(rw.winId())
        pix.save(out)
        print("saved", out, flush=True)
        finish()

    rw._page.runJavaScript("document.getElementById('content').innerText.length", cb)


def finish():
    try:
        ctrl.quit()
    except Exception:
        pass


QTimer.singleShot(500, start_flow)
QTimer.singleShot(900, lambda: poll_done(0))
app.exec_()
print("MOCK TEST DONE", flush=True)
