# -*- coding: utf-8 -*-
"""翻译结果卡片窗口：无边框圆角卡片 + 内嵌 WebEngine 渲染 Markdown/LaTeX。

交互：一键复制、右上角固定（固定后点击外部不关闭）、点击外部/失去焦点自动关闭、拖拽标题栏移动。
"""

import ctypes
import json
import webbrowser

from PyQt5.QtCore import QEvent, QPoint, QRectF, Qt, QTimer, QUrl, pyqtSignal
from PyQt5.QtGui import QColor, QPainter
from PyQt5.QtWebEngineWidgets import QWebEnginePage, QWebEngineView
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedLayout,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .config import web_assets_dir
from .i18n import tr
from .selection import OwnWindows
from .theme import current_palette, page_theme, paint_card_shadow, result_qss

ICON_COPY = "\uE8C8"
ICON_CHECK = "\uE73E"
ICON_PIN = "\uE718"
ICON_UNPIN = "\uE77A"
ICON_CLOSE = "\uE8BB"
ICON_RETRY = "\uE72C"
ICON_SOURCE = "\uE8A5"

_OUTER_L, _OUTER_T, _OUTER_R, _OUTER_B = 14, 10, 14, 16
_HEADER_H = 38
_BODY_BOTTOM = 12
_EXTRA_H = _OUTER_T + _OUTER_B + _HEADER_H + _BODY_BOTTOM  # 76
_WIDTH = 460


class _ResultPage(QWebEnginePage):
    """本地页面只允许加载本地资源；外部链接交给系统浏览器。"""

    def acceptNavigationRequest(self, url: QUrl, nav_type, is_main_frame: bool) -> bool:
        if url.isLocalFile() or url.scheme() in ("data", "about", "qrc"):
            return True
        if url.scheme() in ("http", "https"):
            try:
                webbrowser.open(url.toString())
            except Exception:
                pass
        return False

    def javaScriptConsoleMessage(self, level, message, line, source):
        pass


class _ResultView(QWebEngineView):
    """禁用 WebEngine 默认右键菜单。"""

    def contextMenuEvent(self, e):
        e.accept()


class ResultWindow(QWidget):
    closed = pyqtSignal(object)

    def __init__(self, font_key: str = "medium", parent=None):
        super().__init__(parent)
        self.palette_ = current_palette()
        self._font_key = font_key
        self.pinned = False
        self._raw = ""
        self._pending_text = ""
        self._source_text = ""
        self._show_source = False
        self._stream_active = False
        self._ready = False
        self._closed = False
        self._loading = False
        self._loading_text = tr("正在翻译", "Translating")
        self._overlay_has_btn = False
        self._anchor = QPoint(0, 0)
        self._drag_offset = None
        self._key = f"result_{id(self)}"
        self._dots = 1

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setMinimumHeight(150)
        self.setFixedWidth(_WIDTH)
        self.resize(_WIDTH, 180)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(_OUTER_L, _OUTER_T, _OUTER_R, _OUTER_B)
        outer.setSpacing(0)

        self._card = QFrame(self)
        self._card.setObjectName("card")
        outer.addWidget(self._card)

        card_lay = QVBoxLayout(self._card)
        card_lay.setContentsMargins(0, 0, 0, 0)
        card_lay.setSpacing(0)

        # ---- 头部（可拖拽） ----
        self._header = QWidget(self._card)
        self._header.setFixedHeight(_HEADER_H)
        self._header.setCursor(Qt.SizeAllCursor)
        hl = QHBoxLayout(self._header)
        hl.setContentsMargins(14, 6, 8, 4)
        hl.setSpacing(2)
        self._lang_label = QLabel(tr("翻译", "Translate"), self._header)
        self._lang_label.setObjectName("langLabel")
        self._lang_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(self._lang_label)
        hl.addStretch(1)

        self._source_btn = self._make_btn(ICON_SOURCE, tr("显示原文", "Show original"))
        self._source_btn.clicked.connect(self._toggle_source)
        self._source_btn.hide()
        self._retranslate_cb = None
        self._retry_btn = self._make_btn(ICON_RETRY, tr("重新翻译", "Retranslate"))
        self._retry_btn.clicked.connect(self._on_retranslate)
        self._retry_btn.hide()
        self._copy_btn = self._make_btn(ICON_COPY, tr("复制译文", "Copy translation"))
        self._pin_btn = self._make_btn(
            ICON_PIN, tr("固定窗口（点击外部不关闭）", "Pin window (stays open when clicking outside)")
        )
        self._close_btn = self._make_btn(ICON_CLOSE, tr("关闭", "Close"))
        self._copy_btn.clicked.connect(self._on_copy)
        self._pin_btn.clicked.connect(self._toggle_pin)
        self._close_btn.clicked.connect(self.close)
        hl.addWidget(self._source_btn)
        hl.addWidget(self._retry_btn)
        hl.addWidget(self._copy_btn)
        hl.addWidget(self._pin_btn)
        hl.addWidget(self._close_btn)
        card_lay.addWidget(self._header)

        # ---- 内容区：Web 视图 + 覆盖层 ----
        body = QWidget(self._card)
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, _BODY_BOTTOM)
        bl.setSpacing(0)
        self._stack = QStackedLayout()
        self._stack.setContentsMargins(0, 0, 0, 0)
        bl.addLayout(self._stack)
        card_lay.addWidget(body, 1)

        self._view = _ResultView(body)
        self._page = _ResultPage(self._view)
        self._view.setPage(self._page)
        self._view.setContextMenuPolicy(Qt.NoContextMenu)
        self._page.setBackgroundColor(QColor(self.palette_["card"]))
        self._view.setMinimumHeight(60)
        self._stack.addWidget(self._view)

        self._overlay = QWidget(body)
        self._overlay.setObjectName("overlay")
        self._overlay.setAttribute(Qt.WA_StyledBackground, False)
        ol = QVBoxLayout(self._overlay)
        ol.setContentsMargins(18, 8, 18, 12)
        ol.setSpacing(10)
        self._overlay_label = QLabel("", self._overlay)
        self._overlay_label.setObjectName("overlayLabel")
        self._overlay_label.setWordWrap(True)
        self._overlay_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._overlay_label.setFixedWidth(_WIDTH - 2 * _OUTER_R - 36)
        ol.addWidget(self._overlay_label)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self._primary_btn = QPushButton("", self._overlay)
        self._primary_btn.setObjectName("primaryBtn")
        self._primary_btn.setCursor(Qt.PointingHandCursor)
        self._primary_btn.setFocusPolicy(Qt.NoFocus)
        btn_row.addWidget(self._primary_btn)
        btn_row.addStretch(1)
        ol.addLayout(btn_row)
        self._primary_btn.hide()
        self._stack.addWidget(self._overlay)
        self._stack.setCurrentWidget(self._overlay)

        self.setStyleSheet(result_qss(self.palette_))
        self._header.installEventFilter(self)

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(70)
        self._render_timer.timeout.connect(self._flush_render)

        self._height_timer = QTimer(self)
        self._height_timer.setSingleShot(True)
        self._height_timer.setInterval(24)
        self._height_timer.timeout.connect(self._query_height)

        self._dots_timer = QTimer(self)
        self._dots_timer.setInterval(420)
        self._dots_timer.timeout.connect(self._tick_dots)

        self._page.loadFinished.connect(self._on_loaded)
        self._page.load(QUrl.fromLocalFile(str(web_assets_dir() / "result.html")))

    # ---------- 构建辅助 ----------
    def _make_btn(self, glyph: str, tip: str) -> QToolButton:
        b = QToolButton(self._header)
        b.setObjectName("iconBtn")
        b.setText(glyph)
        b.setToolTip(tip)
        b.setFixedSize(28, 26)
        b.setCursor(Qt.PointingHandCursor)
        b.setFocusPolicy(Qt.NoFocus)
        b.setProperty("active", "false")
        return b

    def _sync_rect(self):
        g = self.frameGeometry()
        OwnWindows.set_rect(self._key, (g.x(), g.y(), g.width(), g.height()))

    # ---------- 对外 API ----------
    def set_header(self, text: str):
        self._lang_label.setText(text)

    def show_near(self, x: int, y: int):
        self._anchor = QPoint(int(x), int(y))
        self._place()
        self.show()
        self.raise_()
        self.activateWindow()
        try:
            ctypes.windll.user32.SetForegroundWindow(int(self.winId()))
        except Exception:
            pass
        self._sync_rect()

    def show_loading(self, text: str = ""):
        self._loading_text = text or tr("正在翻译", "Translating")
        self._raw = ""
        self._pending_text = ""
        self._stream_active = False
        self._dots = 1
        self._loading = True
        self._show_source = False
        self._update_source_button()
        self._show_overlay(self._loading_text + "…", None, None, kind="normal")
        self._resize_keep_anchor(CODE_LOADING_H)
        self._dots_timer.start()

    def push_chunk(self, full_text: str):
        self._raw = full_text
        self._pending_text = full_text
        if not self._stream_active:
            self._stream_active = True
            self._loading = False
            self._dots_timer.stop()
            self._stack.setCurrentWidget(self._view)
        if self._ready and not self._render_timer.isActive():
            self._render_timer.start()

    def finish_streaming(self, full_text: str, retry_cb=None):
        if full_text is not None:
            self._raw = full_text
            self._pending_text = full_text
        self._stream_active = False
        self._loading = False
        self._render_timer.stop()
        self._dots_timer.stop()
        if not (self._raw or "").strip():
            self.show_error(tr("模型返回了空内容，请重试。", "The model returned an empty response. Please retry."), retry_cb=retry_cb)
            return
        self._stack.setCurrentWidget(self._view)
        if self._ready:
            self._render_now(follow=True)
        # 页面尚未加载完成时，_on_loaded 会补渲染

    def cancel_stream(self):
        self._stream_active = False
        self._loading = False
        self._render_timer.stop()
        self._dots_timer.stop()
        self._show_overlay(tr("已取消翻译", "Translation cancelled"), None, None, kind="muted")
        self._resize_overlay()

    def show_error(self, message: str, retry_cb=None, settings_cb=None):
        self._stream_active = False
        self._loading = False
        self._render_timer.stop()
        self._dots_timer.stop()
        if retry_cb is not None:
            self._show_overlay(message, tr("重试", "Retry"), lambda: (self.show_loading(), retry_cb()), kind="error")
        elif settings_cb is not None:
            self._show_overlay(message, tr("打开设置", "Open settings"), lambda: (self.close(), settings_cb()), kind="error")
        else:
            self._show_overlay(message, None, None, kind="error")
        self._resize_overlay()

    def show_overlimit(self, n_chars: int, limit: int, confirm_cb):
        self._stream_active = False
        self._loading = False
        self._dots_timer.stop()
        msg = tr(
            f"选中的文本较长（{n_chars} 字符），超过单次上限 {limit} 字符。\n继续翻译可能较慢并消耗更多 tokens。",
            f"The selected text is long ({n_chars} characters), exceeding the {limit}-character limit.\nContinuing may be slower and consume more tokens.",
        )
        self._show_overlay(msg, tr("仍要翻译", "Translate anyway"), lambda: (self.show_loading(), confirm_cb()), kind="normal")
        self._resize_overlay()

    # ---------- 覆盖层 ----------
    def _show_overlay(self, text: str, button_text, button_cb, kind: str = "normal"):
        self._overlay_label.setText(text)
        self._overlay_label.setProperty("kind", kind)
        self._overlay_label.style().unpolish(self._overlay_label)
        self._overlay_label.style().polish(self._overlay_label)
        self._overlay_label.update()
        self._overlay_has_btn = bool(button_text)
        if button_text:
            self._primary_btn.setText(button_text)
            self._primary_btn.show()
            try:
                self._primary_btn.clicked.disconnect()
            except Exception:
                pass
            if button_cb is not None:
                self._primary_btn.clicked.connect(button_cb)
        else:
            self._primary_btn.hide()
        self._stack.setCurrentWidget(self._overlay)

    def _resize_overlay(self):
        lh = self._overlay_label.heightForWidth(self._overlay_label.width())
        if lh <= 0:
            lh = self._overlay_label.sizeHint().height()
        btn_h = 32 if self._overlay_has_btn else 0
        total = _EXTRA_H + 8 + lh + (10 + btn_h if btn_h else 0) + 12
        self._resize_keep_anchor(max(150, min(total, 460)))

    def _tick_dots(self):
        if not self._loading:
            return
        self._dots = (self._dots % 3) + 1
        self._overlay_label.setText(self._loading_text + "…" * self._dots)

    # ---------- Web 页面 ----------
    def _on_loaded(self, ok: bool):
        self._ready = bool(ok)
        if not ok:
            self.show_error(tr("翻译结果页面加载失败。", "Failed to load the translation result page."))
            return
        self._apply_page_theme()
        if self._pending_text or self._source_text:
            self._render_now(follow=self._stream_active and not self._show_source)

    def _apply_page_theme(self):
        t = page_theme(self.palette_, self._font_key)
        self._js(f"window.setTheme && window.setTheme({json.dumps(t)})")

    def _js(self, code: str, cb=None):
        if not self._ready:
            return
        try:
            if cb is None:
                self._page.runJavaScript(code)
            else:
                self._page.runJavaScript(code, cb)
        except Exception:
            pass

    def _flush_render(self):
        if self._closed or not self._ready or (not self._pending_text and not self._source_text):
            return
        self._render_now(follow=self._stream_active and not self._show_source)

    def _render_now(self, follow: bool):
        text = self._source_text if (self._show_source and self._source_text) else self._pending_text
        self._js(f"window.setMarkdown && window.setMarkdown({json.dumps(text)}, {json.dumps(bool(follow))})")
        self._height_timer.start()

    def _query_height(self):
        if self._closed:
            return
        self._js("window.getContentHeight ? window.getContentHeight() : 0", self._on_content_height)

    def _on_content_height(self, h):
        if self._closed or not isinstance(h, (int, float)):
            return
        total = int(h) + _EXTRA_H
        self._resize_keep_anchor(total)

    # ---------- 尺寸与定位 ----------
    def _resize_keep_anchor(self, new_h: int):
        new_h = int(new_h)
        if self._closed:
            return
        screen = self.screen() or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        max_h = int(geo.height() * 0.72)
        new_h = max(150, min(new_h, max_h))
        if abs(new_h - self.height()) < 2:
            return
        self.resize(self.width(), new_h)
        x, y = self.x(), self.y()
        if y + new_h > geo.bottom() - 4:
            y = geo.bottom() - 4 - new_h
        if y < geo.top() + 4:
            y = geo.top() + 4
        if x + self.width() > geo.right() - 4:
            x = geo.right() - 4 - self.width()
        if x < geo.left() + 4:
            x = geo.left() + 4
        self.move(x, y)
        self._sync_rect()

    def _place(self):
        screen = QApplication.screenAt(self._anchor) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        w, h = self.width(), self.height()
        x = self._anchor.x() + 16
        y = self._anchor.y() + 18
        if x + w > geo.right() - 4:
            x = self._anchor.x() - w - 12
        if y + h > geo.bottom() - 4:
            y = self._anchor.y() - h - 14
        x = max(geo.left() + 4, min(x, geo.right() - w - 4))
        y = max(geo.top() + 4, min(y, geo.bottom() - h - 4))
        self.move(x, y)

    # ---------- 外观/语言刷新 ----------
    def apply_palette(self, palette: dict):
        if self._closed:
            return
        self.palette_ = dict(palette)
        self.setStyleSheet(result_qss(self.palette_))
        try:
            self._page.setBackgroundColor(QColor(self.palette_["card"]))
        except Exception:
            pass
        if self._ready:
            self._apply_page_theme()
        self.update()

    def set_source_text(self, text: str):
        self._source_text = text or ""
        self._show_source = False
        self._update_source_button()

    def _update_source_button(self):
        if self._closed:
            return
        has_source = bool((self._source_text or "").strip())
        self._source_btn.setVisible(has_source)
        self._source_btn.setProperty("active", "true" if (has_source and self._show_source) else "false")
        self._source_btn.setToolTip(
            tr("显示译文", "Show translation") if self._show_source else tr("显示原文", "Show original")
        )
        self._source_btn.style().unpolish(self._source_btn)
        self._source_btn.style().polish(self._source_btn)
        self._source_btn.update()

    def _toggle_source(self):
        if not (self._source_text or "").strip():
            return
        self._show_source = not self._show_source
        self._update_source_button()
        if self._ready:
            self._render_now(follow=False)
            self._js("window.scrollTo(0, 0)")

    def set_retranslate(self, cb):
        self._retranslate_cb = cb
        self._retry_btn.setVisible(cb is not None)

    def _on_retranslate(self):
        cb = self._retranslate_cb
        if cb is not None:
            try:
                cb()
            except Exception:
                pass

    def refresh_language(self):
        if self._closed:
            return
        self._retry_btn.setToolTip(tr("重新翻译", "Retranslate"))
        self._update_source_button()
        self._copy_btn.setToolTip(tr("复制译文", "Copy translation"))
        self._pin_btn.setToolTip(
            tr("取消固定", "Unpin") if self.pinned
            else tr("固定窗口（点击外部不关闭）", "Pin window (stays open when clicking outside)")
        )
        self._close_btn.setToolTip(tr("关闭", "Close"))

    # ---------- 交互 ----------
    def _on_copy(self):
        if not self._raw:
            return
        try:
            QApplication.clipboard().setText(self._raw)
        except Exception:
            return
        self._copy_btn.setText(ICON_CHECK)
        QTimer.singleShot(1300, self._restore_copy_icon)

    def _restore_copy_icon(self):
        if not self._closed:
            self._copy_btn.setText(ICON_COPY)

    def _toggle_pin(self):
        self.pinned = not self.pinned
        self._pin_btn.setText(ICON_UNPIN if self.pinned else ICON_PIN)
        self._pin_btn.setToolTip(
            tr("取消固定", "Unpin") if self.pinned
            else tr("固定窗口（点击外部不关闭）", "Pin window (stays open when clicking outside)")
        )
        self._pin_btn.setProperty("active", "true" if self.pinned else "false")
        self._pin_btn.style().unpolish(self._pin_btn)
        self._pin_btn.style().polish(self._pin_btn)
        self._pin_btn.update()

    def eventFilter(self, obj, ev):
        if obj is self._header:
            if ev.type() == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                self._drag_offset = ev.globalPos() - self.frameGeometry().topLeft()
                return True
            if ev.type() == QEvent.MouseMove and (ev.buttons() & Qt.LeftButton) and self._drag_offset is not None:
                self.move(ev.globalPos() - self._drag_offset)
                return True
            if ev.type() == QEvent.MouseButtonRelease and ev.button() == Qt.LeftButton:
                self._drag_offset = None
                self._sync_rect()
                return True
        return super().eventFilter(obj, ev)

    def showEvent(self, e):
        super().showEvent(e)
        self._sync_rect()

    def moveEvent(self, e):
        super().moveEvent(e)
        self._sync_rect()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._sync_rect()

    def changeEvent(self, ev):
        if ev.type() == QEvent.ActivationChange and not self.isActiveWindow():
            if self.isVisible() and not self.pinned and not self._closed:
                QTimer.singleShot(0, self._maybe_autoclose)
        super().changeEvent(ev)

    def _maybe_autoclose(self):
        if self.isVisible() and not self.pinned and not self._closed and not self.isActiveWindow():
            self.close()

    def paintEvent(self, e):
        p = QPainter(self)
        card = QRectF(_OUTER_L, _OUTER_T, self.width() - _OUTER_L - _OUTER_R, self.height() - _OUTER_T - _OUTER_B)
        paint_card_shadow(p, card, radius=12.0, base_alpha=self.palette_.get("shadow_alpha", 42))
        p.end()

    def closeEvent(self, ev):
        if self._closed:
            super().closeEvent(ev)
            return
        self._closed = True
        self._dots_timer.stop()
        self._render_timer.stop()
        self._height_timer.stop()
        OwnWindows.clear(self._key)
        self.closed.emit(self)
        super().closeEvent(ev)


# 加载态卡片高度（含阴影外边距与头部）
CODE_LOADING_H = 162
