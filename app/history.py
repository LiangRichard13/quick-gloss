# -*- coding: utf-8 -*-
"""翻译记录：本地 JSON 存储（translation 保存 Markdown 源）、保留期清理线程与预览辅助。"""

import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

from .config import config_dir
from .debug_log import dlog

HISTORY_VERSION = 1
DEFAULT_RETENTION_DAYS = 7
HISTORY_RETENTION_OPTIONS = [1, 3, 7, 14, 30]
HISTORY_CLEANUP_INTERVAL = 1800  # 30 分钟检查一次；启动时也会立即检查


def normalize_retention_days(value) -> int:
    try:
        days = int(value)
    except Exception:
        return DEFAULT_RETENTION_DAYS
    return days if days in HISTORY_RETENTION_OPTIONS else DEFAULT_RETENTION_DAYS


def history_path() -> Path:
    return config_dir() / "history.json"


def build_record(
    *,
    source_text: str = "",
    translation: str = "",
    source_script: str = "unknown",
    target_lang: str = "",
    model: str = "",
    provider: str = "",
    protocol: str = "openai",
    method: str = "selection",
    save_kind: str = "manual",
    style_mode: str = "auto",
    created_at: float = None,
    record_id: str = None,
) -> dict:
    return {
        "id": record_id or uuid.uuid4().hex,
        "created_at": float(time.time() if created_at is None else created_at),
        "source_text": source_text or "",
        "translation": translation or "",
        "source_script": source_script or "unknown",
        "target_lang": target_lang or "",
        "model": model or "",
        "provider": provider or "",
        "protocol": protocol or "openai",
        "method": method if method in ("selection", "clipboard", "screenshot") else "selection",
        "save_kind": save_kind if save_kind in ("auto", "manual") else "manual",
        "style_mode": style_mode or "auto",
    }


def _clean_record(raw) -> dict:
    """校验/补全从磁盘读到的记录，兼容旧字段缺失。"""
    if not isinstance(raw, dict):
        return {}
    try:
        created_at = float(raw.get("created_at", 0) or 0)
    except Exception:
        created_at = 0.0
    record = dict(raw)
    record["id"] = str(raw.get("id") or uuid.uuid4().hex)
    record["created_at"] = created_at
    record["source_text"] = str(raw.get("source_text") or "")
    record["translation"] = str(raw.get("translation") or "")
    record["source_script"] = str(raw.get("source_script") or "unknown")
    record["target_lang"] = str(raw.get("target_lang") or "")
    record["model"] = str(raw.get("model") or "")
    record["provider"] = str(raw.get("provider") or "")
    record["protocol"] = str(raw.get("protocol") or "openai")
    method = str(raw.get("method") or "selection")
    record["method"] = method if method in ("selection", "clipboard", "screenshot") else "selection"
    save_kind = str(raw.get("save_kind") or "manual")
    record["save_kind"] = save_kind if save_kind in ("auto", "manual") else "manual"
    record["style_mode"] = str(raw.get("style_mode") or "auto")
    return record


def _record_ts(record: dict) -> float:
    try:
        return float(record.get("created_at", 0) or 0)
    except Exception:
        return 0.0


class HistoryStore:
    """线程安全的翻译记录存储；所有写操作使用临时文件 + os.replace 原子替换。"""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else history_path()
        self._lock = threading.RLock()

    # ---------- 读写 ----------
    def _load_unlocked(self) -> list:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception as exc:
            dlog("history load failed", repr(exc))
            return []
        if isinstance(data, list):
            raw_records = data
        elif isinstance(data, dict) and isinstance(data.get("records"), list):
            raw_records = data["records"]
        else:
            return []
        records = []
        for item in raw_records:
            rec = _clean_record(item)
            if rec:
                records.append(rec)
        records.sort(key=_record_ts, reverse=True)
        return records

    def _save_unlocked(self, records: list) -> bool:
        records = sorted(records, key=_record_ts, reverse=True)
        payload = {"version": HISTORY_VERSION, "records": records}
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
            return True
        except Exception as exc:
            dlog("history save failed", repr(exc))
            return False

    # ---------- 查询 ----------
    def list(self) -> list:
        with self._lock:
            return [dict(r) for r in self._load_unlocked()]

    def count(self) -> int:
        with self._lock:
            return len(self._load_unlocked())

    def get(self, record_id: str):
        with self._lock:
            for rec in self._load_unlocked():
                if rec.get("id") == record_id:
                    return dict(rec)
        return None

    def total_chars(self) -> int:
        with self._lock:
            return sum(len(r.get("translation") or "") for r in self._load_unlocked())

    # ---------- 写入 / 删除 ----------
    def add(self, record: dict) -> bool:
        rec = _clean_record(record)
        if not rec or not (rec.get("translation") or "").strip():
            return False
        with self._lock:
            records = self._load_unlocked()
            records.append(rec)
            return self._save_unlocked(records)

    def remove(self, record_ids) -> int:
        ids = {str(i) for i in (record_ids or [])}
        if not ids:
            return 0
        with self._lock:
            records = self._load_unlocked()
            kept = [r for r in records if str(r.get("id")) not in ids]
            removed = len(records) - len(kept)
            if removed:
                self._save_unlocked(kept)
            return removed

    def delete_before(self, cutoff: float) -> int:
        try:
            cutoff = float(cutoff)
        except Exception:
            return 0
        with self._lock:
            records = self._load_unlocked()
            kept = [r for r in records if _record_ts(r) >= cutoff]
            removed = len(records) - len(kept)
            if removed:
                self._save_unlocked(kept)
            return removed

    def cleanup(self, retention_days, now: float = None) -> int:
        days = normalize_retention_days(retention_days)
        now_ts = float(time.time() if now is None else now)
        return self.delete_before(now_ts - days * 86400.0)


class HistoryJanitor(threading.Thread):
    """后台保留期清理线程：启动立即检查一次，之后定时/按需清理，不阻塞 UI 与翻译。"""

    def __init__(self, store: HistoryStore, retention_days=DEFAULT_RETENTION_DAYS,
                 interval: float = HISTORY_CLEANUP_INTERVAL, on_change=None):
        super().__init__(name="QuickGlossHistoryJanitor", daemon=True)
        self._store = store
        self._interval = max(0.05, float(interval))
        self._on_change = on_change
        self._retention_lock = threading.Lock()
        self._retention_days = normalize_retention_days(retention_days)
        self._wake = threading.Event()
        self._stop_event = threading.Event()

    def set_retention(self, days) -> None:
        with self._retention_lock:
            self._retention_days = normalize_retention_days(days)
        self.kick()

    def get_retention(self) -> int:
        with self._retention_lock:
            return self._retention_days

    def kick(self) -> None:
        self._wake.set()

    def stop(self) -> None:
        self._stop_event.set()
        self._wake.set()

    def run(self) -> None:
        self._run_cleanup()
        while not self._stop_event.is_set():
            self._wake.wait(self._interval)
            if self._stop_event.is_set():
                break
            self._wake.clear()
            self._run_cleanup()

    def _run_cleanup(self) -> None:
        if self._stop_event.is_set():
            return
        days = self.get_retention()
        try:
            removed = self._store.cleanup(days)
        except Exception as exc:
            dlog("history cleanup error", repr(exc))
            removed = 0
        if removed:
            dlog("history cleanup removed", removed)
            cb = self._on_change
            if cb is not None:
                try:
                    cb(removed)
                except Exception:
                    pass


_MD_LINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_MD_HEADING_RE = re.compile(r"(?m)^\s{0,3}#{1,6}\s*")
_MD_QUOTE_RE = re.compile(r"(?m)^\s{0,3}>\s?")
_MD_LIST_RE = re.compile(r"(?m)^\s{0,3}(?:[-*+]|\d+\.)\s+")
_MD_RULE_RE = re.compile(r"(?m)^\s{0,3}(?:[-*_]\s*){3,}$")
_MD_FENCE_RE = re.compile(r"```[^\n]*\n?")
_MD_INLINE_RE = re.compile(r"(\*\*|__|~~|`|\*(?=\S)|(?<=\S)\*|_(?=\S)|(?<=\S)_)")


def preview_text(markdown: str, limit: int = 160) -> str:
    """把 Markdown 译文转成单行纯文本概览并截断（仅用于列表预览）。"""
    text = markdown or ""
    text = _MD_LINK_RE.sub(lambda m: m.group(1), text)
    text = _MD_FENCE_RE.sub("", text)
    text = _MD_RULE_RE.sub(" ", text)
    text = _MD_HEADING_RE.sub("", text)
    text = _MD_QUOTE_RE.sub("", text)
    text = _MD_LIST_RE.sub("", text)
    text = _MD_INLINE_RE.sub("", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rstrip() + "…"
    return text
