# -*- coding: utf-8 -*-
"""配色、QSS 样式与通用绘制工具（浅色/深色自动跟随系统）。"""

from PyQt5.QtCore import QRectF, Qt
from PyQt5.QtGui import QColor

from .config import is_dark_mode
from .constants import FONT_PX

PALETTES = {
    "light": {
        "bg": "#F3F4F6",
        "card": "#FFFFFF",
        "card_border": "#E4E7EC",
        "section_bg": "#F7F8FA",
        "text": "#1F2328",
        "subtext": "#6B7280",
        "border": "#DDE1E7",
        "input_bg": "#FFFFFF",
        "input_border": "#CFD5DD",
        "input_hover": "#AEB9C8",
        "btn_bg": "#FFFFFF",
        "btn_hover": "#F0F2F5",
        "hover": "rgba(0, 0, 0, 0.06)",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "accent_top": "#4F8DF9",
        "danger": "#DC2626",
        "success": "#16A34A",
        "code_bg": "#F3F4F6",
        "code_border": "#E5E7EB",
        "scroll": "#C9CED6",
        "shadow_alpha": 42,
    },
    "dark": {
        "bg": "#121418",
        "card": "#1E2128",
        "card_border": "#2C313B",
        "section_bg": "#181B22",
        "text": "#E7E9ED",
        "subtext": "#9AA2AF",
        "border": "#343A46",
        "input_bg": "#20242C",
        "input_border": "#3A4150",
        "input_hover": "#566175",
        "btn_bg": "#272C36",
        "btn_hover": "#323846",
        "hover": "rgba(255, 255, 255, 0.08)",
        "accent": "#3B82F6",
        "accent_hover": "#2563EB",
        "accent_top": "#5B9BFA",
        "danger": "#F87171",
        "success": "#4ADE80",
        "code_bg": "#15181E",
        "code_border": "#2A2F39",
        "scroll": "#4B5260",
        "shadow_alpha": 120,
    },
}


def current_palette() -> dict:
    return dict(PALETTES["dark" if is_dark_mode() else "light"])


def page_theme(p: dict, font_key: str = "medium") -> dict:
    """传给结果页 JS 的渲染配色。"""
    return {
        "bg": p["card"],
        "text": p["text"],
        "subtext": p["subtext"],
        "border": p["border"],
        "accent": p["accent"],
        "code_bg": p["code_bg"],
        "code_border": p["code_border"],
        "font_size": FONT_PX.get(font_key, 15),
    }


def settings_qss(p: dict) -> str:
    return f"""
QFrame#settingsCard, QFrame#manualCard, QFrame#historyCard {{
    background: {p['card']};
    border: 1px solid {p['card_border']};
    border-radius: 14px;
}}
QFrame#historyItem {{
    background: {p['section_bg']};
    border: 1px solid {p['card_border']};
    border-radius: 10px;
}}
QFrame#sectionBox {{
    background: {p['section_bg']};
    border: 1px solid {p['card_border']};
    border-radius: 12px;
}}
QFrame#headerLine {{
    background: {p['card_border']};
    border: none;
}}
QFrame#sectionBar {{
    background: {p['accent']};
    border: none;
    border-radius: 1.5px;
}}
QLabel {{
    color: {p['text']};
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}}
QLabel#winTitle {{
    font-size: 16px;
    font-weight: 700;
}}
QLabel[role="section"] {{
    color: {p['subtext']};
    font-size: 12px;
    font-weight: 600;
}}
QLabel[role="field"] {{
    color: {p['text']};
    font-size: 13px;
}}
QLabel[role="hint"] {{
    color: {p['subtext']};
    font-size: 12px;
}}
QLabel[role="manualText"] {{
    color: {p['text']};
    font-size: 13px;
}}
QLabel[role="bullet"] {{
    color: {p['accent']};
    font-size: 13px;
    font-weight: 700;
}}
QLabel[role="badge"] {{
    color: {p['accent']};
    border: 1px solid {p['accent']};
    border-radius: 8px;
    padding: 1px 6px;
    font-size: 11px;
    font-weight: 600;
}}
QLabel[role="historyTime"] {{
    color: {p['text']};
    font-size: 12px;
    font-weight: 600;
}}
QLabel[role="historyMeta"] {{
    color: {p['accent']};
    font-size: 12px;
    font-weight: 600;
}}
QLabel[role="historyPreview"] {{
    color: {p['text']};
    font-size: 12px;
}}
QLabel#manualBadge, QLabel#historyBadge {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {p['accent_top']}, stop:1 {p['accent']});
    color: #ffffff;
    border-radius: 12px;
    font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
    font-size: 13px;
    font-weight: 700;
}}
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QKeySequenceEdit, QDateEdit {{
    background: {p['input_bg']};
    color: {p['text']};
    border: 1px solid {p['input_border']};
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 13px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    selection-background-color: {p['accent']};
    selection-color: #ffffff;
}}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover, QSpinBox:hover, QKeySequenceEdit:hover, QDateEdit:hover {{
    border: 1px solid {p['input_hover']};
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QKeySequenceEdit:focus, QDateEdit:focus {{
    border: 1px solid {p['accent']};
}}
QCheckBox {{
    color: {p['text']};
    font-size: 12px;
    spacing: 6px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border: 1px solid {p['input_hover']};
    border-radius: 4px;
    background: {p['input_bg']};
}}
QCheckBox::indicator:hover {{
    border-color: {p['accent']};
}}
QCheckBox::indicator:checked, QCheckBox::indicator:indeterminate {{
    background: {p['accent']};
    border-color: {p['accent']};
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
}}
QComboBox::down-arrow {{
    image: none;
    width: 0px;
    height: 0px;
}}
QComboBox QLineEdit {{
    border: none;
    background: transparent;
    padding: 0px;
    border-radius: 0px;
}}
QComboBox QAbstractItemView {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['border']};
    border-radius: 6px;
    selection-background-color: {p['accent']};
    selection-color: #ffffff;
    outline: 0;
    padding: 4px;
}}
QSpinBox::up-button, QSpinBox::down-button {{
    width: 0;
    border: none;
}}
QKeySequenceEdit {{
    padding: 5px 8px;
}}
QPushButton {{
    background: {p['btn_bg']};
    color: {p['text']};
    border: 1px solid {p['input_border']};
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 13px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}}
QPushButton:hover {{
    background: {p['btn_hover']};
    border-color: {p['input_hover']};
}}
QPushButton:pressed {{
    background: {p['border']};
}}
QPushButton:disabled {{
    color: {p['subtext']};
}}
QPushButton[role="primary"] {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {p['accent_top']}, stop:1 {p['accent']});
    color: #ffffff;
    border: none;
    font-weight: 600;
    padding: 8px 20px;
}}
QPushButton[role="primary"]:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {p['accent']}, stop:1 {p['accent_hover']});
}}
QPushButton[role="primary"]:pressed {{
    background: {p['accent_hover']};
}}
QPushButton[role="danger"] {{
    color: {p['danger']};
}}
QPushButton[role="danger"]:hover {{
    border-color: {p['danger']};
}}
QPushButton[role="danger"]:disabled {{
    color: {p['subtext']};
}}
QPushButton[role="link"] {{
    background: transparent;
    border: none;
    color: {p['accent']};
    padding: 2px 4px;
    font-size: 12px;
}}
QPushButton[role="link"]:hover {{
    color: {p['accent_hover']};
    background: transparent;
    border: none;
}}
QPushButton[role="dangerLink"] {{
    background: transparent;
    border: none;
    color: {p['subtext']};
    padding: 2px 6px;
    font-size: 12px;
}}
QPushButton[role="dangerLink"]:hover {{
    color: {p['danger']};
    background: transparent;
    border: none;
}}
QToolButton#winClose {{
    background: transparent;
    border: none;
    border-radius: 7px;
    color: {p['subtext']};
    font-family: "Segoe MDL2 Assets";
    font-size: 11px;
}}
QToolButton#winClose:hover {{
    background: #E81123;
    color: #ffffff;
}}
QToolButton#headerBtn {{
    background: transparent;
    border: none;
    border-radius: 7px;
    color: {p['subtext']};
    font-size: 12px;
}}
QToolButton#headerBtn:hover {{
    background: {p['hover']};
    color: {p['text']};
}}
QToolButton#helpBtn {{
    background: transparent;
    border: 1px solid {p['input_border']};
    border-radius: 14px;
    color: {p['subtext']};
    font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
    font-size: 13px;
    font-weight: 700;
}}
QToolButton#helpBtn:hover {{
    background: {p['hover']};
    border-color: {p['accent']};
    color: {p['accent']};
}}
QToolButton#helpBtn:pressed {{
    background: {p['border']};
}}
QScrollArea {{
    background: transparent;
    border: none;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {p['scroll']};
    border-radius: 3px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QAbstractScrollArea::corner {{
    background: transparent;
}}
"""


def result_qss(p: dict) -> str:
    return f"""
QFrame#card {{
    background: {p['card']};
    border: 1px solid {p['card_border']};
    border-radius: 12px;
}}
QLabel#langLabel {{
    color: {p['subtext']};
    font-size: 12px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}}
QToolButton#iconBtn {{
    background: transparent;
    border: none;
    border-radius: 6px;
    color: {p['subtext']};
    font-family: "Segoe MDL2 Assets";
    font-size: 12px;
}}
QToolButton#iconBtn:hover {{
    background: {p['hover']};
    color: {p['text']};
}}
QToolButton#iconBtn:disabled {{
    color: {p['border']};
}}
QToolButton#iconBtn[active="true"] {{
    background: {p['accent']};
    color: #ffffff;
}}
QToolButton#iconBtn[active="true"]:hover {{
    background: {p['accent_hover']};
    color: #ffffff;
}}
QToolButton#iconBtn[active="true"]:disabled {{
    background: {p['accent']};
    color: #ffffff;
}}
QLabel#overlayLabel {{
    color: {p['text']};
    font-size: 13px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}}
QLabel#overlayLabel[kind="error"] {{
    color: {p['danger']};
}}
QLabel#overlayLabel[kind="muted"] {{
    color: {p['subtext']};
}}
QPushButton#primaryBtn {{
    background: {p['accent']};
    color: #ffffff;
    border: none;
    border-radius: 7px;
    padding: 6px 16px;
    font-size: 13px;
    font-weight: 600;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
}}
QPushButton#primaryBtn:hover {{
    background: {p['accent_hover']};
}}
"""


def menu_qss(p: dict) -> str:
    return f"""
QMenu {{
    background: {p['card']};
    color: {p['text']};
    border: 1px solid {p['card_border']};
    border-radius: 8px;
    padding: 5px;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}}
QMenu::item {{
    padding: 7px 28px 7px 14px;
    border-radius: 6px;
    background: transparent;
}}
QMenu::item:selected {{
    background: {p['hover']};
}}
QMenu::item:disabled {{
    color: {p['subtext']};
}}
QMenu::separator {{
    height: 1px;
    background: {p['border']};
    margin: 5px 8px;
}}
"""


def paint_card_shadow(painter, card_rect, radius: float = 12.0, base_alpha: int = 42):
    """在透明顶层窗口上为卡片绘制柔和投影（在卡片控件后方调用）。"""
    painter.setRenderHint(painter.Antialiasing, True)
    painter.setPen(Qt.NoPen)
    for i in range(10, 0, -1):
        r = QRectF(card_rect).adjusted(-i * 0.55, -i * 0.3 + 2.0, i * 0.55, i * 0.75 + 2.0)
        alpha = max(2, int(base_alpha / (i * 2.4)))
        painter.setBrush(QColor(0, 0, 0, alpha))
        painter.drawRoundedRect(r, radius + i * 0.4, radius + i * 0.4)
