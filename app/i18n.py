# -*- coding: utf-8 -*-
"""轻量 UI 国际化：中文 / English 实时切换。"""

_lang = "zh"


def set_language(lang: str):
    global _lang
    _lang = "en" if str(lang or "").lower().startswith("en") else "zh"


def get_language() -> str:
    return _lang


def is_en() -> bool:
    return _lang == "en"


def tr(zh: str, en: str) -> str:
    return en if _lang == "en" else zh


_LANG_DISPLAY = {
    "简体中文": ("简体中文", "Simplified Chinese"),
    "繁體中文": ("繁體中文", "Traditional Chinese"),
    "English": ("English", "English"),
    "日本語": ("日本語", "Japanese"),
    "한국어": ("한국어", "Korean"),
    "Français": ("Français", "French"),
    "Deutsch": ("Deutsch", "German"),
    "Español": ("Español", "Spanish"),
    "Русский": ("Русский", "Russian"),
}


def target_label(name: str) -> str:
    pair = _LANG_DISPLAY.get(name)
    if not pair:
        return name
    return pair[1] if _lang == "en" else pair[0]


def script_label(code: str) -> str:
    mapping = {
        "zh": ("中文", "Chinese"),
        "en": ("英文", "English"),
        "ja": ("日文", "Japanese"),
        "ko": ("韩文", "Korean"),
        "ru": ("俄文", "Russian"),
        "ar": ("阿拉伯文", "Arabic"),
        "other": ("自动", "Auto"),
        "unknown": ("自动", "Auto"),
    }
    pair = mapping.get(code)
    return tr(pair[0], pair[1]) if pair else tr("自动", "Auto")


def style_mode_label(code: str) -> str:
    mapping = {
        "auto": ("自动识别语域", "Auto-detect register"),
        "academic": ("强制学术论文", "Force academic paper"),
        "technical": ("强制技术文档", "Force technical docs"),
        "daily": ("强制日常口语", "Force casual speech"),
    }
    pair = mapping.get(code, mapping["auto"])
    return tr(pair[0], pair[1])


def trigger_mode_label(code: str) -> str:
    mapping = {
        "button": ("划词后显示悬浮按钮", "Show floating button after selection"),
        "auto": ("划词后自动翻译", "Auto-translate after selection"),
    }
    pair = mapping.get(code, mapping["button"])
    return tr(pair[0], pair[1])


def font_size_label(code: str) -> str:
    mapping = {
        "small": ("小", "Small"),
        "medium": ("中", "Medium"),
        "large": ("大", "Large"),
    }
    pair = mapping.get(code, mapping["medium"])
    return tr(pair[0], pair[1])


def protocol_label(code: str) -> str:
    if code == "anthropic":
        return tr("Anthropic 兼容", "Anthropic-compatible")
    return tr("OpenAI 兼容", "OpenAI-compatible")


_PROVIDER_DISPLAY = {
    "DeepSeek": ("DeepSeek", "DeepSeek"),
    "智谱 GLM": ("智谱 GLM", "Zhipu GLM"),
    "智谱 GLM（Anthropic）": ("智谱 GLM（Anthropic）", "Zhipu GLM (Anthropic)"),
    "Anthropic Claude": ("Anthropic Claude", "Anthropic Claude"),
    "OpenAI": ("OpenAI", "OpenAI"),
    "通义千问": ("通义千问", "Qwen (DashScope)"),
    "自定义": ("自定义", "Custom"),
}


def provider_label(name: str) -> str:
    pair = _PROVIDER_DISPLAY.get(name)
    if not pair:
        return name
    return pair[1] if _lang == "en" else pair[0]


THEME_OPTIONS = [
    ("system", "跟随系统", "Follow system"),
    ("light", "浅色", "Light"),
    ("dark", "深色", "Dark"),
]

LANGUAGE_OPTIONS = [
    ("zh", "中文", "中文"),
    ("en", "English", "English"),
]


def theme_label(code: str) -> str:
    for c, zh, en in THEME_OPTIONS:
        if c == (code or "system"):
            return tr(zh, en)
    return tr("跟随系统", "Follow system")


def method_label(code: str) -> str:
    mapping = {
        "selection": ("划词", "Selection"),
        "clipboard": ("剪贴板", "Clipboard"),
        "screenshot": ("截图", "Screenshot"),
    }
    pair = mapping.get(code, mapping["selection"])
    return tr(pair[0], pair[1])


def retention_label(days) -> str:
    try:
        d = int(days)
    except Exception:
        d = 7
    if is_en():
        return "1 day" if d == 1 else f"{d} days"
    return f"{d} 天"


def save_kind_label(code: str) -> str:
    if code == "auto":
        return tr("自动保存", "Auto-saved")
    return tr("手动保存", "Manual save")
