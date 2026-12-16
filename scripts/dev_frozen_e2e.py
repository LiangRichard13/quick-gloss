# -*- coding: utf-8 -*-
"""开发验证脚本：冻结版 exe 端到端测试（合成双击 -> 悬浮按钮 -> Ctrl+C 取词 -> Mock 流式 -> 渲染）。

pynput 1.8.2 的 GlobalHotKeys 会过滤 injected 事件，且 SetCursorPos 不会产生真实拖选，
因此这里用「合成双击非焦点区域」触发悬浮按钮，编辑器通过 selectAll 保持选区与焦点。
测试会临时写入配置并在结束后还原。
"""

import ctypes
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
(ROOT / "_shots").mkdir(exist_ok=True)
EXE = ROOT / "dist" / "WordTranslator" / "WordTranslator.exe"
APP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "WordTranslator"
CFG_PATH = APP_DIR / "config.json"

SELECTED_TEXT = "Attention is all you need: transformers rely solely on attention mechanisms."
ANSWER = (
    "**注意力机制**：Transformer 完全依赖注意力机制。\n\n"
    "$$\\mathrm{Attention}(Q,K,V)=\\mathrm{softmax}\\!\\left(\\frac{QK^{\\top}}{\\sqrt{d_k}}\\right)V$$\n\n"
    "其中 $d_k$ 为键向量维度。"
)
CHUNKS = [ANSWER[i:i + 6] for i in range(0, len(ANSWER), 6)]
REQUESTS = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("HTTP LOG:", fmt % args, flush=True)

    def log_error(self, fmt, *args):
        print("HTTP ERR:", fmt % args, flush=True)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        try:
            req = json.loads(raw)
        except Exception:
            req = {}
        REQUESTS.append(req)
        print('HTTP POST', self.path, 'stream=', req.get('stream'), 'model=', req.get('model'), flush=True)
        if req.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for ch in CHUNKS:
                chunk = {
                    "id": "x", "object": "chat.completion.chunk",
                    "created": int(time.time()), "model": "mock",
                    "choices": [{"index": 0, "delta": {"content": ch}, "finish_reason": None}],
                }
                self.wfile.write(b"data: " + json.dumps(chunk, ensure_ascii=False).encode() + b"\n\n")
                self.wfile.flush()
                time.sleep(0.02)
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


class LogServer(ThreadingHTTPServer):
    def get_request(self):
        conn, addr = super().get_request()
        print("TCP CONNECT from", addr, flush=True)
        return conn, addr


server = LogServer(("127.0.0.1", 0), Handler)
PORT = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()

cfg = {
    "provider": "自定义",
    "base_url": f"http://127.0.0.1:{PORT}/v1",
    "api_key": "test-key",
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
}

APP_DIR.mkdir(parents=True, exist_ok=True)
backup = CFG_PATH.read_bytes() if CFG_PATH.exists() else None
CFG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

from PyQt5.QtCore import QPoint, Qt, QTimer  # noqa: E402
from PyQt5.QtWidgets import QApplication, QLabel, QLineEdit, QVBoxLayout, QWidget  # noqa: E402
from pynput.mouse import Button, Controller  # noqa: E402

QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
app = QApplication(sys.argv)
host = QWidget()
host.setWindowTitle("Frozen Test Editor")
host.setWindowFlag(Qt.WindowStaysOnTopHint, True)
lay = QVBoxLayout(host)
edit = QLineEdit(SELECTED_TEXT)
edit.setMinimumHeight(34)
label = QLabel("non-focus area (double click here)")
label.setCursor(Qt.IBeamCursor)  # 模拟文本光标区域（程序仅在 I-beam 上触发手势）
label.setAlignment(Qt.AlignCenter)
label.setMinimumHeight(110)
lay.addWidget(edit)
lay.addWidget(label)
host.resize(620, 190)
host.move(220, 150)
host.show()
host.raise_()
host.activateWindow()
edit.setFocus()
edit.selectAll()

USE_SOURCE = os.environ.get("WT_TEST_SOURCE") == "1"
# 绕过系统代理，保证测试请求直连本地 Mock
child_env = dict(os.environ)
child_env["NO_PROXY"] = "127.0.0.1,localhost"
child_env["no_proxy"] = "127.0.0.1,localhost"
if USE_SOURCE:
    proc = subprocess.Popen([sys.executable, str(ROOT / "main.py")], cwd=str(ROOT), env=child_env)
else:
    proc = subprocess.Popen([str(EXE)], cwd=str(EXE.parent), env=child_env)

mc = Controller()
state = {"ok": False, "done": False, "click": (0, 0)}


def focus_and_select():
    try:
        u = ctypes.windll.user32
        u.keybd_event(0x12, 0, 0, 0)
        u.keybd_event(0x12, 0, 2, 0)
        u.SetForegroundWindow(int(host.winId()))
        u.BringWindowToTop(int(host.winId()))
    except Exception:
        pass
    host.raise_()
    edit.setFocus()
    edit.selectAll()


def do_double_click():
    focus_and_select()
    pt = label.mapToGlobal(QPoint(label.width() // 2, label.height() // 2))
    x, y = pt.x(), pt.y()
    state["click"] = (x, y)
    print("double click at", x, y, flush=True)
    mc.position = (x, y)
    time.sleep(0.1)
    for _ in range(2):
        mc.press(Button.left)
        time.sleep(0.05)
        mc.release(Button.left)
        time.sleep(0.12)
    QTimer.singleShot(900, click_float)


def click_float():
    if state["done"]:
        return
    cx, cy = state["click"]
    bx, by = cx + 14 + 19, cy + 16 + 19
    edit.selectAll()  # 保持选区，不 raise 宿主窗口（避免盖住悬浮按钮）
    print("click floating button at", bx, by, flush=True)
    mc.position = (bx, by)
    time.sleep(0.1)
    mc.press(Button.left)
    time.sleep(0.06)
    mc.release(Button.left)
    QTimer.singleShot(400, lambda: wait_request(0))


def wait_request(tries=0):
    if state["done"]:
        return
    streams = [r for r in REQUESTS if r.get("stream")]
    if streams:
        req = streams[-1]
        msgs = req.get("messages", [])
        user_msg = next((m.get("content") for m in msgs if m.get("role") == "user"), "")
        sys_msg = msgs[0].get("content", "") if msgs else ""
        state["ok"] = SELECTED_TEXT in (user_msg or "")
        print("REQUEST RECEIVED; selection match:", state["ok"], flush=True)
        print("system prompt mentions 简体中文:", "简体中文" in sys_msg, flush=True)
        QTimer.singleShot(2400, grab)
        return
    if tries > 70:
        print("TEST TIMEOUT: no request; exe alive:", proc.poll() is None, flush=True)
        finish()
        return
    QTimer.singleShot(120, lambda: wait_request(tries + 1))


def grab():
    if state["done"]:
        return
    pix = app.primaryScreen().grabWindow(0)
    out = ROOT / "_shots" / "frozen_fullscreen.png"
    pix.save(str(out))
    print("saved screenshot:", out, flush=True)
    finish()


def finish():
    if state["done"]:
        return
    state["done"] = True
    try:
        proc.terminate()
    except Exception:
        pass
    try:
        proc.wait(timeout=3)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        if backup is not None:
            CFG_PATH.write_bytes(backup)
        elif CFG_PATH.exists():
            CFG_PATH.unlink()
    except Exception as exc:
        print("restore config failed:", exc, flush=True)
    print("E2E TEST DONE ok=", state["ok"], flush=True)
    try:
        server.shutdown()
    except Exception:
        pass
    app.quit()


QTimer.singleShot(7000, do_double_click)
QTimer.singleShot(21000, finish)
app.exec_()
