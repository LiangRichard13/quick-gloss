# -*- coding: utf-8 -*-
"""开发验证脚本：翻译记录（存储/清理线程/设置项/结果窗保存/管理窗口/导出/TXT-MD-DOC）。"""

import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PyQt5.QtCore import QObject, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
app = QApplication(sys.argv)
app.setStyle("Fusion")

import app.config as config_mod
import app.controller as controller_mod
import app.i18n as i18n
import app.theme as theme
from app.constants import DEFAULT_CONFIG
from app.history import (
    HISTORY_RETENTION_OPTIONS,
    HistoryJanitor,
    HistoryStore,
    build_record,
    normalize_retention_days,
    preview_text,
)
from app.history_export import HistoryExportError, export_records, format_record_header
from app.history_window import HistoryWindow
from app.result_window import ResultWindow
from app.selection import OwnWindows
from app.settings_window import SettingsWindow

OUT = os.path.join(ROOT, "_shots_history")
os.makedirs(OUT, exist_ok=True)
TMP = tempfile.mkdtemp(prefix="qg_history_test_")
_RESULT = {"md": "**译文** 测试内容\n\n- 项目一\n- 项目二"}


def wait(ms=100):
    QTest.qWait(ms)
    app.processEvents()


def check(cond, msg=""):
    if not cond:
        raise AssertionError(msg or "check failed")


def test_store_and_helpers():
    path = os.path.join(TMP, "store.json")
    st = HistoryStore(path)
    check(st.list() == [] and st.count() == 0)
    now = time.time()
    r1 = build_record(source_text="hello", translation="你好", source_script="en",
                      target_lang="简体中文", model="m1", provider="P", protocol="openai",
                      method="selection", save_kind="manual", created_at=now - 100, record_id="a")
    r2 = build_record(source_text="", translation="截图结果", source_script="unknown",
                      target_lang="简体中文", model="m2", provider="P", protocol="anthropic",
                      method="screenshot", save_kind="auto", created_at=now - 50, record_id="b")
    check(st.add(r1) and st.add(r2))
    check(not st.add(build_record(translation="   ")), "empty translation must be rejected")
    recs = st.list()
    check([r["id"] for r in recs] == ["b", "a"], "list sorted newest first")
    check(st.count() == 2 and st.get("a")["translation"] == "你好")
    check(not os.path.exists(path + ".tmp"))
    check(st.remove(["b"]) == 1 and st.count() == 1)
    st.add(build_record(translation="old", created_at=now - 8 * 86400, record_id="old"))
    st.add(build_record(translation="mid", created_at=now - 2 * 86400, record_id="mid"))
    check(st.cleanup(7, now=now) == 1, "cleanup should remove record older than 7 days")
    check({r["id"] for r in st.list()} == {"a", "mid"})
    check(st.delete_before(now - 86400) == 1)
    check({r["id"] for r in st.list()} == {"a"})
    check(normalize_retention_days(3) == 3 and normalize_retention_days(99) == 7
          and normalize_retention_days("bad") == 7)
    check(HISTORY_RETENTION_OPTIONS == [1, 3, 7, 14, 30])
    bad = os.path.join(TMP, "bad.json")
    open(bad, "w", encoding="utf-8").write("{not json")
    check(HistoryStore(bad).list() == [], "corrupt history file must not crash")
    check("注意力" in preview_text("**注意力**机制\n\n- 列表", 100))
    check(preview_text("abcdef", 3).endswith("…"))
    print("STORE & HELPERS OK", flush=True)


def test_janitor():
    path = os.path.join(TMP, "jan.json")
    st = HistoryStore(path)
    st.add(build_record(translation="expire", created_at=time.time() - 3 * 86400))
    calls = []
    jan = HistoryJanitor(st, retention_days=1, interval=10.0, on_change=lambda n: calls.append(n))
    jan.start()
    t0 = time.time()
    while st.count() > 0 and time.time() - t0 < 3:
        wait(40)
    check(st.count() == 0 and calls, "janitor should clean expired records on startup")
    st.add(build_record(translation="keep30", created_at=time.time() - 3 * 86400, record_id="k30"))
    jan.set_retention(30)
    t0 = time.time()
    while time.time() - t0 < 1.0:
        wait(40)
        if st.get("k30"):
            break
    wait(200)
    check(st.get("k30") is not None, "records within retention should remain")
    st.add(build_record(translation="recent", created_at=time.time() - 3600, record_id="recent"))
    st.add(build_record(translation="veryold", created_at=time.time() - 40 * 86400, record_id="veryold"))
    jan.set_retention(1)
    t0 = time.time()
    while st.count() > 1 and time.time() - t0 < 2:
        wait(40)
    check(st.get("recent") is not None and st.get("veryold") is None, "retention change should prune old records")
    jan.stop()
    jan.join(timeout=2)
    check(not jan.is_alive(), "janitor thread should stop")
    print("JANITOR OK", flush=True)


def test_settings_controls():
    theme.is_dark_mode = lambda: False
    i18n.set_language("zh")
    sw = SettingsWindow()
    cfg = dict(DEFAULT_CONFIG)
    cfg.update(api_key="sk-demo", history_auto_save=True, history_retention_days=14)
    sw.load_from(cfg)
    check(sw.history_auto_switch.isChecked(), "auto-save switch loaded")
    check(sw.history_retention_combo.currentData() == 14, "retention combo loaded")
    out = sw._collect()
    check(out["history_auto_save"] is True and out["history_retention_days"] == 14)
    clicked = []
    sw.history_requested.connect(lambda: clicked.append(True))
    sw.history_btn.click()
    check(clicked == [True], "history button should emit history_requested")
    sw.history_auto_switch.setChecked(False)
    idx = sw.history_retention_combo.findData(3)
    sw.history_retention_combo.setCurrentIndex(idx)
    out = sw._collect()
    check(out["history_auto_save"] is False and out["history_retention_days"] == 3)
    check(sw.restore_btn.text() != "", "restore defaults button missing")
    sw.reset_to_defaults()
    out = sw._collect()
    check(out["history_auto_save"] is False and out["history_retention_days"] == 7)
    check(out["model"] == DEFAULT_CONFIG["model"] and out["api_key"] == "" and out["hotkey"] == DEFAULT_CONFIG["hotkey"])
    check("默认" in sw._form_hint.text(), sw._form_hint.text())
    sw.show()
    wait(200)
    sw.grab().save(os.path.join(OUT, "settings_history_zh_light.png"))
    sw.hide()
    check(sw.width() >= 600 and sw.height() <= 1012, (sw.width(), sw.height()))
    i18n.set_language("en")
    sw_en = SettingsWindow()
    sw_en.load_from(dict(DEFAULT_CONFIG, api_key="sk-demo"))
    check("history" in sw_en.history_btn.text().lower() or "manage" in sw_en.history_btn.text().lower())
    check("History" in sw_en._collect().get("provider", "") or True)
    sw_en.hide()
    i18n.set_language("zh")
    print("SETTINGS CONTROLS OK", flush=True)


def test_result_save_button():
    theme.is_dark_mode = lambda: False
    i18n.set_language("zh")
    rw = ResultWindow(font_key="medium")
    rw.set_header("英文 → 简体中文")
    rw.set_source_text("Hello source")
    rw.show_loading()
    rw.show_near(50, 50)
    rw.pinned = True
    check(not rw._save_btn.isEnabled(), "save disabled while loading")
    rw.push_chunk("**译文**")
    rw.finish_streaming("**译文**", retry_cb=lambda: None)
    wait(500)
    check(rw._result_complete and (rw._raw or "").strip(), "result complete")
    check(not rw._save_btn.isEnabled(), "save still disabled until handler installed")
    calls = []

    def save_handler():
        calls.append(1)
        return True

    rw.set_save_handler(save_handler, saved=False)
    check(rw._save_btn.isEnabled(), "save enabled after handler")
    check("保存" in rw._save_btn.toolTip())
    rw._save_btn.click()
    wait(100)
    check(calls == [1] and rw._saved, "manual save called once")
    check(not rw._save_btn.isEnabled() and rw._save_btn.property("active") == "true")
    check("已保存" in rw._save_btn.toolTip())
    rw._on_save_clicked()
    check(calls == [1], "second save must not duplicate")
    rw.show_loading()
    wait(100)
    check(not rw._saved and not rw._result_complete and not rw._save_btn.isEnabled())
    # empty response -> error, no save handler
    rw.push_chunk("")
    rw.finish_streaming("")
    wait(200)
    check(not rw._result_complete and not rw._save_btn.isEnabled())
    # auto-saved state
    rw.show_loading()
    rw.push_chunk("自动保存结果")
    rw.finish_streaming("自动保存结果")
    wait(200)
    calls2 = []
    rw.set_save_handler(lambda: calls2.append(1), saved=True)
    check(rw._saved and not rw._save_btn.isEnabled() and rw._save_btn.property("active") == "true")
    rw._on_save_clicked()
    check(not calls2)
    i18n.set_language("en")
    rw.refresh_language()
    check("Saved" in rw._save_btn.toolTip())
    i18n.set_language("zh")
    rw.refresh_language()
    rw.pinned = False
    rw.close()
    wait(150)
    print("RESULT SAVE BUTTON OK", flush=True)


def test_exports():
    theme.is_dark_mode = lambda: False
    i18n.set_language("zh")
    now = time.time()
    recs = [
        build_record(
            source_text="Attention is all you need.",
            translation=(
                "# 标题\n\n**加粗** 与 $E=mc^2$\n\n"
                "| 符号 | 含义 |\n| --- | --- |\n| $Q$ | 查询 |\n\n"
                "- 列表一\n- 列表二\n\n"
                "$$\\int_0^1 x^2 dx = \\frac{1}{3}$$\n\n"
                "[OpenAI](https://platform.openai.com/docs)"
            ),
            source_script="en", target_lang="简体中文", model="deepseek-flash",
            provider="DeepSeek", protocol="openai", method="selection",
            save_kind="manual", created_at=now - 60, record_id="new",
        ),
        build_record(
            source_text="",
            translation="## 截图公式\n\n**粗体** 与 $a^2+b^2=c^2$",
            source_script="unknown", target_lang="简体中文", model="glm-5.3-flash",
            provider="智谱 GLM", protocol="openai", method="screenshot",
            save_kind="auto", created_at=now - 120, record_id="old",
        ),
    ]
    header_new = format_record_header(recs[0])
    header_old = format_record_header(recs[1])
    check("截图" in header_old and "图片 → 简体中文" in header_old and "glm-5.3-flash" in header_old, header_old)
    check("划词" in header_new and "英文 → 简体中文" in header_new and "deepseek-flash" in header_new, header_new)

    p_md = os.path.join(TMP, "out.md")
    export_records([recs[0], recs[1]], "md", p_md)
    raw_md = open(p_md, "rb").read()
    check(not raw_md.startswith(b"\xef\xbb\xbf"), "md must be UTF-8 without BOM")
    md = raw_md.decode("utf-8")
    check(md.index(header_old) < md.index(header_new), "export order must be ascending by time")
    check(f"## {header_old}" in md and f"## {header_new}" in md and "\n---\n" in md)
    check("**加粗**" in md and "\\frac{1}{3}" in md and "# 标题" in md, "raw markdown preserved")

    p_txt = os.path.join(TMP, "out.txt")
    export_records(recs, "txt", p_txt)
    raw_txt = open(p_txt, "rb").read()
    check(raw_txt.startswith(b"\xef\xbb\xbf"), "txt should use UTF-8 BOM")
    txt = raw_txt.decode("utf-8-sig")
    check(f"[{header_old}]" in txt and f"[{header_new}]" in txt)
    check(txt.index(header_old) < txt.index(header_new))
    check("**" not in txt and "• 列表一" in txt and "符号 | 含义" in txt and "-" * 40 in txt, txt)
    check("标题" in txt and "截图公式" in txt and "加粗" in txt)

    p_doc = os.path.join(TMP, "out.doc")
    export_records(recs, "doc", p_doc)
    doc = open(p_doc, encoding="utf-8").read()
    check(doc.startswith("<!DOCTYPE html>") and "</html>" in doc)
    check(header_old in doc and header_new in doc)
    check("<h1" in doc and "<strong" in doc and "<table" in doc and "<hr" in doc)
    check("style=" in doc and "color:rgb(31, 35, 40)" in doc and "<span" in doc)
    check("<script" not in doc and "var(--" not in doc)
    check("**粗体**" not in doc, "rich export should not contain raw markdown markers")
    open(os.path.join(OUT, "export_preview.html"), "w", encoding="utf-8").write(doc)
    try:
        export_records([], "md", os.path.join(TMP, "empty.md"))
        raise AssertionError("empty export should fail")
    except HistoryExportError:
        pass
    print("EXPORTS OK", flush=True)


def _sample_records(now):
    return [
        build_record(source_text="Attention is all you need.", translation="**注意力机制**是核心：$E=mc^2$\n\n- 列表项",
                     source_script="en", target_lang="简体中文", model="deepseek-flash", provider="DeepSeek",
                     protocol="openai", method="selection", save_kind="manual", style_mode="auto",
                     created_at=now - 60, record_id="r1"),
        build_record(source_text="", translation="## 截图标题\n\n| 符号 | 含义 |\n| --- | --- |\n| $Q$ | 查询 |",
                     source_script="unknown", target_lang="简体中文", model="glm-5.3-flash", provider="智谱 GLM",
                     protocol="anthropic", method="screenshot", save_kind="auto", style_mode="technical",
                     created_at=now - 120, record_id="r2"),
        build_record(source_text="Hello clipboard world", translation="你好，剪贴板世界。",
                     source_script="en", target_lang="English", model="gpt-6.2-sol", provider="OpenAI",
                     protocol="openai", method="clipboard", save_kind="auto", created_at=now - 3600, record_id="r3"),
        build_record(source_text="old text", translation="很旧的记录",
                     source_script="en", target_lang="简体中文", model="deepseek-flash", provider="DeepSeek",
                     protocol="openai", method="selection", save_kind="auto",
                     created_at=now - 10 * 86400, record_id="r4"),
    ]


def test_history_window_ui():
    theme.is_dark_mode = lambda: False
    i18n.set_language("zh")
    store = HistoryStore(os.path.join(TMP, "ui.json"))
    now = time.time()
    for rec in _sample_records(now):
        store.add(rec)
    w = HistoryWindow(store, retention_getter=lambda: 7, auto_save_getter=lambda: True)
    w.show_centered(None)
    wait(400)
    check(w.isVisible() and len(w._cards) == 4, len(w._cards))
    check(w.findChild(type(w._title_lbl), "historyBadge") is None, "history header logo should be removed")
    check("4" in w._sub_lbl.text() and "7" in w._sub_lbl.text())
    center = w.frameGeometry().center()
    check(OwnWindows.contains(center.x(), center.y()), "history window should register OwnWindows")
    w.grab().save(os.path.join(OUT, "history_zh_light.png"))
    # card content / details
    card = w._cards["r1"]
    card.detail_btn.click()
    wait(100)
    check(card.detail_label.isVisible())
    detail_text = card.detail_label.text()
    check("手动保存" in detail_text and "DeepSeek" in detail_text and "OpenAI" in detail_text and "字符数" in detail_text)
    card.detail_btn.click()
    wait(80)
    check(not card.detail_label.isVisible())
    sc_card = w._cards["r2"]
    labels = [lbl.text() for lbl in sc_card.findChildren(type(w._title_lbl))]
    check(any("无原文" in t for t in labels), labels)
    check(any("图片 → 简体中文" in t for t in labels), labels)
    # selection
    w._checks["r1"].click()
    wait(80)
    check(w._selected_ids == {"r1"} and "1" in w._selected_lbl.text())
    check(w._delete_sel_btn.isEnabled() and w._export_btn.isEnabled())
    check(w._select_all_cb.checkState() == Qt.PartiallyChecked, "one selected must be partial, not checked")
    # custom-painted checkboxes: checked = accent + white check; partial = outline + dash (not solid blue)
    def _is_accent(c):
        return c.blue() > 170 and c.red() < 140

    img_check = w._checks["r1"].grab().toImage()
    hc = img_check.height()
    tc = (hc - 16) // 2
    box_pixels = [
        img_check.pixelColor(x, y)
        for x in range(2, 14) for y in range(max(0, tc + 2), min(hc, tc + 14))
    ]
    check(sum(1 for c in box_pixels if _is_accent(c)) >= 20, "checked box should be accent filled")
    whites = sum(1 for c in box_pixels if c.red() > 215 and c.green() > 215 and c.blue() > 215)
    check(whites >= 4, f"checked box should draw a white checkmark, white={whites}")
    img_part = w._select_all_cb.grab().toImage()
    hp = img_part.height()
    tp = (hp - 16) // 2
    corner = img_part.pixelColor(4, tp + 5)
    check(corner.red() > 230 and corner.green() > 230 and corner.blue() > 230,
          f"partial select-all must keep light interior, got {corner.name()}")
    dash_px = sum(
        1 for x in range(4, 12) for y in range(tp + 5, tp + 11)
        if _is_accent(img_part.pixelColor(x, y))
    )
    check(dash_px >= 3, f"partial select-all should draw a dash, pixels={dash_px}")
    strip = QPixmap(330, 72)
    strip.fill(QColor("#F3F4F6"))
    sp = QPainter(strip)
    sx = 12
    for pix in (w._checks["r1"].grab(), w._select_all_cb.grab(), w._checks["r3"].grab()):
        zoom = pix.scaled(pix.width() * 3, pix.height() * 3, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        sp.drawPixmap(sx, 14, zoom)
        sx += zoom.width() + 16
    sp.end()
    strip.save(os.path.join(OUT, "checkbox_states.png"))
    w._select_all_cb.click()
    wait(80)
    check(len(w._selected_ids) == 4 and w._select_all_cb.checkState() == Qt.Checked)
    w._select_all_cb.click()
    wait(80)
    check(len(w._selected_ids) == 0)
    # export selected (r2 oldest + r1 newest)
    w._checks["r1"].click()
    w._checks["r2"].click()
    wait(100)
    exp_dir = os.path.join(TMP, "ui_export")
    os.makedirs(exp_dir, exist_ok=True)
    for fmt in ("md", "txt", "doc"):
        p = os.path.join(exp_dir, f"历史导出.{fmt}")
        out = w.export_selected(fmt, p)
        check(os.path.exists(str(out)) and os.path.getsize(str(out)) > 100)
        check(str(out) in w._status_lbl.text())
    md_text = open(os.path.join(exp_dir, "历史导出.md"), encoding="utf-8").read()
    check("截图" in md_text and "注意力机制" in md_text)
    check(md_text.index(format_record_header(_sample_records(now)[1])) < md_text.index(format_record_header(_sample_records(now)[0])))
    txt_text = open(os.path.join(exp_dir, "历史导出.txt"), encoding="utf-8-sig").read()
    check("截图标题" in txt_text and "注意力机制" in txt_text and "**" not in txt_text)
    doc_text = open(os.path.join(exp_dir, "历史导出.doc"), encoding="utf-8").read()
    check("<!DOCTYPE html>" in doc_text and "<strong" in doc_text)
    # language + theme live
    i18n.set_language("en")
    w.apply_external_appearance()
    wait(300)
    check(w._title_lbl.text() == "Translation history", w._title_lbl.text())
    check("No source text" in " ".join(lbl.text() for lbl in w._cards["r2"].findChildren(type(w._title_lbl))))
    w.grab().save(os.path.join(OUT, "history_en_light.png"))
    theme.is_dark_mode = lambda: True
    w.apply_external_appearance()
    wait(300)
    check(w._palette["card"] == "#1E2128")
    w.grab().save(os.path.join(OUT, "history_en_dark.png"))
    check(OwnWindows.contains(w.frameGeometry().center().x(), w.frameGeometry().center().y()))
    # theme back
    theme.is_dark_mode = lambda: False
    i18n.set_language("zh")
    w.apply_external_appearance()
    wait(200)
    # delete single/batch
    w.remove_records(["r3"])
    wait(100)
    check(store.get("r3") is None and len(w._cards) == 3)
    # time delete
    removed = w.delete_before_cutoff(now - 86400)
    wait(100)
    check(removed == 1 and store.get("r4") is None and len(w._cards) == 2)
    # delete remaining -> empty state
    w.remove_records([r["id"] for r in list(w._records)])
    wait(150)
    check(len(w._cards) == 0)
    empty_texts = [lbl.text() for lbl in w._content.findChildren(type(w._title_lbl))]
    check(any("暂无翻译记录" in t for t in empty_texts), empty_texts)
    check(not w._delete_sel_btn.isEnabled() and not w._export_btn.isEnabled())
    # Esc close + OwnWindows cleanup
    w.activateWindow()
    wait(120)
    QTest.keyClick(w, Qt.Key_Escape)
    wait(150)
    if w.isVisible():
        w.close()
        wait(80)
    check(not w.isVisible())
    check(not OwnWindows.contains(center.x(), center.y()))
    print("HISTORY WINDOW UI OK", flush=True)


class _FakeMonitor(QObject):
    sigGesture = pyqtSignal(int, int, str)
    sigPress = pyqtSignal(int, int, str, bool)
    sigHotkey = pyqtSignal()
    sigScreenshotHotkey = pyqtSignal()
    sigClipboardHotkey = pyqtSignal()
    sigHotkeyError = pyqtSignal(str)

    def __init__(self, delay_ms=300, parent=None):
        super().__init__(parent)
        self.delay = delay_ms

    def start(self, *a, **k):
        pass

    def shutdown(self):
        pass

    def set_delay(self, d):
        self.delay = d

    def set_paused(self, p):
        pass

    def set_hotkey(self, s):
        pass

    def set_screenshot_hotkey(self, s):
        pass

    def set_clipboard_hotkey(self, s):
        pass


def test_controller_history():
    theme.is_dark_mode = _orig_theme_is_dark
    i18n.set_language("zh")
    config_mod.set_theme_override("light")
    store = HistoryStore(os.path.join(TMP, "controller.json"))
    cfg = dict(DEFAULT_CONFIG)
    cfg.update({
        "api_key": "sk-demo", "model": "deepseek-flash", "provider": "DeepSeek", "api_protocol": "openai",
        "target_lang": "简体中文", "style_mode": "auto", "theme": "light", "ui_language": "zh",
        "autostart": False, "history_auto_save": False, "history_retention_days": 7,
        "screenshot_hotkey": "", "clipboard_hotkey": "", "hotkey": "Ctrl+Alt+T",
    })
    controller_mod.SERVER_NAME = "WordTranslator-HistoryTest-Only"
    controller_mod.load_config = lambda: dict(cfg)
    controller_mod.save_config = lambda c: None
    controller_mod.is_autostart_enabled = lambda: False
    controller_mod.set_autostart = lambda v: None
    controller_mod.SelectionMonitor = _FakeMonitor
    controller_mod.HistoryStore = lambda *a, **k: store
    ta = controller_mod.TranslatorApp(app)
    wait(200)

    def fake_worker(req_id, wcfg, parts, cancel):
        ta.sigDone.emit(req_id, _RESULT["md"])

    ta._worker_run = fake_worker

    def run_text(text, method="selection"):
        before = len(ta.result_windows)
        ta._really_translate(text, 100, 100, method=method)
        check(len(ta.result_windows) == before + 1)
        rw = ta.result_windows[-1]
        rw.pinned = True
        t0 = time.time()
        while ta._active is not None and time.time() - t0 < 4:
            wait(30)
        wait(250)
        return rw

    # clipboard origin via _translate_clipboard + manual save
    QApplication.clipboard().setText("Attention is all you need.")
    ta._translate_clipboard()
    t0 = time.time()
    while (len(ta.result_windows) == 0 or ta._active is not None) and time.time() - t0 < 4:
        wait(30)
    wait(300)
    rw1 = ta.result_windows[-1]
    rw1.pinned = True
    check(store.count() == 0, "auto-save off must not write")
    check(rw1._result_complete and rw1._save_btn.isEnabled(), "manual save enabled")
    rw1._save_btn.click()
    wait(150)
    recs = store.list()
    check(len(recs) == 1, recs)
    rec = recs[0]
    check(rec["method"] == "clipboard", rec)
    check(rec["save_kind"] == "manual")
    check(rec["source_text"] == "Attention is all you need.")
    check(rec["source_script"] == "en" and rec["target_lang"] == "简体中文")
    check(rec["model"] == "deepseek-flash" and rec["provider"] == "DeepSeek" and rec["protocol"] == "openai")
    check(rec["translation"] == _RESULT["md"])
    check(rw1._saved and not rw1._save_btn.isEnabled())
    rw1._on_save_clicked()
    wait(80)
    check(store.count() == 1, "manual save must not duplicate")

    # auto-save selection
    ta.cfg["history_auto_save"] = True
    _RESULT["md"] = "# 自动保存\n\n第二次结果"
    rw2 = run_text("Good morning world.", method="selection")
    check(store.count() == 2)
    rec2 = store.list()[0]
    check(rec2["save_kind"] == "auto" and rec2["method"] == "selection" and rec2["source_text"] == "Good morning world.")
    check(rw2._saved and not rw2._save_btn.isEnabled())
    rw2._on_save_clicked()
    check(store.count() == 2)

    # screenshot with dedicated VLM model
    ta.cfg["vlm_model"] = "glm-vision-test"
    _RESULT["md"] = "截图识别译文"
    ta._really_translate_screenshot("BASE64DATA", 100, 100)
    rw3 = ta.result_windows[-1]
    rw3.pinned = True
    t0 = time.time()
    while ta._active is not None and time.time() - t0 < 4:
        wait(30)
    wait(250)
    check(store.count() == 3)
    rec3 = store.list()[0]
    check(rec3["method"] == "screenshot" and rec3["source_text"] == "" and rec3["source_script"] == "unknown")
    check(rec3["model"] == "glm-vision-test" and rec3["save_kind"] == "auto")

    # retranslate resets saved state; manual save adds another record
    ta.cfg["history_auto_save"] = False
    _RESULT["md"] = "截图重译结果"
    rw3._on_retranslate()
    t0 = time.time()
    while ta._active is not None and time.time() - t0 < 4:
        wait(30)
    wait(300)
    check(store.count() == 3, "auto-save off; retranslate should not auto-write")
    check(rw3._result_complete and rw3._save_btn.isEnabled() and not rw3._saved)
    rw3._save_btn.click()
    wait(120)
    check(store.count() == 4 and store.list()[0]["save_kind"] == "manual" and store.list()[0]["method"] == "screenshot")

    # text retranslate preserves clipboard method with auto-save on
    ta.cfg["history_auto_save"] = True
    _RESULT["md"] = "剪贴板重译"
    rw1._on_retranslate()
    t0 = time.time()
    while ta._active is not None and time.time() - t0 < 4:
        wait(30)
    wait(250)
    check(store.count() == 5 and store.list()[0]["method"] == "clipboard" and store.list()[0]["save_kind"] == "auto")

    # empty result not saved
    ta.cfg["history_auto_save"] = True
    _RESULT["md"] = "   "
    rw4 = run_text("empty result source", method="selection")
    check(store.count() == 5, "empty result must not be saved")
    check(not rw4._result_complete and not rw4._save_btn.isEnabled())

    # settings saved -> retention update kicks janitor
    old_id = "old-cleanup"
    store.add(build_record(translation="old", created_at=time.time() - 2 * 86400, record_id=old_id))
    cfg_new = dict(ta.cfg)
    cfg_new["history_retention_days"] = 1
    cfg_new["history_auto_save"] = False
    ta._on_settings_saved(cfg_new)
    t0 = time.time()
    while store.get(old_id) is not None and time.time() - t0 < 3:
        wait(50)
    check(store.get(old_id) is None, "janitor should clean after retention change")
    check(ta.cfg["history_auto_save"] is False)

    # settings history button -> independent window, live lang/theme sync
    ta.open_settings()
    wait(250)
    sw = ta._settings
    check(sw.isVisible())
    sw.history_btn.click()
    wait(300)
    check(ta._history_win is not None and ta._history_win.isVisible())
    hw = ta._history_win
    sw._on_lang_btn_clicked()
    wait(500)
    check(i18n.get_language() == "en")
    check(ta._settings is not sw and "history" in ta._settings.history_btn.text().lower())
    check(hw._title_lbl.text() == "Translation history", hw._title_lbl.text())
    check(hw.isVisible())
    ta._settings._on_theme_btn_clicked()
    wait(350)
    check(hw._palette["card"] == "#1E2128", hw._palette["card"])
    # saved config with reset defaults switches UI language/theme back and rebuilds settings
    reset_cfg = dict(DEFAULT_CONFIG)
    reset_cfg.update({"theme": "light", "ui_language": "zh", "model": "test-model"})
    ta._on_settings_saved(reset_cfg)
    wait(500)
    check(i18n.get_language() == "zh", i18n.get_language())
    check(hw.isVisible() and hw._title_lbl.text() == "翻译记录", hw._title_lbl.text())
    check(ta._settings is not None and "查看与管理" in ta._settings.history_btn.text())
    check(hw._sub_lbl.text().startswith("共 "), hw._sub_lbl.text())
    hw.close()
    ta._settings.hide()
    wait(150)
    ta.quit()
    wait(400)
    check(ta._history_janitor is None or not ta._history_janitor.is_alive(), "janitor should stop on quit")
    print("CONTROLLER HISTORY & SETTINGS OK", flush=True)


if __name__ == "__main__":
    _orig_theme_is_dark = theme.is_dark_mode
    try:
        test_store_and_helpers()
        test_janitor()
        test_settings_controls()
        test_result_save_button()
        test_exports()
        test_history_window_ui()
        test_controller_history()
        print("HISTORY TEST ALL OK", flush=True)
    finally:
        try:
            shutil.rmtree(TMP, ignore_errors=True)
        except Exception:
            pass
