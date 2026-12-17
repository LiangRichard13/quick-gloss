# -*- coding: utf-8 -*-
"""翻译历史存储（%APPDATA%/WordTranslator/history.json，最多保留 50 条）。"""

import json
import time

from .config import config_dir

MAX_ENTRIES = 50


def history_path():
    return config_dir() / "history.json"


def load_history() -> list:
    path = history_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [e for e in data if isinstance(e, dict) and e.get("translation")]
    except Exception:
        pass
    return []


def save_history(entries: list):
    try:
        path = history_path()
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(entries[:MAX_ENTRIES], ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except Exception:
        pass


def add_entry(kind: str, source: str, translation: str, header: str = ""):
    if not (translation or "").strip():
        return
    entries = load_history()
    entries.insert(0, {
        "time": time.time(),
        "kind": kind or "text",
        "source": source or "",
        "translation": translation,
        "header": header or "",
    })
    save_history(entries)


def clear_history():
    save_history([])
