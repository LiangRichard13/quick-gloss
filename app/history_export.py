# -*- coding: utf-8 -*-
"""翻译记录导出：TXT / Markdown / .doc（自包含富文本 HTML，单文件拼接多条记录）。"""

import html
import json
import time
from datetime import datetime
from pathlib import Path

from PyQt5.QtCore import QEventLoop, Qt, QTimer, QUrl
from PyQt5.QtWebEngineWidgets import QWebEnginePage, QWebEngineView

from .config import web_assets_dir
from .i18n import method_label, script_label, target_label, tr

EXPORT_FORMATS = ("txt", "md", "doc")
_PLAIN_SEPARATOR = "-" * 44


class HistoryExportError(Exception):
    pass


def format_record_header(record: dict) -> str:
    """导出文件每条记录的元信息标题（按当前 UI 语言本地化）。"""
    try:
        ts = datetime.fromtimestamp(float(record.get("created_at", 0)))
    except Exception:
        ts = datetime.fromtimestamp(0)
    time_text = ts.strftime("%Y-%m-%d %H:%M")
    method = record.get("method") or "selection"
    target = target_label(record.get("target_lang") or "")
    model = (record.get("model") or "").strip() or "—"
    if method == "screenshot":
        direction = f"{tr('图片', 'Image')} → {target}"
    else:
        source = script_label(record.get("source_script") or "unknown")
        direction = f"{source} → {target}"
    return f"{time_text} · {method_label(method)} · {direction} · {model}"


def sorted_records(records) -> list:
    return sorted(list(records or []), key=lambda r: float(r.get("created_at", 0) or 0))


def _wait_until(cond, timeout: float = 10.0) -> bool:
    if cond():
        return True
    loop = QEventLoop()
    timer = QTimer()
    timer.setInterval(20)

    def check():
        if cond():
            loop.quit()

    timer.timeout.connect(check)
    timer.start()
    QTimer.singleShot(int(timeout * 1000), loop.quit)
    loop.exec_()
    timer.stop()
    return bool(cond())


class HistoryExporter:
    """离屏加载本地 result.html，复用 marked/KaTeX 渲染纯文本与内联样式富文本。"""

    def __init__(self, parent=None):
        self._parent = parent
        self._view = None
        self._page = None

    def _ensure_page(self):
        if self._view is not None:
            return
        view = QWebEngineView(self._parent) if self._parent is not None else QWebEngineView()
        view.setAttribute(Qt.WA_DontShowOnScreen, True)
        view.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        view.resize(480, 640)
        page = QWebEnginePage(view)
        view.setPage(page)
        loaded = {"done": False, "ok": False}
        page.loadFinished.connect(lambda ok: loaded.update(done=True, ok=bool(ok)))
        page.load(QUrl.fromLocalFile(str(web_assets_dir() / "result.html")))
        view.show()
        if not _wait_until(lambda: loaded["done"], 12.0):
            view.close()
            view.deleteLater()
            raise HistoryExportError("result page load timeout")
        if not loaded["ok"]:
            view.close()
            view.deleteLater()
            raise HistoryExportError("result page load failed")
        self._view = view
        self._page = page

    def _run_js(self, code: str, timeout: float = 8.0):
        self._ensure_page()
        box = {"done": False, "value": None}

        def cb(value):
            box["value"] = value
            box["done"] = True

        self._page.runJavaScript(code, cb)
        if not _wait_until(lambda: box["done"], timeout):
            raise HistoryExportError("export script timeout")
        return box["value"]

    def plain_texts(self, markdown_list) -> list:
        out = []
        for md in markdown_list:
            value = self._run_js(
                "window.getPlainText ? window.getPlainText(%s) : ''" % json.dumps(md or "")
            )
            out.append(value if isinstance(value, str) else (md or ""))
        return out

    def rich_htmls(self, markdown_list) -> list:
        out = []
        for md in markdown_list:
            value = self._run_js(
                "window.buildRichExportHtml ? window.buildRichExportHtml(%s) : ''" % json.dumps(md or "")
            )
            if not isinstance(value, str) or not value:
                raise HistoryExportError("rich export render failed")
            out.append(value)
        return out

    def close(self):
        view = self._view
        self._view = None
        self._page = None
        if view is not None:
            try:
                view.close()
                view.deleteLater()
            except Exception:
                pass


def _escape(text: str) -> str:
    return html.escape(text or "", quote=True)


def build_markdown_export(records) -> str:
    blocks = []
    for rec in sorted_records(records):
        body = (rec.get("translation") or "").strip()
        blocks.append(f"## {format_record_header(rec)}\n\n{body}".rstrip())
    return "\n\n---\n\n".join(blocks).rstrip() + ("\n" if blocks else "")


def build_plain_export(records, exporter: HistoryExporter) -> str:
    ordered = sorted_records(records)
    plain_list = exporter.plain_texts([rec.get("translation") or "" for rec in ordered])
    blocks = []
    for rec, plain in zip(ordered, plain_list):
        header = f"[{format_record_header(rec)}]"
        body = (plain or "").strip()
        blocks.append(f"{header}\n{body}".rstrip())
    return ("\n\n" + _PLAIN_SEPARATOR + "\n\n").join(blocks).rstrip() + ("\n" if blocks else "")


def build_doc_export(records, exporter: HistoryExporter) -> str:
    ordered = sorted_records(records)
    rich_list = exporter.rich_htmls([rec.get("translation") or "" for rec in ordered])
    blocks = []
    for rec, body in zip(ordered, rich_list):
        header = _escape(format_record_header(rec))
        blocks.append(
            '<div style="margin:0 0 18px 0;">'
            f'<div style="font:600 12px/1.5 \'Segoe UI\',\'Microsoft YaHei UI\',\'Microsoft YaHei\',sans-serif;'
            f'color:#6b7280;border-bottom:1px solid #e5e7eb;padding-bottom:6px;margin-bottom:12px;">{header}</div>'
            '<div style="font-family:\'Segoe UI\',\'Microsoft YaHei UI\',\'Microsoft YaHei\',sans-serif;'
            f'font-size:15px;line-height:1.68;color:#1f2328;">{body}</div>'
            "</div>"
        )
    sep = '<hr style="border:none;border-top:1px solid #d0d7de;margin:22px 0;">'
    content = sep.join(blocks)
    return (
        "<!DOCTYPE html>\n"
        '<html xmlns:o="urn:schemas-microsoft-com:office:office" '
        'xmlns:w="urn:schemas-microsoft-com:office:word">\n'
        '<head><meta charset="utf-8"><title>QuickGloss Translation History</title></head>\n'
        '<body style="margin:24px auto;max-width:780px;padding:0 24px;background:#ffffff;color:#1f2328;">\n'
        f"{content}\n"
        "</body></html>\n"
    )


def export_records(records, fmt: str, path, exporter: HistoryExporter = None) -> Path:
    """把多条记录按时间升序拼接导出为一份文件；fmt ∈ txt/md/doc。"""
    fmt = str(fmt or "").lower().lstrip(".")
    if fmt not in EXPORT_FORMATS:
        raise HistoryExportError(f"unsupported format: {fmt}")
    records = sorted_records(records)
    if not records:
        raise HistoryExportError("no records selected")
    out_path = Path(path)
    own_exporter = None
    exp = exporter
    try:
        if fmt == "md":
            text = build_markdown_export(records)
            _write_text(out_path, text, "utf-8")
        elif fmt == "txt":
            if exp is None:
                own_exporter = HistoryExporter()
                exp = own_exporter
            text = build_plain_export(records, exp)
            _write_text(out_path, text, "utf-8-sig")
        else:  # doc
            if exp is None:
                own_exporter = HistoryExporter()
                exp = own_exporter
            text = build_doc_export(records, exp)
            _write_text(out_path, text, "utf-8")
    finally:
        if own_exporter is not None:
            own_exporter.close()
    return out_path


def _write_text(path: Path, text: str, encoding: str) -> None:
    with open(path, "w", encoding=encoding, newline="\n") as f:
        f.write(text)
