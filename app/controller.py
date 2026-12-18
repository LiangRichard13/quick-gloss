# -*- coding: utf-8 -*-
"""主控制器：串联托盘、全局监听、悬浮按钮、结果窗口与翻译流程。"""

import sys
import threading
import time

from PyQt5.QtCore import QObject, QPoint, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QCursor, QFont, QIcon, QLinearGradient, QPainter, QPixmap
from PyQt5.QtNetwork import QLocalServer, QLocalSocket
from PyQt5.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .clipboard_util import get_clipboard_seq, restore_clipboard, send_ctrl_c, snapshot_clipboard
from .config import is_autostart_enabled, load_config, save_config, set_autostart, set_theme_override
from .debug_log import dlog
from .i18n import get_language, is_en, script_label, set_language, target_label, tr
from .constants import APP_TITLE, SCRIPT_LABELS
from .floating_button import FloatingButton
from .history import HistoryJanitor, HistoryStore, build_record, normalize_retention_days
from .result_window import ResultWindow
from .selection import SelectionMonitor
from .settings_window import SettingsWindow
from .theme import current_palette, menu_qss
from .translator import build_messages, build_screenshot_messages, decide_direction, friendly_error, split_text_chunks, stream_translate

SERVER_NAME = "WordTranslator-SingleInstance"


def make_app_icon() -> QIcon:
    from .brand import draw_quickgloss_logo

    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        m = max(0.5, size * 0.04)
        draw_quickgloss_logo(p, QRectF(m, m, size - 2 * m, size - 2 * m), circle=False)
        p.end()
        icon.addPixmap(pm)
    return icon


class TranslatorApp(QObject):
    sigChunk = pyqtSignal(int, str)
    sigProgress = pyqtSignal(int, int, int)
    sigDone = pyqtSignal(int, str)
    sigFail = pyqtSignal(int, str)
    sigHistoryChanged = pyqtSignal()

    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.cfg = load_config()
        set_theme_override(self.cfg.get("theme", "system"))
        set_language(self.cfg.get("ui_language", "zh"))
        self.paused = False
        self.result_windows = []
        self._active = None
        self._req_counter = 0
        self._clip_state = None
        self._settings = None
        self._overlay = None
        self._manual = None
        self._history_win = None
        self._history_janitor = None

        if not self._acquire_single_instance():
            sys.exit(0)

        self.sigChunk.connect(self._on_chunk)
        self.sigProgress.connect(self._on_progress)
        self.sigDone.connect(self._on_done)
        self.sigFail.connect(self._on_fail)
        self.sigHistoryChanged.connect(self._on_history_changed)

        self.history = HistoryStore()
        self._history_janitor = HistoryJanitor(
            self.history,
            retention_days=normalize_retention_days(self.cfg.get("history_retention_days", 7)),
            on_change=lambda _removed: self.sigHistoryChanged.emit(),
        )
        self._history_janitor.start()

        self._clip_timer = QTimer(self)
        self._clip_timer.setInterval(15)
        self._clip_timer.timeout.connect(self._poll_clipboard)

        self._icon = make_app_icon()
        app.setWindowIcon(self._icon)
        self._init_tray()

        self.floating = FloatingButton(
            size=int(self.cfg.get("float_size", 38)),
            offset_x=int(self.cfg.get("float_offset_x", 14)),
            offset_y=int(self.cfg.get("float_offset_y", 16)),
        )
        self.floating.clicked.connect(self._on_floating_clicked)
        self.floating.setToolTip(tr("QuickGloss · 点击翻译选中文本", "QuickGloss · Click to translate selected text"))

        self.monitor = SelectionMonitor(delay_ms=int(self.cfg.get("delay_ms", 300)))
        self.monitor.sigGesture.connect(self._on_gesture)
        self.monitor.sigPress.connect(self._on_global_press)
        self.monitor.sigHotkey.connect(self._on_hotkey)
        self.monitor.sigScreenshotHotkey.connect(self._on_screenshot_hotkey)
        self.monitor.sigClipboardHotkey.connect(self._on_clipboard_hotkey)
        self.monitor.sigHotkeyError.connect(self._on_hotkey_error)
        self.monitor.start(
            self.cfg.get("hotkey", "Ctrl+Alt+T"),
            self.cfg.get("screenshot_hotkey", "Ctrl+Alt+S"),
            self.cfg.get("clipboard_hotkey", "Ctrl+Alt+V"),
        )
        dlog('app started; api_key_set=', bool((self.cfg.get('api_key') or '').strip()), 'base_url=', self.cfg.get('base_url'), 'model=', self.cfg.get('model'), 'trigger=', self.cfg.get('trigger_mode'))

        # 首次运行尚未配置 API Key 时，自动打开设置窗口
        if not (self.cfg.get("api_key") or "").strip():
            QTimer.singleShot(350, self.open_settings)

    # ---------- 单实例 ----------
    def _acquire_single_instance(self) -> bool:
        self._server = QLocalServer(self)
        # 先尝试连接已有实例（不要先 removeServer，否则会破坏第一个实例的管道导致多开）
        sock = QLocalSocket()
        sock.connectToServer(SERVER_NAME)
        if sock.waitForConnected(250):
            sock.write(b"show-settings")
            sock.flush()
            sock.waitForBytesWritten(400)
            try:
                sock.disconnectFromServer()
            except Exception:
                pass
            return False
        # 没有已有实例：清理陈旧名称后监听
        QLocalServer.removeServer(SERVER_NAME)
        if self._server.listen(SERVER_NAME):
            self._server.newConnection.connect(self._on_new_connection)
            return True
        # 极小概率与另一启动中的实例竞态，再尝试连接一次
        sock2 = QLocalSocket()
        sock2.connectToServer(SERVER_NAME)
        if sock2.waitForConnected(400):
            sock2.write(b"show-settings")
            sock2.flush()
            sock2.waitForBytesWritten(400)
        return False

    def _on_new_connection(self):
        sock = self._server.nextPendingConnection()
        if sock is None:
            return
        try:
            sock.waitForReadyRead(200)
            data = bytes(sock.readAll())
            if b"show" in data:
                self.open_settings()
        except Exception:
            pass
        try:
            sock.disconnectFromServer()
        except Exception:
            pass

    # ---------- 托盘 ----------
    def _init_tray(self):
        p = current_palette()
        self.tray = QSystemTrayIcon(self._icon, self)
        menu = QMenu()
        menu.setWindowFlags(menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WA_TranslucentBackground, True)
        menu.setStyleSheet(menu_qss(p))
        self.act_settings = menu.addAction("设置…")
        self.act_settings.triggered.connect(self.open_settings)
        self.act_screenshot = menu.addAction("截图翻译")
        self.act_screenshot.triggered.connect(self._start_screenshot_capture)
        self.act_clipboard = menu.addAction("翻译剪贴板")
        self.act_clipboard.triggered.connect(self._translate_clipboard)
        self.act_pause = menu.addAction("暂停划词监控")
        self.act_pause.setCheckable(True)
        self.act_pause.toggled.connect(self._on_pause_toggled)
        menu.addSeparator()
        self.act_quit = menu.addAction("退出")
        self.act_quit.triggered.connect(self.quit)
        self.menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.menu.aboutToShow.connect(self._refresh_menu_theme)
        self._refresh_tray_texts()
        self.tray.show()

    def _refresh_menu_theme(self):
        try:
            self._refresh_tray_texts()
            self.menu.setStyleSheet(menu_qss(current_palette()))
        except Exception:
            pass

    def _refresh_tray_texts(self):
        try:
            self.act_settings.setText(tr("设置…", "Settings…"))
            self.act_screenshot.setText(tr("截图翻译", "Screenshot translation"))
            self.act_clipboard.setText(tr("翻译剪贴板", "Translate clipboard"))
            self.act_pause.setText(tr("暂停划词监控", "Pause selection monitoring"))
            self.act_quit.setText(tr("退出", "Quit"))
            self.tray.setToolTip(tr("划词翻译 · 划词/截图/剪贴板翻译", "QuickGloss · selection, screenshot & clipboard translator"))
        except Exception:
            pass

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_settings()

    def _on_pause_toggled(self, checked: bool):
        self.paused = bool(checked)
        self.monitor.set_paused(self.paused)
        if self.paused:
            self.floating.hide()
            self._close_unpinned_results()

    def _on_hotkey_error(self, msg: str):
        try:
            self.tray.showMessage(APP_TITLE, msg, QSystemTrayIcon.Warning, 4000)
        except Exception:
            pass

    # ---------- 设置窗口 ----------
    def open_settings(self):
        if self._settings is None:
            self._settings = SettingsWindow()
            self._settings.saved.connect(self._on_settings_saved)
            self._settings.appearance_changed.connect(self._on_appearance_changed)
            self._settings.help_requested.connect(self.open_manual)
            self._settings.history_requested.connect(self.open_history)
        self._settings.load_from(self.cfg)
        self._settings.show()
        self._settings.raise_()
        self._settings.activateWindow()

    def _on_appearance_changed(self, changes: dict):
        if not isinstance(changes, dict):
            return
        old_lang = get_language()
        for key in ("theme", "ui_language"):
            if key in changes:
                self.cfg[key] = changes[key]
        save_config(self.cfg)
        set_theme_override(self.cfg.get("theme", "system"))
        set_language(self.cfg.get("ui_language", "zh"))
        new_lang = get_language()
        for w in list(self.result_windows):
            try:
                w.apply_palette(current_palette())
                w.refresh_language()
            except Exception:
                pass
        try:
            self.floating.setToolTip(tr("QuickGloss · 点击翻译选中文本", "QuickGloss · Click to translate selected text"))
        except Exception:
            pass
        self._refresh_menu_theme()
        if self._manual is not None:
            try:
                self._manual.apply_external_appearance()
            except Exception:
                pass
        if self._history_win is not None:
            try:
                self._history_win.apply_external_appearance()
            except Exception:
                pass
        if self._settings is not None:
            if new_lang != old_lang:
                QTimer.singleShot(0, self._rebuild_settings_for_language)
            else:
                self._settings.apply_external_appearance()

    def open_manual(self):
        if self._manual is None:
            from .manual import ManualDialog

            self._manual = ManualDialog()
        if self._manual.isVisible():
            self._manual.raise_()
            self._manual.activateWindow()
            return
        self._manual.show_centered(self._settings)

    def open_history(self):
        if self._history_win is None:
            from .history_window import HistoryWindow

            self._history_win = HistoryWindow(
                self.history,
                retention_getter=lambda: normalize_retention_days(self.cfg.get("history_retention_days", 7)),
                auto_save_getter=lambda: bool(self.cfg.get("history_auto_save", False)),
            )
        if self._history_win.isVisible():
            self._history_win.refresh()
            self._history_win.raise_()
            self._history_win.activateWindow()
            return
        self._history_win.show_centered(self._settings)

    def _on_history_changed(self):
        if self._history_win is not None:
            try:
                self._history_win.refresh()
            except Exception:
                pass

    def _rebuild_settings_for_language(self):
        old = self._settings
        if old is None:
            return
        try:
            state = old._collect()
            pos = old.pos()
            visible = old.isVisible()
        except Exception:
            state = dict(self.cfg)
            pos = None
            visible = True
        new_win = SettingsWindow()
        new_win.saved.connect(self._on_settings_saved)
        new_win.appearance_changed.connect(self._on_appearance_changed)
        new_win.help_requested.connect(self.open_manual)
        new_win.history_requested.connect(self.open_history)
        new_win.load_from(state)
        if pos is not None:
            new_win.move(pos)
        self._settings = new_win
        if visible:
            new_win.show()
            new_win.raise_()
            new_win.activateWindow()
        try:
            old.hide()
            old.deleteLater()
        except Exception:
            pass

    def _on_settings_saved(self, cfg: dict):
        old = self.cfg
        old_lang = get_language()
        old_theme = old.get("theme", "system")
        self.cfg = dict(cfg)
        save_config(self.cfg)
        new_theme = self.cfg.get("theme", "system")
        new_lang = self.cfg.get("ui_language", "zh")
        set_theme_override(new_theme)
        set_language(new_lang)
        try:
            if bool(self.cfg.get("autostart", False)) != is_autostart_enabled():
                set_autostart(bool(self.cfg.get("autostart", False)))
        except Exception:
            pass
        self.monitor.set_delay(int(self.cfg.get("delay_ms", 300)))
        try:
            self.floating.configure(
                size=int(self.cfg.get("float_size", 38)),
                offset_x=int(self.cfg.get("float_offset_x", 14)),
                offset_y=int(self.cfg.get("float_offset_y", 16)),
            )
        except Exception:
            pass
        if self.cfg.get("hotkey") != old.get("hotkey"):
            self.monitor.set_hotkey(self.cfg.get("hotkey", "Ctrl+Alt+T"))
        if self.cfg.get("screenshot_hotkey", "") != old.get("screenshot_hotkey", ""):
            self.monitor.set_screenshot_hotkey(self.cfg.get("screenshot_hotkey", ""))
        if self.cfg.get("clipboard_hotkey", "") != old.get("clipboard_hotkey", ""):
            self.monitor.set_clipboard_hotkey(self.cfg.get("clipboard_hotkey", ""))
        if self._history_janitor is not None:
            self._history_janitor.set_retention(
                normalize_retention_days(self.cfg.get("history_retention_days", 7))
            )
        if self._history_win is not None:
            try:
                self._history_win.refresh()
            except Exception:
                pass
        if new_theme != old_theme or new_lang != old_lang:
            self._apply_appearance_after_save(old_lang, new_theme, new_lang)

    def _apply_appearance_after_save(self, old_lang: str, new_theme: str, new_lang: str):
        """用于保存时主题/语言发生变化（例如“恢复默认设置”后保存）。"""
        for w in list(self.result_windows):
            try:
                w.apply_palette(current_palette())
                w.refresh_language()
            except Exception:
                pass
        try:
            self.floating.setToolTip(tr("QuickGloss · 点击翻译选中文本", "QuickGloss · Click to translate selected text"))
        except Exception:
            pass
        self._refresh_menu_theme()
        for win in (self._manual, self._history_win):
            if win is not None:
                try:
                    win.apply_external_appearance()
                except Exception:
                    pass
        if new_lang != old_lang:
            if self._settings is not None:
                QTimer.singleShot(0, self._rebuild_settings_for_language)
        elif self._settings is not None:
            try:
                self._settings.apply_external_appearance()
            except Exception:
                pass

    # ---------- 全局鼠标/键盘信号 ----------
    def _on_gesture(self, x: int, y: int, kind: str):
        if self.paused:
            return
        if self.cfg.get("trigger_mode", "button") == "auto":
            self.trigger_translation(x, y, method="selection")
        else:
            self.floating.show_at(x, y, (x, y))

    def _on_floating_clicked(self):
        ax, ay = self.floating.anchor()
        self.trigger_translation(ax, ay, method="selection")

    def _on_hotkey(self):
        if self.paused:
            return
        pos = QCursor.pos()
        self.trigger_translation(pos.x(), pos.y(), method="selection")

    def _on_screenshot_hotkey(self):
        self._start_screenshot_capture()

    def _on_clipboard_hotkey(self):
        self._translate_clipboard()

    def _translate_clipboard(self):
        try:
            text = QApplication.clipboard().text() or ""
        except Exception:
            text = ""
        if not text.strip():
            return
        pos = QCursor.pos()
        self._handle_text(text, pos.x(), pos.y(), method="clipboard")

    def _start_screenshot_capture(self):
        if self._overlay is not None:
            return
        try:
            from .screenshot import ScreenshotOverlay
        except Exception as exc:
            dlog("screenshot import failed", repr(exc))
            return
        self.floating.hide()
        self._close_unpinned_results()
        overlay = ScreenshotOverlay()
        overlay.finished.connect(self._on_screenshot_finished)
        self._overlay = overlay
        overlay.start()

    def _on_screenshot_finished(self, image, rect):
        overlay = self._overlay
        self._overlay = None
        if overlay is not None:
            try:
                overlay.deleteLater()
            except Exception:
                pass
        if image is None:
            return
        try:
            from .screenshot import image_to_png_base64

            png_b64 = image_to_png_base64(image)
        except Exception as exc:
            dlog("screenshot encode failed", repr(exc))
            return
        ax = rect.right() if rect is not None and not rect.isNull() else QCursor.pos().x()
        ay = rect.bottom() if rect is not None and not rect.isNull() else QCursor.pos().y()
        self._really_translate_screenshot(png_b64, ax, ay)

    def _on_global_press(self, x: int, y: int, button: str, own: bool):
        # 关闭点击位置之外的未固定结果窗口
        for w in list(self.result_windows):
            if not w.pinned and not w.frameGeometry().contains(QPoint(x, y)):
                w.close()
        # 点击悬浮按钮自身以外区域时隐藏按钮
        if self.floating.isVisible() and not self.floating.frameGeometry().contains(QPoint(x, y)):
            self.floating.hide()

    # ---------- 剪贴板取词 ----------
    def trigger_translation(self, ax: int, ay: int, method: str = "selection"):
        if self.paused:
            return
        if self._clip_state is not None:
            # 上一次取词仍在等待剪贴板更新，忽略重复触发，避免快照被污染
            dlog('trigger ignored: previous clipboard poll still pending')
            return
        self.floating.hide()
        self._close_unpinned_results()
        snapshot = snapshot_clipboard()
        seq = get_clipboard_seq()
        self._clip_state = {
            "snapshot": snapshot,
            "seq": seq,
            "t0": time.monotonic(),
            "anchor": (int(ax), int(ay)),
            "method": method,
        }
        dlog('trigger_translation anchor=', (ax, ay), 'seq=', seq)
        send_ctrl_c()
        self._clip_timer.start()

    def _poll_clipboard(self):
        st = self._clip_state
        if st is None:
            self._clip_timer.stop()
            return
        seq_now = get_clipboard_seq()
        if seq_now != st["seq"]:
            dlog('clipboard seq changed', st['seq'], '->', seq_now)
            self._clip_timer.stop()
            self._clip_state = None
            QTimer.singleShot(18, lambda: self._read_and_restore(st))
            return
        if time.monotonic() - st["t0"] > 0.55:
            dlog('clipboard poll timeout; seq unchanged')
            self._clip_timer.stop()
            self._clip_state = None

    def _read_and_restore(self, st):
        text = ""
        try:
            cb = QApplication.clipboard()
            md = cb.mimeData()
            if md is not None and md.hasText():
                text = md.text()
        except Exception:
            text = ""
        try:
            restore_clipboard(st["snapshot"])
        except Exception:
            pass
        dlog('read clipboard text len=', len(text), repr(text[:80]))
        if text:
            ax, ay = st["anchor"]
            self._handle_text(text, ax, ay, method=st.get("method", "selection"))

    # ---------- 翻译流程 ----------
    def _handle_text(self, text: str, ax: int, ay: int, method: str = "selection"):
        text = text.replace("\r\n", "\n").strip()
        if not text:
            dlog('handle_text: empty')
            return
        if len(text) < int(self.cfg.get("min_chars", 2)):
            dlog('handle_text: too short', len(text))
            return
        max_chars = int(self.cfg.get("max_chars", 5000))
        if len(text) > max_chars:
            win = self._create_result_window()
            win.set_header(tr("文本过长", "Text too long"))
            win.show_overlimit(
                len(text), max_chars,
                lambda: self._really_translate(text, ax, ay, reuse=win, method=method),
            )
            win.show_near(ax, ay)
            return
        self._really_translate(text, ax, ay, method=method)

    def _really_translate(self, text: str, ax: int, ay: int, reuse=None, method: str = "selection"):
        cfg = dict(self.cfg)
        win = reuse or self._create_result_window()
        if not (cfg.get("api_key") or "").strip() or not (cfg.get("model") or "").strip():
            win.set_header(tr("未配置接口", "Not configured"))
            win.show_error(
                tr("尚未配置 API Key 或模型，请先打开设置完成接口配置。",
                   "API key or model is not configured. Open Settings to finish setup."),
                settings_cb=self.open_settings,
            )
            if reuse is None:
                win.show_near(ax, ay)
            return
        try:
            effective_target, fallback, detected = decide_direction(text, cfg.get("target_lang", "简体中文"))
        except Exception:
            effective_target, fallback, detected = cfg.get("target_lang", "简体中文"), "English", "unknown"
        header = f"{script_label(detected)} → {target_label(effective_target)}"
        dlog('start translate', header, 'len=', len(text))
        win.set_header(header)
        win.set_retranslate(lambda: self._really_translate(text, ax, ay, reuse=win, method=method))
        win.set_source_text(text)
        win.show_loading()
        if reuse is None:
            win.show_near(ax, ay)
        chunks = split_text_chunks(text)
        parts_messages = [
            build_messages(chunk, effective_target, fallback, cfg.get("style_mode", "auto"), cfg.get("extra_prompt", ""))
            for chunk in chunks
        ]
        self._cancel_current()
        self._req_counter += 1
        req_id = self._req_counter
        cancel = threading.Event()
        self._active = {
            "id": req_id, "cancel": cancel, "win": win, "kind": "text",
            "text": text, "anchor": (ax, ay), "header": header,
            "method": method or "selection",
            "source_text": text,
            "source_script": detected,
            "target_lang": effective_target,
            "fallback": fallback,
            "model": cfg.get("model", ""),
            "provider": cfg.get("provider", ""),
            "protocol": cfg.get("api_protocol") or "openai",
            "style_mode": cfg.get("style_mode", "auto"),
        }
        threading.Thread(
            target=self._worker_run, args=(req_id, cfg, parts_messages, cancel), daemon=True
        ).start()

    def _really_translate_screenshot(self, png_b64: str, ax: int, ay: int, reuse=None):
        cfg = dict(self.cfg)
        vlm_model = (cfg.get("vlm_model") or "").strip()
        if vlm_model:
            cfg["model"] = vlm_model
        win = reuse or self._create_result_window()
        if not (cfg.get("api_key") or "").strip() or not (cfg.get("model") or "").strip():
            win.set_header(tr("未配置接口", "Not configured"))
            win.show_error(
                tr("尚未配置 API Key 或模型，请先打开设置完成接口配置。",
                   "API key or model is not configured. Open Settings to finish setup."),
                settings_cb=self.open_settings,
            )
            if reuse is None:
                win.show_near(ax, ay)
            return
        try:
            effective_target, fallback, _ = decide_direction("", cfg.get("target_lang", "简体中文"))
        except Exception:
            effective_target, fallback = cfg.get("target_lang", "简体中文"), "English"
        header = f"{tr('截图', 'Screenshot')} → {target_label(effective_target)}"
        messages = build_screenshot_messages(
            png_b64,
            effective_target,
            fallback,
            cfg.get("style_mode", "auto"),
            cfg.get("extra_prompt", ""),
            protocol=(cfg.get("api_protocol") or "openai"),
        )
        win.set_header(header)
        win.set_retranslate(lambda: self._really_translate_screenshot(png_b64, ax, ay, reuse=win))
        win.set_source_text("")
        win.show_loading(tr("正在识别并翻译", "Recognizing and translating"))
        if reuse is None:
            win.show_near(ax, ay)
        self._cancel_current()
        self._req_counter += 1
        req_id = self._req_counter
        cancel = threading.Event()
        self._active = {
            "id": req_id, "cancel": cancel, "win": win, "kind": "screenshot",
            "b64": png_b64, "text": "", "anchor": (ax, ay), "header": header,
            "method": "screenshot",
            "source_text": "",
            "source_script": "unknown",
            "target_lang": effective_target,
            "fallback": fallback,
            "model": cfg.get("model", ""),
            "provider": cfg.get("provider", ""),
            "protocol": cfg.get("api_protocol") or "openai",
            "style_mode": cfg.get("style_mode", "auto"),
        }
        threading.Thread(
            target=self._worker_run, args=(req_id, cfg, [messages], cancel), daemon=True
        ).start()

    def _worker_run(self, req_id: int, cfg: dict, parts_messages: list, cancel: threading.Event):
        total = len(parts_messages)
        segments = []
        for idx, messages in enumerate(parts_messages):
            if cancel.is_set():
                return
            if total > 1:
                self.sigProgress.emit(req_id, idx + 1, total)
            cur = []

            def on_chunk(piece: str, cur=cur):
                cur.append(piece)
                seg_text = "".join(cur)
                full_now = "\n\n".join(segments + [seg_text]) if segments else seg_text
                self.sigChunk.emit(req_id, full_now)

            try:
                seg_full = stream_translate(cfg, messages, cancel, on_chunk)
            except Exception as exc:
                dlog('worker exception', type(exc).__name__, repr(str(exc))[:800])
                if not cancel.is_set():
                    self.sigFail.emit(req_id, friendly_error(exc))
                return
            if cancel.is_set():
                return
            seg = (seg_full if seg_full is not None else "".join(cur)) or ""
            segments.append(seg.strip())
            if total > 1:
                self.sigChunk.emit(req_id, "\n\n".join(segments))
        if not cancel.is_set():
            self.sigDone.emit(req_id, "\n\n".join(segments))

    def _on_chunk(self, req_id: int, full: str):
        act = self._active
        if not act or act["id"] != req_id:
            return
        win = act["win"]
        if win is not None and not win._closed:
            win.push_chunk(full)

    def _on_progress(self, req_id: int, idx: int, total: int):
        act = self._active
        if not act or act["id"] != req_id:
            return
        win = act.get("win")
        if win is not None and not win._closed:
            win.set_header(f"{act.get('header', '')}  ·  {idx}/{total}")

    def _build_history_record(self, act: dict, translation: str, save_kind: str) -> dict:
        return build_record(
            source_text=act.get("source_text", ""),
            translation=translation or "",
            source_script=act.get("source_script", "unknown"),
            target_lang=act.get("target_lang", ""),
            model=act.get("model", ""),
            provider=act.get("provider", ""),
            protocol=act.get("protocol", "openai"),
            method=act.get("method", "selection"),
            save_kind=save_kind,
            style_mode=act.get("style_mode", "auto"),
        )

    def _save_history_record(self, act: dict, translation: str, save_kind: str) -> bool:
        if act.get("_history_saved") or not (translation or "").strip():
            return False
        try:
            ok = self.history.add(self._build_history_record(act, translation, save_kind))
        except Exception as exc:
            dlog("history add failed", repr(exc))
            ok = False
        if ok:
            act["_history_saved"] = True
            dlog("history saved", save_kind, act.get("method"), "len=", len(translation))
            self.sigHistoryChanged.emit()
        return bool(ok)

    def _on_done(self, req_id: int, full: str):
        dlog('_on_done', req_id, 'len=', len(full))
        act = self._active
        if not act or act["id"] != req_id:
            return
        self._active = None
        win = act["win"]
        if win is not None and not win._closed:
            win.set_header(act.get("header", ""))
            win.finish_streaming(full, retry_cb=lambda: self._retry(act))
            if (full or "").strip() and win._result_complete:
                auto_saved = False
                if bool(self.cfg.get("history_auto_save", False)):
                    auto_saved = self._save_history_record(act, full, "auto")
                win.set_save_handler(
                    lambda a=act, t=full: self._save_history_record(a, t, "manual"),
                    saved=auto_saved,
                )

    def _on_fail(self, req_id: int, msg: str):
        dlog('_on_fail', req_id, msg)
        act = self._active
        if not act or act["id"] != req_id:
            return
        self._active = None
        win = act["win"]
        if win is not None and not win._closed:
            win.set_header(act.get("header", ""))
            win.show_error(msg, retry_cb=lambda: self._retry(act))

    def _retry(self, act: dict):
        win = act.get("win")
        if win is None or win._closed:
            return
        ax, ay = act["anchor"]
        if act.get("kind") == "screenshot":
            self._really_translate_screenshot(act.get("b64", ""), ax, ay, reuse=win)
        else:
            self._really_translate(act["text"], ax, ay, reuse=win, method=act.get("method", "selection"))

    def _cancel_current(self):
        act = self._active
        if act is None:
            return
        act["cancel"].set()
        self._active = None
        win = act.get("win")
        if win is not None and not win._closed and win.isVisible():
            try:
                win.cancel_stream()
            except Exception:
                pass

    # ---------- 结果窗口管理 ----------
    def _create_result_window(self) -> ResultWindow:
        win = ResultWindow(font_key=self.cfg.get("font_size", "medium"))
        win.closed.connect(self._on_result_closed)
        self.result_windows.append(win)
        return win

    def _on_result_closed(self, win):
        if win in self.result_windows:
            self.result_windows.remove(win)
        act = self._active
        if act and act.get("win") is win:
            act["cancel"].set()
            self._active = None
        try:
            win.deleteLater()
        except Exception:
            pass

    def _close_unpinned_results(self):
        for w in list(self.result_windows):
            if not w.pinned:
                w.close()

    # ---------- 退出 ----------
    def quit(self):
        if self._history_janitor is not None:
            try:
                self._history_janitor.stop()
            except Exception:
                pass
        act = self._active
        if act:
            act["cancel"].set()
            self._active = None
        try:
            self.monitor.shutdown()
        except Exception:
            pass
        try:
            self.floating.hide()
        except Exception:
            pass
        if self._overlay is not None:
            try:
                self._overlay.close()
            except Exception:
                pass
            self._overlay = None
        if self._manual is not None:
            try:
                self._manual.close()
            except Exception:
                pass
        if self._history_win is not None:
            try:
                self._history_win.close()
            except Exception:
                pass
        for w in list(self.result_windows):
            try:
                w.pinned = False
                w.close()
            except Exception:
                pass
        try:
            self.tray.hide()
        except Exception:
            pass
        self.app.quit()
