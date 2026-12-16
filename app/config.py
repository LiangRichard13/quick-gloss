# -*- coding: utf-8 -*-
r"""配置读写（%APPDATA%\WordTranslator\config.json）、主题检测与开机自启。"""

import json
import os
import sys
import winreg
from pathlib import Path

from .constants import DEFAULT_CONFIG, RUN_REG_NAME

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_THEME_KEY = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"

_theme_override = "system"


def set_theme_override(value: str):
    """设置外观主题覆盖：system / light / dark。"""
    global _theme_override
    v = str(value or "system").lower()
    _theme_override = v if v in ("system", "light", "dark") else "system"


def get_theme_override() -> str:
    return _theme_override


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    d = Path(base) / "WordTranslator"
    d.mkdir(parents=True, exist_ok=True)
    return d


def config_path() -> Path:
    return config_dir() / "config.json"


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    path = config_path()
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                cfg.update({k: v for k, v in data.items() if k in DEFAULT_CONFIG})
        except Exception:
            pass
    return cfg


def save_config(cfg: dict) -> None:
    path = config_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def web_assets_dir() -> Path:
    """离线前端资源目录（开发态与 PyInstaller 冻结态通用）。"""
    if getattr(sys, "frozen", False):
        base = getattr(sys, "_MEIPASS", None) or os.path.dirname(sys.executable)
        return Path(base) / "app" / "web"
    return Path(__file__).resolve().parent / "web"


def is_dark_mode() -> bool:
    if _theme_override == "dark":
        return True
    if _theme_override == "light":
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _THEME_KEY) as k:
            val, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
            return int(val) == 0
    except Exception:
        return False


def autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = sys.executable
    pythonw = Path(exe).with_name("pythonw.exe")
    interp = str(pythonw) if pythonw.exists() else exe
    main_py = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{interp}" "{main_py}"'


def set_autostart(enabled: bool) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                winreg.SetValueEx(k, RUN_REG_NAME, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, RUN_REG_NAME)
                except FileNotFoundError:
                    pass
    except Exception:
        pass


def is_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as k:
            v, _ = winreg.QueryValueEx(k, RUN_REG_NAME)
            return bool(v)
    except Exception:
        return False
