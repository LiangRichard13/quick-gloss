# -*- coding: utf-8 -*-
"""设置窗口：接口、翻译偏好、划词触发、外观与启动。"""

import threading

from PyQt5.QtCore import QEvent, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QKeySequence, QPainter
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .constants import (
    API_PROTOCOLS,
    DEFAULT_CONFIG,
    FONT_SIZE_CHOICES,
    PROVIDER_PRESETS,
    STYLE_MODES,
    TARGET_LANGUAGES,
    TRIGGER_MODES,
)
from .selection import OwnWindows, qt_to_pynput_hotkey
from .theme import current_palette, paint_card_shadow, settings_qss
from .translator import test_connection
from .widgets import ComboBox, SwitchButton

_ICON_CLOSE = "\uE8BB"
_OUTER = (16, 12, 16, 18)


class SettingsWindow(QWidget):
    saved = pyqtSignal(dict)
    _testResult = pyqtSignal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("划词翻译 - 设置")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._cfg = {}
        self._loading = False
        self._testing = False
        self._palette = current_palette()
        self._key = f"settings_{id(self)}"
        self._drag_offset = None
        self._testResult.connect(self._on_test_result)
        self._build_ui()
        self._apply_theme()
        self.setFixedWidth(600)
        self._fit_height()

    # ---------- 构建 ----------
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(*_OUTER)
        outer.setSpacing(0)
        card = QFrame(self)
        card.setObjectName("settingsCard")
        outer.addWidget(card)
        root = QVBoxLayout(card)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 顶栏（可拖拽）
        self._header = QWidget(card)
        self._header.setFixedHeight(46)
        self._header.setCursor(Qt.SizeAllCursor)
        hl = QHBoxLayout(self._header)
        hl.setContentsMargins(18, 10, 10, 4)
        hl.setSpacing(8)
        title = QLabel("设置", self._header)
        title.setObjectName("winTitle")
        title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        sub = QLabel("划词翻译 · 桌面划词翻译工具", self._header)
        sub.setProperty("role", "hint")
        sub.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(title)
        hl.addWidget(sub)
        hl.addStretch(1)
        close_btn = QToolButton(self._header)
        close_btn.setObjectName("winClose")
        close_btn.setText(_ICON_CLOSE)
        close_btn.setFixedSize(30, 28)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setToolTip("关闭")
        close_btn.setFocusPolicy(Qt.NoFocus)
        close_btn.clicked.connect(self.hide)
        hl.addWidget(close_btn)
        root.addWidget(self._header)
        self._header.installEventFilter(self)

        scroll = QScrollArea(card)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        body = QWidget(scroll)
        bl = QVBoxLayout(body)
        bl.setContentsMargins(18, 2, 16, 14)
        bl.setSpacing(10)
        scroll.setWidget(body)
        root.addWidget(scroll, 1)
        self._scroll = scroll
        self._body = body

        # ---- 接口配置 ----
        box, lay = self._section("接口配置")
        self.preset_combo = ComboBox()
        self.preset_combo.addItems(list(PROVIDER_PRESETS.keys()))
        self.preset_combo.currentTextChanged.connect(self._on_preset_changed)
        lay.addLayout(self._row("服务商", self.preset_combo))

        self.protocol_combo = ComboBox()
        for code, label in API_PROTOCOLS:
            self.protocol_combo.addItem(label, code)
        lay.addLayout(self._row("接口协议", self.protocol_combo))

        self.base_edit = QLineEdit()
        self.base_edit.setPlaceholderText("OpenAI 兼容或 Anthropic 兼容接口地址")
        lay.addLayout(self._row("Base URL", self.base_edit))

        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setPlaceholderText("sk-...")
        lay.addLayout(self._row("API Key", self.key_edit))

        self.model_edit = QLineEdit()
        self.model_edit.setPlaceholderText("如 deepseek-chat")
        self.test_btn = QPushButton("测试连接")
        self.test_btn.setCursor(Qt.PointingHandCursor)
        self.test_btn.setFocusPolicy(Qt.NoFocus)
        self.test_btn.clicked.connect(self._on_test_clicked)
        mrow = QHBoxLayout()
        mrow.setSpacing(8)
        mrow.addWidget(self._field("模型"))
        mrow.addWidget(self.model_edit, 1)
        mrow.addWidget(self.test_btn, 0)
        lay.addLayout(mrow)

        self.test_status = QLabel("")
        self.test_status.setProperty("role", "hint")
        self.test_status.setWordWrap(True)
        self.test_status.setMinimumHeight(16)
        lay.addWidget(self.test_status)
        bl.addWidget(box)

        # ---- 翻译设置 ----
        box, lay = self._section("翻译设置")
        self.target_combo = ComboBox()
        self.target_combo.setEditable(True)
        self.target_combo.addItems(TARGET_LANGUAGES)
        self.style_combo = ComboBox()
        for code, label in STYLE_MODES:
            self.style_combo.addItem(label, code)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field("目标语言", 60))
        row.addWidget(self.target_combo, 1)
        row.addSpacing(6)
        row.addWidget(self._field("语境模式", 60))
        row.addWidget(self.style_combo, 1)
        lay.addLayout(row)

        self.extra_edit = QPlainTextEdit()
        self.extra_edit.setPlaceholderText("可选。例如：人名保留英文；术语统一按某某译法…")
        self.extra_edit.setFixedHeight(50)
        self.extra_edit.setTabChangesFocus(True)
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        extra_lbl = self._field("附加要求", 60)
        extra_lbl.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        extra_lbl.setContentsMargins(0, 7, 0, 0)
        row2.addWidget(extra_lbl, 0, Qt.AlignTop)
        row2.addWidget(self.extra_edit, 1)
        lay.addLayout(row2)
        bl.addWidget(box)

        # ---- 划词与触发 ----
        box, lay = self._section("划词与触发")
        self.trigger_combo = ComboBox()
        for code, label in TRIGGER_MODES:
            self.trigger_combo.addItem(label, code)
        self.hotkey_edit = QKeySequenceEdit()
        self.hotkey_edit.setToolTip("选中文字后按下该快捷键即可直接翻译当前选区")
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field("触发方式"))
        row.addWidget(self.trigger_combo, 1)
        row.addSpacing(6)
        row.addWidget(self._field("快捷键"))
        row.addWidget(self.hotkey_edit, 1)
        lay.addLayout(row)

        self.min_chars_spin = self._spin(1, 100, 2)
        self.delay_spin = self._spin(0, 2000, 300, step=50, suffix=" ms")
        self.max_chars_spin = self._spin(500, 50000, 5000, step=500)
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        row2.addWidget(self._field_auto("最小字符数"))
        row2.addWidget(self.min_chars_spin)
        row2.addSpacing(10)
        row2.addWidget(self._field_auto("触发延迟"))
        row2.addWidget(self.delay_spin)
        row2.addSpacing(10)
        row2.addWidget(self._field_auto("单次上限"))
        row2.addWidget(self.max_chars_spin)
        row2.addStretch(1)
        lay.addLayout(row2)
        bl.addWidget(box)

        # ---- 截图翻译（VLM） ----
        box, lay = self._section("截图翻译（VLM）")
        self.shot_hotkey_edit = QKeySequenceEdit()
        self.shot_hotkey_edit.setToolTip("按下后进入全屏框选截图并翻译；留空则仅通过托盘菜单触发")
        shot_row = QHBoxLayout()
        shot_row.setSpacing(8)
        shot_row.addWidget(self._field("截图快捷键"))
        shot_row.addWidget(self.shot_hotkey_edit, 1)
        lay.addLayout(shot_row)
        self.vlm_model_edit = QLineEdit()
        self.vlm_model_edit.setPlaceholderText(
            "留空复用当前模型；需支持图片输入，如 deepseek-flash / glm-5.3-flash / gpt-6.2-sol / claude-sonnet-5"
        )
        lay.addLayout(self._row("识别模型", self.vlm_model_edit))
        bl.addWidget(box)

        # ---- 外观与启动 ----
        box, lay = self._section("外观与启动")
        self.font_combo = ComboBox()
        for code, label in FONT_SIZE_CHOICES:
            self.font_combo.addItem(label, code)
        self.font_combo.setFixedWidth(78)
        self.autostart_switch = SwitchButton()
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field_auto("结果窗字号"))
        row.addWidget(self.font_combo)
        row.addStretch(1)
        row.addWidget(self._field_auto("开机自启"))
        row.addWidget(self.autostart_switch)
        lay.addLayout(row)

        self.float_size_spin = self._spin(24, 72, 38, suffix=" px")
        self.float_size_spin.setFixedWidth(66)
        self.float_ox_spin = self._spin(-200, 200, 14, suffix=" px")
        self.float_ox_spin.setFixedWidth(78)
        self.float_oy_spin = self._spin(-200, 200, 16, suffix=" px")
        self.float_oy_spin.setFixedWidth(78)
        pos_tip = "相对鼠标位置（像素）：正数在右侧/下方，负数在左侧/上方"
        self.float_ox_spin.setToolTip("水平偏移：" + pos_tip)
        self.float_oy_spin.setToolTip("垂直偏移：" + pos_tip)
        self.float_size_spin.setToolTip("悬浮“译”按钮的直径（像素）")
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        row2.addWidget(self._field_auto("悬浮按钮"))
        row2.addWidget(self._field_auto("大小"))
        row2.addWidget(self.float_size_spin)
        row2.addSpacing(6)
        row2.addWidget(self._field_auto("水平偏移"))
        row2.addWidget(self.float_ox_spin)
        row2.addSpacing(6)
        row2.addWidget(self._field_auto("垂直偏移"))
        row2.addWidget(self.float_oy_spin)
        row2.addStretch(1)
        lay.addLayout(row2)
        bl.addWidget(box)

        # ---- 底部按钮 ----
        foot = QHBoxLayout()
        foot.setSpacing(8)
        self._form_hint = QLabel("")
        self._form_hint.setProperty("role", "hint")
        foot.addWidget(self._form_hint, 1)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.setFocusPolicy(Qt.NoFocus)
        self.cancel_btn.clicked.connect(self.hide)
        self.save_btn = QPushButton("保存并应用")
        self.save_btn.setProperty("role", "primary")
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.setFocusPolicy(Qt.NoFocus)
        self.save_btn.clicked.connect(self._on_save)
        foot.addWidget(self.cancel_btn)
        foot.addWidget(self.save_btn)
        bl.addLayout(foot)

        self._combos = [
            self.preset_combo,
            self.protocol_combo,
            self.target_combo,
            self.style_combo,
            self.trigger_combo,
            self.font_combo,
        ]

    def _section(self, title: str):
        box = QFrame()
        box.setObjectName("sectionBox")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(8)
        lbl = QLabel(title)
        lbl.setProperty("role", "section")
        lay.addWidget(lbl)
        return box, lay

    @staticmethod
    def _field(text: str, width: int = 72) -> QLabel:
        l = QLabel(text)
        l.setProperty("role", "field")
        l.setFixedWidth(width)
        return l

    @staticmethod
    def _field_auto(text: str) -> QLabel:
        l = QLabel(text)
        l.setProperty("role", "field")
        return l

    def _row(self, label_text: str, widget: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field(label_text))
        row.addWidget(widget, 1)
        return row

    @staticmethod
    def _spin(lo: int, hi: int, val: int, step: int = 1, suffix: str = "") -> QSpinBox:
        s = QSpinBox()
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setValue(val)
        if suffix:
            s.setSuffix(suffix)
        s.setButtonSymbols(QSpinBox.NoButtons)
        s.setFixedWidth(88 if suffix else 72)
        return s

    # ---------- 主题 ----------
    def _apply_theme(self):
        p = self._palette
        self.setStyleSheet(settings_qss(p))
        self.autostart_switch.set_colors(p["accent"], p["input_border"])
        for cb in self._combos:
            cb.set_chevron_color(p["subtext"])

    def _fit_height(self):
        self._body.layout().activate()
        body_h = self._body.sizeHint().height()
        desired = _OUTER[1] + _OUTER[3] + 2 + self._header.height() + body_h
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry().height() if screen else 900
        max_h = max(480, avail - 60)
        self.setFixedHeight(int(min(desired, max_h)))

    # ---------- 数据 ----------
    def load_from(self, cfg: dict):
        self._cfg = dict(cfg)
        self._loading = True
        try:
            provider = cfg.get("provider", "DeepSeek")
            if provider not in PROVIDER_PRESETS:
                provider = "自定义"
            self.preset_combo.setCurrentText(provider)
            pidx = self.protocol_combo.findData(cfg.get("api_protocol", "openai"))
            self.protocol_combo.setCurrentIndex(max(0, pidx))
            self.base_edit.setText(cfg.get("base_url", ""))
            self.key_edit.setText(cfg.get("api_key", ""))
            self.model_edit.setText(cfg.get("model", ""))
            self.target_combo.setCurrentText(cfg.get("target_lang", "简体中文"))
            idx = self.style_combo.findData(cfg.get("style_mode", "auto"))
            self.style_combo.setCurrentIndex(max(0, idx))
            self.extra_edit.setPlainText(cfg.get("extra_prompt", ""))
            idx = self.trigger_combo.findData(cfg.get("trigger_mode", "button"))
            self.trigger_combo.setCurrentIndex(max(0, idx))
            self.hotkey_edit.setKeySequence(QKeySequence(cfg.get("hotkey", "Ctrl+Alt+T")))
            self.shot_hotkey_edit.setKeySequence(QKeySequence(cfg.get("screenshot_hotkey", "Ctrl+Alt+S")))
            self.vlm_model_edit.setText(cfg.get("vlm_model", ""))
            self.min_chars_spin.setValue(int(cfg.get("min_chars", 2)))
            self.delay_spin.setValue(int(cfg.get("delay_ms", 300)))
            self.max_chars_spin.setValue(int(cfg.get("max_chars", 5000)))
            fidx = self.font_combo.findData(cfg.get("font_size", "medium"))
            self.font_combo.setCurrentIndex(max(0, fidx))
            self.autostart_switch.setChecked(bool(cfg.get("autostart", False)))
            self.float_size_spin.setValue(int(cfg.get("float_size", 38)))
            self.float_ox_spin.setValue(int(cfg.get("float_offset_x", 14)))
            self.float_oy_spin.setValue(int(cfg.get("float_offset_y", 16)))
            self.test_status.setText("")
            self._form_hint.setText("")
        finally:
            self._loading = False
        self._palette = current_palette()
        self._apply_theme()

    def _collect(self) -> dict:
        cfg = dict(DEFAULT_CONFIG)
        cfg.update(self._cfg)
        cfg["provider"] = self.preset_combo.currentText()
        cfg["api_protocol"] = self.protocol_combo.currentData() or "openai"
        cfg["base_url"] = self.base_edit.text().strip()
        cfg["api_key"] = self.key_edit.text().strip()
        cfg["model"] = self.model_edit.text().strip()
        cfg["target_lang"] = self.target_combo.currentText().strip() or "简体中文"
        cfg["style_mode"] = self.style_combo.currentData() or "auto"
        cfg["extra_prompt"] = self.extra_edit.toPlainText().strip()
        cfg["trigger_mode"] = self.trigger_combo.currentData() or "button"
        full = self.hotkey_edit.keySequence().toString()
        cfg["hotkey"] = full.split(",")[0].strip()
        full_shot = self.shot_hotkey_edit.keySequence().toString()
        cfg["screenshot_hotkey"] = full_shot.split(",")[0].strip() if full_shot.strip() else ""
        cfg["vlm_model"] = self.vlm_model_edit.text().strip()
        cfg["min_chars"] = int(self.min_chars_spin.value())
        cfg["delay_ms"] = int(self.delay_spin.value())
        cfg["max_chars"] = int(self.max_chars_spin.value())
        cfg["font_size"] = self.font_combo.currentData() or "medium"
        cfg["float_size"] = int(self.float_size_spin.value())
        cfg["float_offset_x"] = int(self.float_ox_spin.value())
        cfg["float_offset_y"] = int(self.float_oy_spin.value())
        cfg["autostart"] = bool(self.autostart_switch.isChecked())
        return cfg

    def _set_form_hint(self, text: str):
        if text:
            self._form_hint.setStyleSheet(f"color: {self._palette['danger']}; font-size: 12px;")
            self._form_hint.setText(text)
        else:
            self._form_hint.setText("")

    # ---------- 事件 ----------
    def _on_preset_changed(self, name: str):
        if self._loading:
            return
        preset = PROVIDER_PRESETS.get(name)
        if preset and name != "自定义":
            self.base_edit.setText(preset["base_url"])
            self.model_edit.setText(preset["model"])
            proto = preset.get("protocol") or "openai"
            idx = self.protocol_combo.findData(proto)
            if idx >= 0:
                self.protocol_combo.setCurrentIndex(idx)

    def _on_save(self):
        cfg = self._collect()
        if not cfg["base_url"]:
            self._set_form_hint("请填写 Base URL")
            return
        if not cfg["model"]:
            self._set_form_hint("请填写模型名称")
            return
        spec = qt_to_pynput_hotkey(cfg["hotkey"])
        if (not cfg["hotkey"]) or spec is None or not any(
            m in spec for m in ("<ctrl>", "<alt>", "<shift>", "<cmd>")
        ):
            self._set_form_hint("快捷键无效：需为 修饰键 + 主键，如 Ctrl+Alt+T")
            return
        shot_seq = cfg["screenshot_hotkey"]
        if shot_seq:
            shot_spec = qt_to_pynput_hotkey(shot_seq)
            if shot_spec is None or not any(
                m in shot_spec for m in ("<ctrl>", "<alt>", "<shift>", "<cmd>")
            ):
                self._set_form_hint("截图快捷键无效：留空可禁用快捷键，或使用 修饰键 + 主键（如 Ctrl+Alt+S）")
                return
            if shot_spec == spec:
                self._set_form_hint("截图快捷键不能与划词快捷键相同")
                return
        self._set_form_hint("")
        self.saved.emit(cfg)
        self.hide()

    def _on_test_clicked(self):
        if self._testing:
            return
        cfg = self._collect()
        if not cfg["api_key"]:
            self._set_test_status("请先填写 API Key", False)
            return
        self._testing = True
        self.test_btn.setEnabled(False)
        self.test_btn.setText("测试中…")
        self._set_test_status("正在连接…", None)
        threading.Thread(target=self._test_worker, args=(cfg,), daemon=True).start()

    def _test_worker(self, cfg: dict):
        ok, msg = test_connection(cfg)
        self._testResult.emit(bool(ok), msg)

    def _on_test_result(self, ok: bool, msg: str):
        self._testing = False
        self.test_btn.setEnabled(True)
        self.test_btn.setText("测试连接")
        self._set_test_status(msg, ok)

    def _set_test_status(self, text: str, ok):
        p = self._palette
        color = p["subtext"] if ok is None else (p["success"] if ok else p["danger"])
        self.test_status.setStyleSheet(f"color: {color}; font-size: 12px;")
        self.test_status.setText(text)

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

    def _sync_rect(self):
        g = self.frameGeometry()
        OwnWindows.set_rect(self._key, (g.x(), g.y(), g.width(), g.height()))

    def showEvent(self, e):
        super().showEvent(e)
        self._palette = current_palette()
        self._apply_theme()
        self._sync_rect()

    def moveEvent(self, e):
        super().moveEvent(e)
        self._sync_rect()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._sync_rect()

    def hideEvent(self, e):
        OwnWindows.clear(self._key)
        super().hideEvent(e)

    def closeEvent(self, e):
        e.ignore()
        self.hide()

    def paintEvent(self, e):
        p = QPainter(self)
        card = QRectF(
            _OUTER[0],
            _OUTER[1],
            self.width() - _OUTER[0] - _OUTER[2],
            self.height() - _OUTER[1] - _OUTER[3],
        )
        paint_card_shadow(p, card, radius=14.0, base_alpha=self._palette.get("shadow_alpha", 42))
        p.end()
