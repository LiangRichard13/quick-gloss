# -*- coding: utf-8 -*-
"""设置窗口：接口、翻译偏好、划词触发、外观与启动。"""

import threading

from PyQt5.QtCore import QEvent, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QFont, QKeySequence, QPainter
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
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
from .history import HISTORY_RETENTION_OPTIONS, normalize_retention_days
from .i18n import (
    LANGUAGE_OPTIONS,
    THEME_OPTIONS,
    font_size_label,
    get_language,
    is_en,
    protocol_label,
    provider_label,
    retention_label,
    style_mode_label,
    trigger_mode_label,
    tr,
)
from .selection import OwnWindows, qt_to_pynput_hotkey
from .theme import current_palette, paint_card_shadow, settings_qss
from .translator import test_connection
from .widgets import ComboBox, SwitchButton

_ICON_CLOSE = "\uE8BB"
_OUTER = (16, 12, 16, 18)


class SettingsWindow(QWidget):
    saved = pyqtSignal(dict)
    appearance_changed = pyqtSignal(dict)
    help_requested = pyqtSignal()
    history_requested = pyqtSignal()
    _testResult = pyqtSignal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("划词翻译 - 设置", "QuickGloss - Settings"))
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._cfg = {}
        self._loading = False
        self._testing = False
        self._palette = current_palette()
        self._key = f"settings_{id(self)}"
        self._drag_offset = None
        self._testResult.connect(self._on_test_result)
        self._wide = is_en()
        self._row_w = 120 if self._wide else 72
        self._pair_w = 120 if self._wide else 60
        self._build_ui()
        self._apply_theme()
        base_w = 660 if self._wide else 600
        try:
            self._body.layout().activate()
            need_w = self._body.minimumSizeHint().width() + _OUTER[0] + _OUTER[2] + 2 + 24
            target_w = max(base_w, need_w)
        except Exception:
            target_w = base_w
        self.setFixedWidth(int(target_w))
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
        title = QLabel(tr("设置", "Settings"), self._header)
        title.setObjectName("winTitle")
        title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        sub = QLabel(tr("划词翻译 · 桌面划词翻译工具", "QuickGloss · Selection & screenshot translator"), self._header)
        sub.setProperty("role", "hint")
        sub.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(title)
        hl.addWidget(sub)
        hl.addStretch(1)
        self.help_btn = QToolButton(self._header)
        self.help_btn.setObjectName("helpBtn")
        self.help_btn.setText("?")
        self.help_btn.setFixedSize(28, 28)
        self.help_btn.setCursor(Qt.PointingHandCursor)
        self.help_btn.setFocusPolicy(Qt.NoFocus)
        self.help_btn.setToolTip(tr("使用说明（点击查看）", "User guide (click to open)"))
        self.help_btn.clicked.connect(self.help_requested.emit)
        hl.addWidget(self.help_btn)
        self.lang_btn = QToolButton(self._header)
        self.lang_btn.setObjectName("headerBtn")
        self.lang_btn.setFixedSize(38, 28)
        self.lang_btn.setCursor(Qt.PointingHandCursor)
        self.lang_btn.setFocusPolicy(Qt.NoFocus)
        self.lang_btn.clicked.connect(self._on_lang_btn_clicked)
        hl.addWidget(self.lang_btn)
        self.theme_btn = QToolButton(self._header)
        self.theme_btn.setObjectName("headerBtn")
        self.theme_btn.setFixedSize(28, 28)
        self.theme_btn.setCursor(Qt.PointingHandCursor)
        self.theme_btn.setFocusPolicy(Qt.NoFocus)
        self.theme_btn.clicked.connect(self._on_theme_btn_clicked)
        hl.addWidget(self.theme_btn)
        close_btn = QToolButton(self._header)
        close_btn.setObjectName("winClose")
        close_btn.setText(_ICON_CLOSE)
        close_btn.setFixedSize(30, 28)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setToolTip(tr("关闭", "Close"))
        close_btn.setFocusPolicy(Qt.NoFocus)
        close_btn.clicked.connect(self.hide)
        hl.addWidget(close_btn)
        root.addWidget(self._header)
        self._header.installEventFilter(self)
        header_line = QFrame(card)
        header_line.setObjectName("headerLine")
        header_line.setFixedHeight(1)
        root.addWidget(header_line)

        scroll = QScrollArea(card)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        body = QWidget(scroll)
        bl = QVBoxLayout(body)
        bl.setContentsMargins(18, 8, 16, 10)
        bl.setSpacing(7 if self._wide else 8)
        scroll.setWidget(body)
        root.addWidget(scroll, 1)
        self._scroll = scroll
        self._body = body

        # ---- 接口配置 ----
        box, lay = self._section(tr("接口配置", "API configuration"))
        self.preset_combo = ComboBox()
        for name in PROVIDER_PRESETS:
            self.preset_combo.addItem(provider_label(name), name)
        self.preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        lay.addLayout(self._row(tr("服务商", "Provider"), self.preset_combo))

        self.protocol_combo = ComboBox()
        for code, _label in API_PROTOCOLS:
            self.protocol_combo.addItem(protocol_label(code), code)
        lay.addLayout(self._row(tr("接口协议", "Protocol"), self.protocol_combo))

        self.base_edit = QLineEdit()
        self.base_edit.setPlaceholderText(
            tr("OpenAI 兼容或 Anthropic 兼容接口地址", "OpenAI-compatible or Anthropic-compatible endpoint URL")
        )
        lay.addLayout(self._row("Base URL", self.base_edit))

        self.key_edit = QLineEdit()
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.setPlaceholderText("sk-...")
        lay.addLayout(self._row("API Key", self.key_edit))

        self.model_edit = QLineEdit()
        self.model_edit.setPlaceholderText(tr("如 deepseek-flash", "e.g. deepseek-flash"))
        self.test_btn = QPushButton(tr("测试连接", "Test connection"))
        self.test_btn.setCursor(Qt.PointingHandCursor)
        self.test_btn.setFocusPolicy(Qt.NoFocus)
        self.test_btn.clicked.connect(self._on_test_clicked)
        mrow = QHBoxLayout()
        mrow.setSpacing(8)
        mrow.addWidget(self._field(tr("模型", "Model")))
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
        box, lay = self._section(tr("翻译设置", "Translation"))
        self.target_combo = ComboBox()
        self.target_combo.setEditable(True)
        self.target_combo.addItems(TARGET_LANGUAGES)
        self.style_combo = ComboBox()
        for code, _label in STYLE_MODES:
            self.style_combo.addItem(style_mode_label(code), code)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field(tr("目标语言", "Target language"), self._pair_w))
        row.addWidget(self.target_combo, 1)
        row.addSpacing(6)
        row.addWidget(self._field(tr("语境模式", "Context mode"), self._pair_w))
        row.addWidget(self.style_combo, 1)
        lay.addLayout(row)

        self.extra_edit = QPlainTextEdit()
        self.extra_edit.setPlaceholderText(
            tr(
                "可选。例如：人名保留英文；语气正式简洁…",
                "Optional. e.g. keep names in English; keep the tone formal…",
            )
        )
        self.extra_edit.setFixedHeight(50)
        self.extra_edit.setTabChangesFocus(True)
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        extra_lbl = self._field(tr("附加要求", "Extra instructions"), self._pair_w)
        extra_lbl.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        extra_lbl.setContentsMargins(0, 7, 0, 0)
        row2.addWidget(extra_lbl, 0, Qt.AlignTop)
        row2.addWidget(self.extra_edit, 1)
        lay.addLayout(row2)
        bl.addWidget(box)

        # ---- 划词与触发 ----
        box, lay = self._section(tr("划词与触发", "Selection & triggering"))
        self.trigger_combo = ComboBox()
        for code, _label in TRIGGER_MODES:
            self.trigger_combo.addItem(trigger_mode_label(code), code)
        self.hotkey_edit = QKeySequenceEdit()
        self.hotkey_edit.setToolTip(
            tr("选中文字后按下该快捷键即可直接翻译当前选区", "Press this hotkey on selected text to translate it")
        )
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field(tr("触发方式", "Trigger mode")))
        row.addWidget(self.trigger_combo, 1)
        row.addSpacing(6)
        row.addWidget(self._field_auto(tr("快捷键", "Hotkey")))
        row.addSpacing(2)
        row.addWidget(self.hotkey_edit, 1)
        lay.addLayout(row)

        clip_row = QHBoxLayout()
        clip_row.setSpacing(8)
        clip_row.addWidget(self._field(tr("剪贴板翻译", "Clipboard hotkey")))
        self.clip_hotkey_edit = QKeySequenceEdit()
        self.clip_hotkey_edit.setToolTip(
            tr(
                "复制网页/文档文本后按下即可直接翻译剪贴板内容；留空则仅通过托盘菜单触发",
                "After copying text from a webpage/document, press to translate the clipboard; leave empty to use only the tray menu",
            )
        )
        clip_row.addWidget(self.clip_hotkey_edit, 1)
        lay.addLayout(clip_row)

        self.min_chars_spin = self._spin(1, 100, 2)
        self.delay_spin = self._spin(0, 2000, 300, step=50, suffix=" ms")
        self.max_chars_spin = self._spin(500, 50000, 5000, step=500)
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        row2.addWidget(self._field_auto(tr("最小字符数", "Min characters")))
        row2.addWidget(self.min_chars_spin)
        row2.addSpacing(10)
        row2.addWidget(self._field_auto(tr("触发延迟", "Trigger delay")))
        row2.addWidget(self.delay_spin)
        row2.addSpacing(10)
        row2.addWidget(self._field_auto(tr("单次上限", "Max characters")))
        row2.addWidget(self.max_chars_spin)
        row2.addStretch(1)
        lay.addLayout(row2)
        bl.addWidget(box)

        # ---- 截图翻译（VLM） ----
        box, lay = self._section(tr("截图翻译（VLM）", "Screenshot translation (VLM)"))
        self.shot_hotkey_edit = QKeySequenceEdit()
        self.shot_hotkey_edit.setToolTip(
            tr("按下后进入全屏框选截图并翻译；留空则仅通过托盘菜单触发",
               "Press to start region capture and translate; leave empty to use the tray menu only")
        )
        shot_row = QHBoxLayout()
        shot_row.setSpacing(8)
        shot_row.addWidget(self._field(tr("截图快捷键", "Screenshot hotkey")))
        shot_row.addWidget(self.shot_hotkey_edit, 1)
        lay.addLayout(shot_row)
        self.vlm_model_edit = QLineEdit()
        self.vlm_model_edit.setPlaceholderText(
            tr(
                "留空复用当前模型；需支持图片输入，如 deepseek-flash / glm-5.3-flash / gpt-6.2-sol / claude-sonnet-5",
                "Empty = reuse current model; must accept image input, e.g. deepseek-flash / glm-5.3-flash / gpt-6.2-sol / claude-sonnet-5",
            )
        )
        lay.addLayout(self._row(tr("识别模型", "VLM model"), self.vlm_model_edit))
        bl.addWidget(box)

        # ---- 翻译记录 ----
        box, lay = self._section(tr("翻译记录", "Translation history"))
        self.history_auto_switch = SwitchButton()
        self.history_retention_combo = ComboBox()
        for days in HISTORY_RETENTION_OPTIONS:
            self.history_retention_combo.addItem(retention_label(days), days)
        self.history_retention_combo.setFixedWidth(96 if self._wide else 84)
        hrow = QHBoxLayout()
        hrow.setSpacing(8)
        hrow.addWidget(self._field_auto(tr("自动保存翻译记录", "Auto-save translations")))
        hrow.addWidget(self.history_auto_switch)
        hrow.addSpacing(10)
        hrow.addWidget(self._field_auto(tr("保留时长", "Keep records for")))
        hrow.addWidget(self.history_retention_combo)
        hrow.addStretch(1)
        lay.addLayout(hrow)
        history_hint = QLabel(
            tr(
                "到期记录会在后台定时清理；修改后点击“保存并应用”生效。",
                "Expired records are cleaned up in the background; changes take effect after Save & apply.",
            )
        )
        history_hint.setProperty("role", "hint")
        history_hint.setWordWrap(True)
        lay.addWidget(history_hint)
        hbtn_row = QHBoxLayout()
        hbtn_row.setSpacing(8)
        self.history_btn = QPushButton(tr("查看与管理翻译记录…", "View && manage history…"))
        self.history_btn.setCursor(Qt.PointingHandCursor)
        self.history_btn.setFocusPolicy(Qt.NoFocus)
        self.history_btn.clicked.connect(self.history_requested.emit)
        hbtn_row.addWidget(self.history_btn)
        hbtn_row.addStretch(1)
        lay.addLayout(hbtn_row)
        bl.addWidget(box)

        # ---- 外观与启动 ----
        box, lay = self._section(tr("外观与启动", "Appearance & startup"))
        self.theme_combo = ComboBox()
        for code, zh_label, en_label in THEME_OPTIONS:
            self.theme_combo.addItem(tr(zh_label, en_label), code)
        self.theme_combo.setFixedWidth(132 if self._wide else 118)
        self.lang_combo = ComboBox()
        for code, zh_label, en_label in LANGUAGE_OPTIONS:
            self.lang_combo.addItem(tr(zh_label, en_label), code)
        self.lang_combo.setFixedWidth(104)
        row0 = QHBoxLayout()
        row0.setSpacing(8)
        row0.addWidget(self._field_auto(tr("主题", "Theme")))
        row0.addWidget(self.theme_combo)
        row0.addSpacing(10)
        row0.addWidget(self._field_auto(tr("界面语言", "Language")))
        row0.addWidget(self.lang_combo)
        row0.addStretch(1)
        lay.addLayout(row0)
        self.theme_combo.currentIndexChanged.connect(self._on_theme_control_changed)
        self.lang_combo.currentIndexChanged.connect(self._on_lang_control_changed)

        self.font_combo = ComboBox()
        for code, _label in FONT_SIZE_CHOICES:
            self.font_combo.addItem(font_size_label(code), code)
        self.font_combo.setFixedWidth(96 if self._wide else 80)
        self.autostart_switch = SwitchButton()
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._field_auto(tr("结果窗字号", "Result font size")))
        row.addWidget(self.font_combo)
        row.addStretch(1)
        row.addWidget(self._field_auto(tr("开机自启", "Launch at login")))
        row.addWidget(self.autostart_switch)
        lay.addLayout(row)

        self.float_size_spin = self._spin(24, 72, 38, suffix=" px")
        self.float_size_spin.setFixedWidth(66)
        self.float_ox_spin = self._spin(-200, 200, 14, suffix=" px")
        self.float_ox_spin.setFixedWidth(78)
        self.float_oy_spin = self._spin(-200, 200, 16, suffix=" px")
        self.float_oy_spin.setFixedWidth(78)
        pos_tip = tr(
            "相对鼠标位置（像素）：正数在右侧/下方，负数在左侧/上方",
            "Position relative to cursor (px): positive = right/down, negative = left/up",
        )
        self.float_ox_spin.setToolTip(tr("水平偏移：", "Horizontal offset: ") + pos_tip)
        self.float_oy_spin.setToolTip(tr("垂直偏移：", "Vertical offset: ") + pos_tip)
        self.float_size_spin.setToolTip(tr("悬浮“译”按钮的直径（像素）", "Diameter of the floating “译” button (px)"))
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        row2.addWidget(self._field_auto(tr("悬浮按钮", "Floating button")))
        row2.addWidget(self._field_auto(tr("大小", "Size")))
        row2.addWidget(self.float_size_spin)
        row2.addSpacing(6)
        row2.addWidget(self._field_auto(tr("水平偏移", "Offset X")))
        row2.addWidget(self.float_ox_spin)
        row2.addSpacing(6)
        row2.addWidget(self._field_auto(tr("垂直偏移", "Offset Y")))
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
        self.restore_btn = QPushButton(tr("恢复默认设置", "Restore defaults"))
        self.restore_btn.setCursor(Qt.PointingHandCursor)
        self.restore_btn.setFocusPolicy(Qt.NoFocus)
        self.restore_btn.clicked.connect(self._on_restore_clicked)
        foot.addWidget(self.restore_btn)
        self.cancel_btn = QPushButton(tr("取消", "Cancel"))
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.setFocusPolicy(Qt.NoFocus)
        self.cancel_btn.clicked.connect(self.hide)
        self.save_btn = QPushButton(tr("保存并应用", "Save && apply"))
        self.save_btn.setProperty("role", "primary")
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.setFocusPolicy(Qt.NoFocus)
        self.save_btn.clicked.connect(self._on_save)
        foot.addWidget(self.cancel_btn)
        foot.addWidget(self.save_btn)
        foot.setContentsMargins(18, 8, 16, 14)
        self._foot_wrap = QWidget(card)
        self._foot_wrap.setLayout(foot)
        root.addWidget(self._foot_wrap)

        self._combos = [
            self.preset_combo,
            self.protocol_combo,
            self.target_combo,
            self.style_combo,
            self.trigger_combo,
            self.font_combo,
            self.history_retention_combo,
            self.theme_combo,
            self.lang_combo,
        ]

    def _section(self, title: str):
        box = QFrame()
        box.setObjectName("sectionBox")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 6, 14, 8)
        lay.setSpacing(6)
        lbl = QLabel(title)
        lbl.setProperty("role", "section")
        head = QHBoxLayout()
        head.setSpacing(7)
        bar = QFrame()
        bar.setObjectName("sectionBar")
        bar.setFixedSize(3, 12)
        head.addWidget(bar)
        head.addWidget(lbl)
        head.addStretch(1)
        lay.addLayout(head)
        return box, lay

    def _field(self, text: str, width: int = None) -> QLabel:
        l = QLabel(text)
        l.setProperty("role", "field")
        l.setFixedWidth(self._row_w if width is None else width)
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
        self.history_auto_switch.set_colors(p["accent"], p["input_border"])
        for cb in self._combos:
            cb.set_chevron_color(p["subtext"])
        self._refresh_header_buttons()

    def _refresh_header_buttons(self):
        try:
            from .config import is_dark_mode

            dark = is_dark_mode()
            self.theme_btn.setFont(QFont("Segoe MDL2 Assets", 11))
            self.theme_btn.setText("\uE708" if not dark else "\uE706")
            self.theme_btn.setToolTip(
                tr("切换到浅色主题", "Switch to light theme")
                if dark
                else tr("切换到深色主题", "Switch to dark theme")
            )
            self.lang_btn.setFont(QFont("Microsoft YaHei UI", 9, QFont.Bold))
            cur_lang = self.lang_combo.currentData() if hasattr(self, "lang_combo") else get_language()
            self.lang_btn.setText("EN" if cur_lang != "en" else "中")
            self.lang_btn.setToolTip(tr("切换界面语言为 English", "Switch UI language to 中文"))
        except Exception:
            pass

    def _on_theme_btn_clicked(self):
        from .config import is_dark_mode

        target = "light" if is_dark_mode() else "dark"
        idx = self.theme_combo.findData(target)
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)

    def _on_theme_control_changed(self, idx):
        if self._loading:
            return
        mode = self.theme_combo.itemData(idx) or "system"
        self.appearance_changed.emit({"theme": mode})

    def _on_lang_btn_clicked(self):
        cur = self.lang_combo.currentData() or "zh"
        target = "en" if cur == "zh" else "zh"
        idx = self.lang_combo.findData(target)
        if idx >= 0:
            self.lang_combo.setCurrentIndex(idx)

    def _on_lang_control_changed(self, idx):
        if self._loading:
            return
        lang = self.lang_combo.itemData(idx) or "zh"
        self.appearance_changed.emit({"ui_language": lang})

    def apply_external_appearance(self):
        self._palette = current_palette()
        self._apply_theme()

    def _fit_height(self):
        self._body.layout().activate()
        body_h = self._body.sizeHint().height()
        foot_h = self._foot_wrap.sizeHint().height() if hasattr(self, "_foot_wrap") else 0
        desired = _OUTER[1] + _OUTER[3] + 2 + self._header.height() + body_h + foot_h
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry().height() if screen else 900
        max_h = max(480, avail - 20)
        self.setFixedHeight(int(min(desired, max_h)))

    # ---------- 数据 ----------
    def load_from(self, cfg: dict):
        self._cfg = dict(cfg)
        self._loading = True
        try:
            provider = cfg.get("provider", "DeepSeek")
            if provider not in PROVIDER_PRESETS:
                provider = "自定义"
            prov_idx = self.preset_combo.findData(provider)
            self.preset_combo.setCurrentIndex(max(0, prov_idx))
            pidx = self.protocol_combo.findData(cfg.get("api_protocol", "openai"))
            self.protocol_combo.setCurrentIndex(max(0, pidx))
            tidx = self.theme_combo.findData(cfg.get("theme", "system"))
            self.theme_combo.setCurrentIndex(max(0, tidx))
            lidx = self.lang_combo.findData(cfg.get("ui_language", get_language()))
            self.lang_combo.setCurrentIndex(max(0, lidx))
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
            self.clip_hotkey_edit.setKeySequence(QKeySequence(cfg.get("clipboard_hotkey", "Ctrl+Alt+V")))
            self.vlm_model_edit.setText(cfg.get("vlm_model", ""))
            self.min_chars_spin.setValue(int(cfg.get("min_chars", 2)))
            self.delay_spin.setValue(int(cfg.get("delay_ms", 300)))
            self.max_chars_spin.setValue(int(cfg.get("max_chars", 5000)))
            fidx = self.font_combo.findData(cfg.get("font_size", "medium"))
            self.font_combo.setCurrentIndex(max(0, fidx))
            self.autostart_switch.setChecked(bool(cfg.get("autostart", False)))
            self.history_auto_switch.setChecked(bool(cfg.get("history_auto_save", False)))
            hidx = self.history_retention_combo.findData(
                normalize_retention_days(cfg.get("history_retention_days", 7))
            )
            self.history_retention_combo.setCurrentIndex(max(0, hidx))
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
        cfg["provider"] = self.preset_combo.currentData() or "自定义"
        cfg["api_protocol"] = self.protocol_combo.currentData() or "openai"
        cfg["theme"] = self.theme_combo.currentData() or "system"
        cfg["ui_language"] = self.lang_combo.currentData() or "zh"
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
        full_clip = self.clip_hotkey_edit.keySequence().toString()
        cfg["clipboard_hotkey"] = full_clip.split(",")[0].strip() if full_clip.strip() else ""
        cfg["vlm_model"] = self.vlm_model_edit.text().strip()
        cfg["min_chars"] = int(self.min_chars_spin.value())
        cfg["delay_ms"] = int(self.delay_spin.value())
        cfg["max_chars"] = int(self.max_chars_spin.value())
        cfg["font_size"] = self.font_combo.currentData() or "medium"
        cfg["float_size"] = int(self.float_size_spin.value())
        cfg["float_offset_x"] = int(self.float_ox_spin.value())
        cfg["float_offset_y"] = int(self.float_oy_spin.value())
        cfg["autostart"] = bool(self.autostart_switch.isChecked())
        cfg["history_auto_save"] = bool(self.history_auto_switch.isChecked())
        cfg["history_retention_days"] = normalize_retention_days(
            self.history_retention_combo.currentData() or 7
        )
        return cfg

    def _set_form_hint(self, text: str):
        if text:
            self._form_hint.setStyleSheet(f"color: {self._palette['danger']}; font-size: 12px;")
            self._form_hint.setText(text)
        else:
            self._form_hint.setText("")

    def _set_info_hint(self, text: str):
        if text:
            self._form_hint.setStyleSheet(f"color: {self._palette['accent']}; font-size: 12px;")
            self._form_hint.setText(text)
        else:
            self._set_form_hint("")

    def reset_to_defaults(self):
        """把表单全部控件恢复为默认配置（需再点“保存并应用”才会持久化）。"""
        self.load_from(dict(DEFAULT_CONFIG))
        self._set_info_hint(
            tr("已恢复默认设置，点击“保存并应用”后生效。", "Defaults restored. Click “Save & apply” to apply.")
        )

    def _on_restore_clicked(self):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(tr("恢复默认设置", "Restore default settings"))
        box.setText(
            tr(
                "确定将所有设置恢复为默认值吗？\n接口配置、API Key、快捷键、主题、界面语言与翻译记录设置都会重置；点击“保存并应用”后才会生效。",
                "Reset all settings to their defaults?\nAPI configuration, API key, hotkeys, theme, UI language and history settings will all be reset; changes take effect after “Save & apply”.",
            )
        )
        ok = box.addButton(tr("恢复默认设置", "Restore defaults"), QMessageBox.AcceptRole)
        cancel = box.addButton(tr("取消", "Cancel"), QMessageBox.RejectRole)
        box.setDefaultButton(cancel)
        box.exec_()
        if box.clickedButton() is ok:
            self.reset_to_defaults()

    # ---------- 事件 ----------
    def _on_preset_changed(self, idx: int):
        if self._loading:
            return
        name = self.preset_combo.itemData(idx)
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
            self._set_form_hint(tr("请填写 Base URL", "Please enter the Base URL"))
            return
        if not cfg["model"]:
            self._set_form_hint(tr("请填写模型名称", "Please enter the model name"))
            return
        spec = qt_to_pynput_hotkey(cfg["hotkey"])
        if (not cfg["hotkey"]) or spec is None or not any(
            m in spec for m in ("<ctrl>", "<alt>", "<shift>", "<cmd>")
        ):
            self._set_form_hint(
                tr("快捷键无效：需为 修饰键 + 主键，如 Ctrl+Alt+T", "Invalid hotkey: use a modifier + key, e.g. Ctrl+Alt+T")
            )
            return
        shot_seq = cfg["screenshot_hotkey"]
        shot_spec = None
        if shot_seq:
            shot_spec = qt_to_pynput_hotkey(shot_seq)
            if shot_spec is None or not any(
                m in shot_spec for m in ("<ctrl>", "<alt>", "<shift>", "<cmd>")
            ):
                self._set_form_hint(
                    tr(
                        "截图快捷键无效：留空可禁用快捷键，或使用 修饰键 + 主键（如 Ctrl+Alt+S）",
                        "Invalid screenshot hotkey: leave empty to disable, or use a modifier + key (e.g. Ctrl+Alt+S)",
                    )
                )
                return
            if shot_spec == spec:
                self._set_form_hint(
                    tr("截图快捷键不能与划词快捷键相同", "The screenshot hotkey must differ from the selection hotkey")
                )
                return
        clip_seq = cfg["clipboard_hotkey"]
        if clip_seq:
            clip_spec = qt_to_pynput_hotkey(clip_seq)
            if clip_spec is None or not any(
                m in clip_spec for m in ("<ctrl>", "<alt>", "<shift>", "<cmd>")
            ):
                self._set_form_hint(
                    tr(
                        "剪贴板快捷键无效：留空可禁用快捷键，或使用 修饰键 + 主键（如 Ctrl+Alt+V）",
                        "Invalid clipboard hotkey: leave empty to disable, or use a modifier + key (e.g. Ctrl+Alt+V)",
                    )
                )
                return
            if clip_spec == spec:
                self._set_form_hint(
                    tr("剪贴板快捷键不能与划词快捷键相同", "The clipboard hotkey must differ from the selection hotkey")
                )
                return
            if shot_spec and clip_spec == shot_spec:
                self._set_form_hint(
                    tr("剪贴板快捷键不能与截图快捷键相同", "The clipboard hotkey must differ from the screenshot hotkey")
                )
                return
        self._set_form_hint("")
        self.saved.emit(cfg)
        self.hide()

    def _on_test_clicked(self):
        if self._testing:
            return
        cfg = self._collect()
        if not cfg["api_key"]:
            self._set_test_status(tr("请先填写 API Key", "Please enter an API key first"), False)
            return
        self._testing = True
        self.test_btn.setEnabled(False)
        self.test_btn.setText(tr("测试中…", "Testing…"))
        self._set_test_status(tr("正在连接…", "Connecting…"), None)
        threading.Thread(target=self._test_worker, args=(cfg,), daemon=True).start()

    def _test_worker(self, cfg: dict):
        ok, msg = test_connection(cfg)
        self._testResult.emit(bool(ok), msg)

    def _on_test_result(self, ok: bool, msg: str):
        self._testing = False
        self.test_btn.setEnabled(True)
        self.test_btn.setText(tr("测试连接", "Test connection"))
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
