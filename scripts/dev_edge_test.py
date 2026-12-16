# -*- coding: utf-8 -*-
"""开发验证脚本：错误提示、超长文本确认、未配置提示等边界界面流程。"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication

QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
app = QApplication(sys.argv)
app.setStyle("Fusion")

import app.controller as controller_mod  # noqa: E402
from app.constants import DEFAULT_CONFIG  # noqa: E402

CFG = dict(DEFAULT_CONFIG)
CFG.update(
    {
        "api_key": "test-key",
        "base_url": "http://127.0.0.1:9/v1",  # 不可达端口，触发连接错误
        "model": "mock-model",
        "max_chars": 5000,
    }
)
controller_mod.load_config = lambda: dict(CFG)
ctrl = controller_mod.TranslatorApp(app)

STEPS = []


def check_overlimit():
    win = ctrl.result_windows[-1]
    txt = win._overlay_label.text()
    ok = ("较长" in txt) and win._primary_btn.isVisible() and win._primary_btn.text() == "仍要翻译"
    print("overlimit overlay:", ok, "|", txt.replace("\n", " / "), flush=True)
    # 点击“仍要翻译” -> 进入翻译流程（预计连接失败）
    QTimer.singleShot(150, win._primary_btn.click)
    QTimer.singleShot(3200, check_error)


def check_error():
    wins = [w for w in ctrl.result_windows if not w._closed]
    if not wins:
        print("error overlay: NO WINDOW", flush=True)
        finish()
        return
    win = wins[-1]
    txt = win._overlay_label.text()
    ok = bool(txt) and win._primary_btn.isVisible() and win._primary_btn.text() == "重试"
    print("error overlay:", ok, "|", txt.replace("\n", " / "), flush=True)
    # 测试未配置 API Key 的提示
    ctrl.cfg["api_key"] = ""
    win.close()
    QTimer.singleShot(300, test_no_key)


def test_no_key():
    ctrl._really_translate("hello world", 120, 120)
    QTimer.singleShot(700, check_no_key)


def check_no_key():
    wins = [w for w in ctrl.result_windows if not w._closed]
    if not wins:
        print("no-key overlay: NO WINDOW", flush=True)
    else:
        win = wins[-1]
        txt = win._overlay_label.text()
        ok = ("尚未配置" in txt) and win._primary_btn.text() == "打开设置"
        print("no-key overlay:", ok, "|", txt.replace("\n", " / "), flush=True)
    finish()


def finish():
    for w in list(ctrl.result_windows):
        try:
            w.close()
        except Exception:
            pass
    QTimer.singleShot(200, ctrl.quit)


QTimer.singleShot(500, lambda: ctrl._handle_text("长文本测试" * 1500, 100, 100))
QTimer.singleShot(1200, check_overlimit)
app.exec_()
print("EDGE TEST DONE", flush=True)
