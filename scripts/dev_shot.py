# -*- coding: utf-8 -*-
"""开发验证脚本：渲染示例结果窗/设置窗/悬浮按钮并截图（不参与运行）。"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication

QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
app = QApplication(sys.argv)
app.setStyle("Fusion")

from app.config import load_config
from app.floating_button import FloatingButton
from app.result_window import ResultWindow
from app.settings_window import SettingsWindow

DARK = os.environ.get("SHOT_DARK") == "1"
if DARK:
    import app.theme as _theme
    _theme.is_dark_mode = lambda: True
OUT = os.path.join(ROOT, "_shots_dark" if DARK else "_shots")
os.makedirs(OUT, exist_ok=True)

SAMPLE = """这段文本展示了**注意力机制**的核心思想：给定查询向量 $q$ 与键矩阵 $K$，注意力权重为：

$$\\mathrm{Attention}(Q,K,V)=\\mathrm{softmax}\\!\\left(\\frac{QK^{\\top}}{\\sqrt{d_k}}\\right)V$$

其中 $d_k$ 为键向量维度。当 $d_k$ 较大时，点积结果的方差随之增大，导致 softmax 梯度变小。因此需要除以 $\\sqrt{d_k}$ 进行缩放。

- 支持 **Markdown** 列表、`行内代码` 与表格
- 行内公式：$\\alpha^2 + \\beta^2 = \\gamma^2$，以及 \\(e^{i\\pi} + 1 = 0\\)
- 独立公式 \\[ \\int_{-\\infty}^{\\infty} e^{-x^2}\\,dx = \\sqrt{\\pi} \\]

| 符号 | 含义 |
| --- | --- |
| $Q$ | 查询矩阵 |
| $K$ | 键矩阵 |

> 引用：Transformer 论文 *Attention Is All You Need*。"""

rw = ResultWindow(font_key="medium")
rw.set_header("英文 → 简体中文")
rw.set_retranslate(lambda: None)
rw.set_source_text(SAMPLE)
rw.show_loading()
rw.show_near(60, 40)

idx = 0
chunks = [SAMPLE[i:i + 18] for i in range(0, len(SAMPLE), 18)]


def step():
    global idx
    if idx >= len(chunks):
        rw.finish_streaming(SAMPLE, retry_cb=lambda: None)
        QTimer.singleShot(2000, grab_result)
        return
    rw.push_chunk("".join(chunks[:idx + 1]))
    idx += 1
    QTimer.singleShot(25, step)


def grab_result():
    pix = app.primaryScreen().grabWindow(rw.winId())
    pix.save(os.path.join(OUT, "result_light.png"))
    print("result size", rw.width(), rw.height(), "pix", pix.width(), pix.height(), flush=True)
    rw.pinned = True
    rw.close()
    QTimer.singleShot(250, shot_settings)


def shot_settings():
    sw = SettingsWindow()
    sw.load_from(load_config())
    sw.move(80, 40)
    sw.show()
    sw.raise_()
    sw.activateWindow()
    QTimer.singleShot(800, lambda: grab_settings(sw))


def grab_settings(sw):
    pix = sw.grab()
    pix.save(os.path.join(OUT, "settings_light.png"))
    print("settings size", sw.width(), sw.height(), "pix", pix.width(), pix.height(), flush=True)
    sw.hide()
    fb = FloatingButton()
    fb.show_at(300, 300)
    QTimer.singleShot(500, lambda: grab_float(fb))


def grab_float(fb):
    pix = fb.grab()
    pix.save(os.path.join(OUT, "floating.png"))
    fb.hide()
    QTimer.singleShot(150, app.quit)


QTimer.singleShot(400, step)
app.exec_()
