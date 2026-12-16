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

PROVIDER_PRESETS = {
    "DeepSeek": {"base_url": "https://api.deepseek.com", "model": "deepseek-chat"},
    "智谱 GLM": {"base_url": "https://open.bigmodel.cn/api/paas/v4", "model": "glm-4-flash"},
    "OpenAI": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    "通义千问": {"base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1", "model": "qwen-plus"},
    "自定义": {"base_url": "", "model": ""},
}

TRIGGER_MODES = [
    ("button", "划词后显示悬浮按钮"),
    ("auto", "划词后自动翻译"),
]

FONT_SIZE_CHOICES = [("small", "小"), ("medium", "中"), ("large", "大")]
FONT_PX = {"small": 13, "medium": 15, "large": 17}

DEFAULT_CONFIG = {
    "provider": "DeepSeek",
    "base_url": "https://api.deepseek.com",
    "api_key": "",
    "model": "deepseek-chat",
    "target_lang": "简体中文",
    "style_mode": "auto",
    "extra_prompt": "",
    "trigger_mode": "button",
    "hotkey": "Ctrl+Alt+T",
    "min_chars": 2,
    "delay_ms": 300,
    "max_chars": 5000,
    "font_size": "medium",
    "autostart": False,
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
