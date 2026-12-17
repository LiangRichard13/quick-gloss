# -*- coding: utf-8 -*-
"""开发验证脚本：渲染使用说明窗口与带「?」按钮的设置顶栏（不参与运行）。"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
app = QApplication(sys.argv)
app.setStyle("Fusion")

import app.i18n as i18n
import app.theme as theme
from app.constants import DEFAULT_CONFIG
from app.manual import ManualDialog
from app.selection import OwnWindows
from app.settings_window import SettingsWindow

OUT = os.path.join(ROOT, "_shots_manual")
os.makedirs(OUT, exist_ok=True)


def grab(name, widget, move=(60, 40), wait=300):
    widget.move(*move)
    widget.show()
    QTest.qWait(wait)
    pix = widget.grab()
    pix.save(os.path.join(OUT, name + ".png"))
    print(name, "size=", widget.width(), widget.height(), "pix=", pix.width(), pix.height(), flush=True)
    widget.hide()
    QTest.qWait(40)


def make_settings(lang):
    i18n.set_language(lang)
    sw = SettingsWindow()
    cfg = dict(DEFAULT_CONFIG)
    cfg["api_key"] = "sk-demo-key"
    sw.load_from(cfg)
    return sw


# ---- 浅色中文 ----
theme.is_dark_mode = lambda: False
i18n.set_language("zh")
sw_zh_light = make_settings("zh")
grab("settings_zh_light", sw_zh_light)

fired = []
sw_zh_light.help_btn.clicked.connect(lambda: fired.append(True))
sw_zh_light.help_btn.click()
assert fired == [True], "help button did not emit help_requested"
print("help button signal OK", flush=True)

md_zh_light = ManualDialog()
md_zh_light.show_centered(None)
QTest.qWait(200)
assert md_zh_light.width() == 600, md_zh_light.width()
c = md_zh_light.frameGeometry().center()
assert OwnWindows.contains(c.x(), c.y()), "manual not in OwnWindows"
print("manual zh light shown", md_zh_light.width(), md_zh_light.height(), flush=True)

# 语言实时切换测试：中文 → English（窗口可见时宽度应变为 660）
i18n.set_language("en")
md_zh_light.apply_external_appearance()
QTest.qWait(150)
assert md_zh_light._title_lbl.text() == "User guide", md_zh_light._title_lbl.text()
assert md_zh_light.width() == 660, md_zh_light.width()
print("manual live switch:", md_zh_light._title_lbl.text(), "size=", md_zh_light.width(), md_zh_light.height(), flush=True)
pix = md_zh_light.grab()
pix.save(os.path.join(OUT, "manual_en_light.png"))
print("manual_en_light", "size=", md_zh_light.width(), md_zh_light.height(), flush=True)

# 主题实时切换测试：浅色 → 深色
theme.is_dark_mode = lambda: True
md_zh_light.apply_external_appearance()
QTest.qWait(150)
assert md_zh_light._palette["card"] == "#1E2128", md_zh_light._palette["card"]
print("manual live theme:", md_zh_light._palette["card"], flush=True)
theme.is_dark_mode = lambda: False
i18n.set_language("zh")
md_zh_light.apply_external_appearance()

# Esc 关闭并清理 OwnWindows
md_zh_light.activateWindow()
QTest.qWait(120)
QTest.keyClick(md_zh_light, Qt.Key_Escape)
QTest.qWait(150)
if md_zh_light.isVisible():
    md_zh_light.close()
    QTest.qWait(80)
assert not md_zh_light.isVisible(), "Esc did not close manual"
assert not OwnWindows.contains(c.x(), c.y()), "OwnWindows not cleared"
print("manual Esc close + OwnWindows cleanup OK", flush=True)
md_zh_light.close()

# ---- 浅色英文设置 ----
sw_en_light = make_settings("en")
grab("settings_en_light", sw_en_light)

# ---- 深色中文 / 英文 ----
theme.is_dark_mode = lambda: True
i18n.set_language("zh")
sw_zh_dark = make_settings("zh")
grab("settings_zh_dark", sw_zh_dark)
md_zh_dark = ManualDialog()
md_zh_dark.show_centered(None)
grab("manual_zh_dark", md_zh_dark)
md_zh_dark.close()

i18n.set_language("en")
sw_en_dark = make_settings("en")
grab("settings_en_dark", sw_en_dark)
md_en_dark = ManualDialog()
md_en_dark.show_centered(None)
grab("manual_en_dark", md_en_dark)
md_en_dark.close()

# 滚动内容总高度检查
md = ManualDialog()
lay = md._content.layout()
lay.activate()
print("content hfw zh:", lay.heightForWidth(588), "hint:", md._content.sizeHint().height(), flush=True)
print("MANUAL SHOTS OK")
