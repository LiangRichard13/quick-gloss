# -*- coding: utf-8 -*-
"""使用说明窗口：从设置顶栏的「?」打开，随主题与界面语言实时刷新。"""

from PyQt5.QtCore import QEvent, QRectF, Qt
from PyQt5.QtGui import QPainter
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QShortcut,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .i18n import get_language, is_en, tr
from .selection import OwnWindows
from .theme import current_palette, paint_card_shadow, settings_qss

_ICON_CLOSE = "\uE8BB"
_OUTER = (16, 12, 16, 18)
_SCROLLBAR_RESERVE = 12

_ZH_SECTIONS = [
    ("快速开始", [
        ("p", "首次运行且尚未填写 API Key 时会自动打开设置窗口；之后可双击托盘图标，或在托盘右键菜单选择“设置…”打开。"),
        ("ul", [
            "在“接口配置”选择服务商预设；如使用其他服务，选择“自定义”并填写 <b>Base URL</b>、<b>接口协议</b>（OpenAI 兼容 / Anthropic 兼容）和模型名称。",
            "填写 <b>API Key</b>，点击“测试连接”确认可用后，再点击“保存并应用”。",
            "若当前模型不支持图片输入，可在“截图翻译（VLM）”中单独填写支持视觉的“识别模型”；留空则复用当前模型。",
            "设置窗口底部的「恢复默认设置」可确认后将所有设置重置为默认值（含接口配置、API Key、快捷键、主题、界面语言与翻译记录设置）；点击“保存并应用”后才会生效。",
        ]),
    ]),
    ("划词翻译", [
        ("ul", [
            "用鼠标选中文字并松开：默认在光标附近出现蓝色悬浮按钮，点击即可翻译；也可把“触发方式”改为“划词后自动翻译”。",
            "全局快捷键（默认 <b>Ctrl+Alt+T</b>）：选中文字后按下快捷键，直接翻译当前选区。",
            "支持拖选、双击选词、三击选段和 Shift+点击；只有在文本光标上按下时才会响应，拖动窗口或滚动条不会误触发。",
            "“最小字符数”“触发延迟”“单次上限”分别控制触发门槛、松开鼠标后的等待时间和单次翻译的最大字符数；超过上限时会先询问是否继续。",
        ]),
    ]),
    ("剪贴板与截图翻译", [
        ("ul", [
            "<b>剪贴板翻译</b>：复制文本后按 <b>Ctrl+Alt+V</b>（可在设置中修改），或在托盘菜单选择“翻译剪贴板”。翻译过程不会改动剪贴板原有内容，适合网页、PDF、文档中的长内容。",
            "<b>截图翻译</b>：按 <b>Ctrl+Alt+S</b> 或从托盘菜单选择“截图翻译”，屏幕变暗后拖动框选区域，松开鼠标即开始识别并翻译；按 <b>Esc</b>、右键或点击取消可退出框选。",
            "截图翻译只翻译图片中可见的文字，不描述画面内容，也不在本地做 OCR；需要支持图片输入的视觉模型（VLM）。",
            "剪贴板与截图快捷键均可留空以禁用对应快捷键，仅从托盘菜单触发。",
        ]),
    ]),
    ("结果窗口", [
        ("ul", [
            "译文流式显示，支持 Markdown（标题、列表、表格、代码块等）和 LaTeX 公式：行内 $...$ 或 \\(...\\)，独立 $$...$$ 或 \\[...\\]。",
            "译文中的链接可直接点击，在系统默认浏览器（或邮件程序）中打开；以 www. 开头或省略协议的域名会自动补全为 https://。",
            "右上角按钮依次为：显示原文/译文切换（有原文时）、重新翻译、保存译文、复制译文、固定窗口、关闭。",
            "点击保存按钮可将当前译文保存到翻译记录；若在设置中开启「自动保存翻译记录」，翻译完成后会自动保存，保存按钮显示为已保存状态。",
            "点击复制按钮可选择三种复制方式：<b>Markdown 源码</b>、<b>纯文本</b>（去掉标记，保留列表、表格与公式文本）、<b>富文本</b>（保留标题、加粗、表格、代码块等格式及渲染后的公式，适合粘贴到 Word 等文档）。",
            "默认点击窗口外会自动关闭；点击图钉固定后，点击外部不会关闭；拖动顶栏可移动窗口。",
            "较长文本会自动按段落或句子拆分后顺序翻译，标题栏显示当前进度（如 · 2/4），所有分段自动合并到同一窗口。",
        ]),
    ]),
    ("翻译记录", [
        ("ul", [
            "在“设置 → 翻译记录”中可开启「自动保存翻译记录」（默认关闭）并选择保留时长（1 / 3 / 7 / 14 / 30 天，默认 7 天）。程序启动时和运行期间会在后台线程定时清理到期记录，不影响界面和翻译。",
            "点击「查看与管理翻译记录…」打开独立管理窗口：直接显示时间戳、翻译方式（划词 / 剪贴板 / 截图）、语言方向、模型及原文/译文概览；点击「详情」可展开查看保存方式（自动 / 手动）、服务商、接口协议、语境模式和字符数。",
            "可单条删除、勾选后批量删除，也可按时间批量删除（早于 1 / 3 / 7 / 14 / 30 天或指定日期）。",
            "勾选一条或多条记录后可导出为 TXT（纯文本）、Markdown（.md）或 Word 富文本（.doc）；多条记录按时间顺序拼接为一份文件，每条带时间 / 方式 / 语言 / 模型元信息标题。",
            "翻译记录保存在 %APPDATA%\\WordTranslator\\history.json（译文按 Markdown 源格式保存）；卸载程序不会删除该文件。",
        ]),
    ]),
    ("托盘与快捷键", [
        ("ul", [
            "程序常驻系统托盘；双击托盘图标打开设置。右键菜单包含：设置…、截图翻译、翻译剪贴板、暂停划词监控、退出。",
            "“暂停划词监控”仅暂停鼠标划词与划词快捷键，截图和剪贴板快捷键仍可使用，悬浮按钮会暂时隐藏。",
            "快捷键必须包含修饰键（Ctrl / Alt / Shift / Win）；划词快捷键必填，截图与剪贴板快捷键可留空，三个快捷键不能重复。",
            "程序为单实例：再次启动会直接唤起已运行实例的设置窗口。",
        ]),
    ]),
    ("语言、语境与外观", [
        ("ul", [
            "自动识别源语言并翻译为目标语言；若原文语言已与目标语言一致，则自动改译为反向语言（目标为中文时译成英文，否则译成简体中文）。",
            "目标语言可从下拉选择，也可直接输入其他语言名称。",
            "语境模式包括自动识别语域、强制学术论文、强制技术文档、强制日常口语；“附加要求”可补充术语、人名、语气或格式偏好。",
            "顶栏的月亮/太阳按钮可即时切换浅色/深色主题；“EN/中”按钮可即时切换中英文界面，更改会自动保存。",
            "“外观与启动”可调整结果窗字号、开机自启，以及悬浮按钮的大小和相对光标的水平/垂直偏移，避免与页面原有悬浮元素重叠。",
        ]),
    ]),
    ("常见问题", [
        ("ul", [
            "提示 API Key 无效、余额/额度不足、模型不存在或“模型返回了空内容”：请检查服务商预设、协议、Base URL、模型名称与账户余额，并用“测试连接”排查。",
            "划词后没有反应：确认未开启“暂停划词监控”、所选文字达到最小字符数，且按下时鼠标位于文本光标上；在浏览器 PDF 等场景可改用剪贴板翻译或截图翻译。",
            "快捷键无效：请使用“修饰键 + 主键”的组合，并确保划词、截图、剪贴板三个快捷键互不相同。",
            "公式没有渲染成数学公式：多为模型未按 LaTeX 定界符输出，可在“附加要求”中强调保留 $...$ / $$...$$ 公式格式。",
        ]),
    ]),
]

_EN_SECTIONS = [
    ("Quick start", [
        ("p", "If no API key is configured on first launch, Settings opens automatically. Later, double-click the tray icon or right-click it and choose “Settings…”."),
        ("ul", [
            "Under “API configuration”, pick a provider preset. For other services choose “Custom” and fill in the <b>Base URL</b>, <b>Protocol</b> (OpenAI-compatible / Anthropic-compatible) and model name.",
            "Enter your <b>API key</b>, click “Test connection”, then “Save & apply”.",
            "If your current model does not accept images, set a vision-capable “VLM model” under “Screenshot translation (VLM)”; leave it empty to reuse the current model.",
            "“Restore defaults” at the bottom of Settings resets all fields to their default values (including API configuration, API key, hotkeys, theme, UI language and history settings) after confirmation; click “Save & apply” to apply.",
        ]),
    ]),
    ("Selection translation", [
        ("ul", [
            "Select text and release the mouse: by default a blue floating button appears near the cursor — click it to translate. You can switch “Trigger mode” to “Auto-translate after selection”.",
            "Global hotkey (default <b>Ctrl+Alt+T</b>): select text and press the hotkey to translate the selection immediately.",
            "Drag selection, double-click word, triple-click paragraph and Shift+click are supported. It triggers only when the press starts on a text I-beam cursor, so dragging windows or scrollbars will not fire it.",
            "“Min characters”, “Trigger delay” and “Max characters” control the threshold, the wait after releasing the mouse, and the per-request limit. Exceeding the limit asks for confirmation first.",
        ]),
    ]),
    ("Clipboard & screenshot translation", [
        ("ul", [
            "<b>Clipboard translation</b>: after copying text, press <b>Ctrl+Alt+V</b> (configurable) or choose “Translate clipboard” in the tray menu. It never modifies the clipboard and suits long content in webpages, PDFs and documents.",
            "<b>Screenshot translation</b>: press <b>Ctrl+Alt+S</b> or choose “Screenshot translation” in the tray menu. The screen dims — drag to select a region and release to recognize and translate. Press <b>Esc</b>, right-click or click Cancel to abort.",
            "Only visible text in the image is translated. The scene is not described and no local OCR is used; a vision-capable model (VLM) is required.",
            "Both clipboard and screenshot hotkeys can be left empty to disable them and use only the tray menu.",
        ]),
    ]),
    ("Result window", [
        ("ul", [
            "Translations stream in and support Markdown (headings, lists, tables, code blocks, etc.) and LaTeX math: inline $...$ or \\(...\\), display $$...$$ or \\[...\\].",
            "Links in the translation are clickable and open in your default browser (or mail app); www. or scheme-less domains are completed to https:// automatically.",
            "Header buttons, left to right: toggle original/translation (when source exists), retranslate, save translation, copy translation, pin window, close.",
            "Click the save button to store the current translation in Translation history; if “Auto-save translations” is enabled in Settings, finished translations are saved automatically and the save button shows as saved.",
            "The copy button opens a menu with three formats: <b>Markdown source</b>, <b>plain text</b> (markup stripped, lists/tables/formula text kept), or <b>rich text</b> (formatted headings, bold, tables, code blocks and rendered math, ready to paste into Word and similar apps).",
            "By default clicking outside closes the window. Pin it with the pin button to keep it open; drag the header to move it.",
            "Long text is split at paragraph or sentence boundaries and translated sequentially. The header shows progress (e.g. · 2/4) and all parts are merged into the same window.",
        ]),
    ]),
    ("Translation history", [
        ("ul", [
            "In “Settings → Translation history” you can enable “Auto-save translations” (off by default) and choose how long records are kept (1 / 3 / 7 / 14 / 30 days, default 7 days). Expired records are cleaned up by a background thread at startup and periodically while running, without blocking the UI or translations.",
            "Click “View & manage history…” to open the standalone manager: it directly shows the timestamp, translation method (selection / clipboard / screenshot), language direction, model and source/translation previews. Click “Details” to expand the save type (auto / manual), provider, protocol, context mode and character counts.",
            "Delete records individually, delete selected records in bulk, or delete by time (older than 1 / 3 / 7 / 14 / 30 days or a chosen date).",
            "Select one or more records and export them as TXT (plain text), Markdown (.md) or Word rich text (.doc). Multiple records are merged chronologically into one file, each with a timestamp / method / language / model metadata heading.",
            "History is stored in %APPDATA%\\WordTranslator\\history.json (translations are saved as raw Markdown source); uninstalling the app keeps this file.",
        ]),
    ]),
    ("Tray & hotkeys", [
        ("ul", [
            "The app lives in the system tray. Double-click the tray icon to open Settings. The context menu has Settings…, Screenshot translation, Translate clipboard, Pause selection monitoring, Quit.",
            "“Pause selection monitoring” pauses only mouse selection and the selection hotkey; screenshot and clipboard hotkeys keep working, and the floating button is hidden while paused.",
            "Hotkeys require a modifier (Ctrl / Alt / Shift / Win). The selection hotkey is required; screenshot and clipboard hotkeys may be empty. The three hotkeys must be distinct.",
            "The app is single-instance: launching it again brings up the Settings window of the running instance.",
        ]),
    ]),
    ("Language, context & appearance", [
        ("ul", [
            "The source language is detected automatically and translated into your target language. If the text is already in the target language, it is translated into the reverse language (English when the target is Chinese, otherwise Simplified Chinese).",
            "Choose the target language from the list or type another language name directly.",
            "Context modes: Auto-detect register, Force academic paper, Force technical docs, Force casual speech. Use “Extra instructions” for terminology, names, tone or formatting preferences.",
            "The moon/sun button in the header switches light/dark theme instantly, and the “EN/中” button switches the UI language instantly; both are saved automatically.",
            "“Appearance & startup” adjusts result font size, launch at login, and the floating button's size and offsets relative to the cursor to avoid overlapping page widgets.",
        ]),
    ]),
    ("FAQ", [
        ("ul", [
            "Errors such as invalid API key, insufficient balance/quota, model not found or “The model returned an empty response”: check the provider preset, protocol, Base URL, model name and account balance, and use “Test connection”.",
            "Nothing happens after selecting text: make sure selection monitoring is not paused, the selection reaches the minimum length, and the press starts on a text cursor. For PDFs in the browser, try clipboard or screenshot translation instead.",
            "Hotkey not working: use a modifier + key combination and make sure the selection, screenshot and clipboard hotkeys are all different.",
            "Math not rendered: the model may not have used LaTeX delimiters. Add a reminder in “Extra instructions” to keep $...$ / $$...$$ math formatting.",
        ]),
    ]),
]


class ManualDialog(QWidget):
    """无边框圆角的使用说明卡片窗口。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._palette = current_palette()
        self._built_lang = None
        self._key = f"manual_{id(self)}"
        self._drag_offset = None
        self.setWindowTitle(tr("使用说明 - QuickGloss", "User guide - QuickGloss"))
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._build_ui()
        self.refresh()
        QShortcut(Qt.Key_Escape, self, activated=self.close)

    # ---------- 构建 ----------
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(*_OUTER)
        outer.setSpacing(0)

        card = QFrame(self)
        card.setObjectName("manualCard")
        outer.addWidget(card)
        root = QVBoxLayout(card)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 顶栏（可拖拽）
        self._header = QWidget(card)
        self._header.setFixedHeight(48)
        self._header.setCursor(Qt.SizeAllCursor)
        hl = QHBoxLayout(self._header)
        hl.setContentsMargins(18, 10, 10, 4)
        hl.setSpacing(8)

        badge = QLabel("?", self._header)
        badge.setObjectName("manualBadge")
        badge.setFixedSize(24, 24)
        badge.setAlignment(Qt.AlignCenter)
        badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(badge)

        self._title_lbl = QLabel("", self._header)
        self._title_lbl.setObjectName("winTitle")
        self._title_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(self._title_lbl)

        self._sub_lbl = QLabel("", self._header)
        self._sub_lbl.setProperty("role", "hint")
        self._sub_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(self._sub_lbl)
        hl.addStretch(1)

        self._close_btn = QToolButton(self._header)
        self._close_btn.setObjectName("winClose")
        self._close_btn.setText(_ICON_CLOSE)
        self._close_btn.setFixedSize(30, 28)
        self._close_btn.setCursor(Qt.PointingHandCursor)
        self._close_btn.setFocusPolicy(Qt.NoFocus)
        self._close_btn.clicked.connect(self.close)
        hl.addWidget(self._close_btn)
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
        self._content = QWidget(scroll)
        cl = QVBoxLayout(self._content)
        cl.setContentsMargins(18, 10, 16, 14)
        cl.setSpacing(10)
        scroll.setWidget(self._content)
        root.addWidget(scroll, 1)
        self._scroll = scroll

    def _rebuild_content(self):
        lang = get_language()
        self._built_lang = lang
        lay = self._content.layout()
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        sections = _EN_SECTIONS if lang == "en" else _ZH_SECTIONS
        for title, blocks in sections:
            box = self._make_section(title, blocks)
            lay.addWidget(box)
            # 立即显示新分区，使布局可同步计算 heightForWidth（语言热切换时窗口尺寸正确收缩/扩展）
            box.show()
        lay.addStretch(1)

    def _make_section(self, title: str, blocks):
        box = QFrame()
        box.setObjectName("sectionBox")
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 9, 14, 12)
        lay.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(7)
        bar = QFrame()
        bar.setObjectName("sectionBar")
        bar.setFixedSize(3, 12)
        head.addWidget(bar)
        title_lbl = QLabel(title)
        title_lbl.setProperty("role", "section")
        head.addWidget(title_lbl)
        head.addStretch(1)
        lay.addLayout(head)

        for kind, value in blocks:
            if kind == "p":
                lay.addWidget(self._text_label(value))
            elif kind == "ul":
                for item in value:
                    lay.addLayout(self._bullet_row(item))
        return box

    @staticmethod
    def _text_label(html: str) -> QLabel:
        lbl = QLabel(html)
        lbl.setTextFormat(Qt.RichText)
        lbl.setWordWrap(True)
        lbl.setProperty("role", "manualText")
        lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        return lbl

    def _bullet_row(self, html: str) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        dot = QLabel("•")
        dot.setProperty("role", "bullet")
        dot.setFixedWidth(10)
        dot.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        row.addWidget(dot, 0, Qt.AlignTop)
        row.addWidget(self._text_label(html), 1)
        return row

    # ---------- 主题 / 语言 / 尺寸 ----------
    def refresh(self):
        self._palette = current_palette()
        if self._built_lang != get_language():
            self._rebuild_content()
        self._apply_theme()

    def apply_external_appearance(self):
        self.refresh()
        if self.isVisible():
            self._fit_size(preserve_center=True)

    def _apply_theme(self):
        self._palette = current_palette()
        self.setStyleSheet(settings_qss(self._palette))
        self.setWindowTitle(tr("使用说明 - QuickGloss", "User guide - QuickGloss"))
        self._title_lbl.setText(tr("使用说明", "User guide"))
        self._sub_lbl.setText(tr("QuickGloss · 划词、剪贴板与截图翻译", "QuickGloss · Selection, clipboard & screenshot translation"))
        self._close_btn.setToolTip(tr("关闭", "Close"))
        self._scroll.setStyleSheet(
            f"QScrollArea {{ background: transparent; border: none; }}"
            f"QScrollArea > QWidget > QWidget {{ background: transparent; }}"
        )

    def _fit_size(self, preserve_center: bool = False):
        screen = self.screen() or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        max_w = (avail.width() - 40) if avail else 620
        width = max(420, min(660 if is_en() else 600, max_w))
        old_cx = self.x() + self.width() // 2
        self.setFixedWidth(int(width))

        content_w = int(width) - _OUTER[0] - _OUTER[2] - 2 - _SCROLLBAR_RESERVE
        lay = self._content.layout()
        lay.activate()
        if lay.hasHeightForWidth():
            content_h = lay.heightForWidth(content_w)
        else:
            content_h = lay.sizeHint().height()
        if content_h <= 0:
            content_h = self._content.sizeHint().height()
        desired = _OUTER[1] + _OUTER[3] + 2 + self._header.height() + int(content_h)
        avail_h = avail.height() if avail else 900
        max_h = max(420, min(840, avail_h - 80))
        height = int(min(max(360, desired), max_h))
        self.setFixedHeight(height)
        if preserve_center:
            self.move(old_cx - int(width) // 2, self.y())

    def show_centered(self, anchor=None):
        self.refresh()
        self._fit_size(preserve_center=False)
        screen = None
        if anchor is not None and anchor.isVisible():
            screen = QApplication.screenAt(anchor.frameGeometry().center()) or anchor.screen()
        if screen is None:
            screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        w, h = self.width(), self.height()
        if anchor is not None and anchor.isVisible():
            ag = anchor.frameGeometry()
            x = ag.center().x() - w // 2
            y = ag.center().y() - h // 3
        elif avail is not None:
            x = avail.center().x() - w // 2
            y = avail.center().y() - h // 2
        else:
            x, y = 80, 80
        if avail is not None:
            x = max(avail.left() + 12, min(x, avail.right() - w - 12))
            y = max(avail.top() + 12, min(y, avail.bottom() - h - 12))
        self.move(int(x), int(y))
        self.show()
        self.raise_()
        self.activateWindow()

    # ---------- 窗口矩形 / 拖拽 ----------
    def _sync_rect(self):
        g = self.frameGeometry()
        OwnWindows.set_rect(self._key, (g.x(), g.y(), g.width(), g.height()))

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

    def hideEvent(self, e):
        OwnWindows.clear(self._key)
        super().hideEvent(e)

    def closeEvent(self, e):
        OwnWindows.clear(self._key)
        super().closeEvent(e)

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
