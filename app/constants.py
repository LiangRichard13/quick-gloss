# -*- coding: utf-8 -*-
"""全局常量、预设与默认配置。"""

APP_NAME = "WordTranslator"
APP_TITLE = "划词翻译"
APP_VERSION = "1.0.0"
RUN_REG_NAME = "WordTranslator"

TARGET_LANGUAGES = [
    "简体中文",
    "繁體中文",
    "English",
    "日本語",
    "한국어",
    "Français",
    "Deutsch",
    "Español",
    "Русский",
]

STYLE_MODES = [
    ("auto", "自动识别语域"),
    ("academic", "强制学术论文"),
    ("technical", "强制技术文档"),
    ("daily", "强制日常口语"),
]

API_PROTOCOLS = [
    ("openai", "OpenAI 兼容"),
    ("anthropic", "Anthropic 兼容"),
]

PROVIDER_PRESETS = {
    "DeepSeek": {"base_url": "https://api.deepseek.com", "model": "deepseek-flash", "protocol": "openai"},
    "智谱 GLM": {"base_url": "https://open.bigmodel.cn/api/paas/v4", "model": "glm-5.3-flash", "protocol": "openai"},
    "智谱 GLM（Anthropic）": {"base_url": "https://open.bigmodel.cn/api/anthropic", "model": "glm-5.3-flash", "protocol": "anthropic"},
    "Anthropic Claude": {"base_url": "https://api.anthropic.com", "model": "claude-sonnet-5", "protocol": "anthropic"},
    "OpenAI": {"base_url": "https://api.openai.com/v1", "model": "gpt-6.2-sol", "protocol": "openai"},
    "通义千问": {"base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen3.8-flash", "protocol": "openai"},
    "自定义": {"base_url": "", "model": "", "protocol": ""},
}

TRIGGER_MODES = [
    ("button", "划词后显示悬浮按钮"),
    ("auto", "划词后自动翻译"),
]

FONT_SIZE_CHOICES = [("small", "小"), ("medium", "中"), ("large", "大")]
FONT_PX = {"small": 13, "medium": 15, "large": 17}

# 长文自动分段翻译的每段最大字符数
TEXT_CHUNK_CHARS = 1800

DEFAULT_CONFIG = {
    "provider": "DeepSeek",
    "api_protocol": "openai",
    "theme": "system",
    "ui_language": "zh",
    "base_url": "https://api.deepseek.com",
    "api_key": "",
    "model": "deepseek-flash",
    "vlm_model": "",
    "screenshot_hotkey": "Ctrl+Alt+S",
    "clipboard_hotkey": "Ctrl+Alt+V",
    "target_lang": "简体中文",
    "style_mode": "auto",
    "extra_prompt": "",
    "trigger_mode": "button",
    "hotkey": "Ctrl+Alt+T",
    "min_chars": 2,
    "delay_ms": 300,
    "max_chars": 5000,
    "font_size": "medium",
    "float_size": 38,
    "float_offset_x": 14,
    "float_offset_y": 16,
    "autostart": False,
    "history_auto_save": False,
    "history_retention_days": 7,
}

# 语言 -> 文字脚本代码（用于本地方向判断）
LANG_SCRIPT = {
    "简体中文": "zh",
    "繁體中文": "zh",
    "中文": "zh",
    "English": "en",
    "日本語": "ja",
    "한국어": "ko",
    "Русский": "ru",
}

SCRIPT_LABELS = {
    "zh": "中文",
    "en": "英文",
    "ja": "日文",
    "ko": "韩文",
    "ru": "俄文",
    "ar": "阿拉伯文",
    "other": "自动",
    "unknown": "自动",
}
