# -*- coding: utf-8 -*-
"""翻译记录管理窗口：列表概览、折叠详情、单条/批量/按时间删除、批量导出。"""

import html
import time
from datetime import datetime
from pathlib import Path

from PyQt5.QtCore import QDate, QEvent, QPoint, QRectF, QStandardPaths, Qt, pyqtSignal
from PyQt5.QtGui import QFont, QPainter
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QShortcut,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .history import HISTORY_RETENTION_OPTIONS, normalize_retention_days, preview_text
from .history_export import HistoryExporter, HistoryExportError, export_records
from .i18n import (
    get_language,
    is_en,
    method_label,
    protocol_label,
    retention_label,
    save_kind_label,
    script_label,
    style_mode_label,
    target_label,
    tr,
)
from .selection import OwnWindows
from .theme import current_palette, menu_qss, paint_card_shadow, settings_qss

_ICON_CLOSE = "\uE8BB"
_ICON_HISTORY = "\uE81C"
_OUTER = (16, 12, 16, 18)


def _fmt_ts(ts) -> str:
    try:
        return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return "—"


def _direction_text(record: dict) -> str:
    target = target_label(record.get("target_lang") or "")
    if record.get("method") == "screenshot":
        return f"{tr('图片', 'Image')} → {target}"
    return f"{script_label(record.get('source_script') or 'unknown')} → {target}"


class _DateDeleteDialog(QDialog):
    """选择“删除该日期及之前的记录”。"""

    def __init__(self, palette, parent=None):
        super().__init__(parent)
        self._palette = palette
        self.setWindowTitle(tr("按日期删除记录", "Delete records by date"))
        self.setModal(True)
        self.setMinimumWidth(340)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(10)
        hint = QLabel(tr("删除所选日期及之前保存的全部翻译记录：", "Delete all translation records saved on or before this date:"))
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self.date_edit = QDateEdit(QDate.currentDate().addDays(-6))
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        lay.addWidget(self.date_edit)
        row = QHBoxLayout()
        row.addStretch(1)
        self.cancel_btn = QPushButton(tr("取消", "Cancel"))
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)
        self.ok_btn = QPushButton(tr("删除", "Delete"))
        self.ok_btn.setProperty("role", "danger")
        self.ok_btn.setCursor(Qt.PointingHandCursor)
        self.ok_btn.clicked.connect(self.accept)
        row.addWidget(self.cancel_btn)
        row.addWidget(self.ok_btn)
        lay.addLayout(row)
        self.setStyleSheet(settings_qss(palette))

    def chosen_date(self) -> QDate:
        return self.date_edit.date()


class HistoryWindow(QWidget):
    """独立翻译记录管理窗口（无边框圆角卡片）。"""

    changed = pyqtSignal()

    def __init__(self, store, retention_getter=None, auto_save_getter=None, parent=None):
        super().__init__(parent)
        self._store = store
        self._retention_getter = retention_getter or (lambda: 7)
        self._auto_save_getter = auto_save_getter or (lambda: False)
        self._palette = current_palette()
        self._built_lang = get_language()
        self._key = f"history_{id(self)}"
        self._drag_offset = None
        self._records = []
        self._selected_ids = set()
        self._checks = {}
        self._cards = {}
        self._exporter = None
        self._status_text = ""
        self.setWindowTitle(tr("翻译记录 - QuickGloss", "Translation history - QuickGloss"))
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._build_ui()
        self._apply_theme()
        self._fit_size(preserve_center=False)
        self.refresh()
        QShortcut(Qt.Key_Escape, self, activated=self.close)

    # ---------- 构建 ----------
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(*_OUTER)
        outer.setSpacing(0)

        card = QFrame(self)
        card.setObjectName("historyCard")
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
        badge = QLabel(_ICON_HISTORY, self._header)
        badge.setObjectName("historyBadge")
        badge.setFont(QFont("Segoe MDL2 Assets", 10))
        badge.setFixedSize(24, 24)
        badge.setAlignment(Qt.AlignCenter)
        badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(badge)
        self._title_lbl = QLabel(tr("翻译记录", "Translation history"), self._header)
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

        # 工具栏
        toolbar = QWidget(card)
        tl = QHBoxLayout(toolbar)
        tl.setContentsMargins(18, 10, 16, 6)
        tl.setSpacing(8)
        self._select_all_cb = QCheckBox(tr("全选", "Select all"), toolbar)
        self._select_all_cb.setTristate(True)
        self._select_all_cb.clicked.connect(self._on_select_all_clicked)
        tl.addWidget(self._select_all_cb)
        self._selected_lbl = QLabel(tr("已选 0 条", "0 selected"), toolbar)
        self._selected_lbl.setProperty("role", "hint")
        tl.addWidget(self._selected_lbl)
        tl.addStretch(1)
        self._delete_sel_btn = QPushButton(tr("删除所选", "Delete selected"), toolbar)
        self._delete_sel_btn.setProperty("role", "danger")
        self._delete_sel_btn.clicked.connect(self._on_delete_selected)
        self._delete_time_btn = QPushButton(tr("按时间删除", "Delete by time"), toolbar)
        self._delete_time_btn.clicked.connect(self._on_delete_by_time_menu)
        self._export_btn = QPushButton(tr("导出所选", "Export selected"), toolbar)
        self._export_btn.setProperty("role", "primary")
        self._export_btn.clicked.connect(self._on_export_menu)
        for b in (self._delete_sel_btn, self._delete_time_btn, self._export_btn):
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            tl.addWidget(b)
        root.addWidget(toolbar)

        # 记录列表
        scroll = QScrollArea(card)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._content = QWidget(scroll)
        self._content_layout = QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(18, 4, 16, 8)
        self._content_layout.setSpacing(8)
        scroll.setWidget(self._content)
        root.addWidget(scroll, 1)
        self._scroll = scroll

        # 底部状态
        footer = QWidget(card)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(18, 4, 16, 14)
        self._status_lbl = QLabel("", footer)
        self._status_lbl.setProperty("role", "hint")
        self._status_lbl.setWordWrap(True)
        self._status_lbl.setMinimumHeight(16)
        fl.addWidget(self._status_lbl, 1)
        root.addWidget(footer)

    # ---------- 尺寸 / 定位 ----------
    def _fit_size(self, preserve_center: bool = False):
        screen = self.screen() or QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        max_w = (avail.width() - 40) if avail else 690
        width = max(500, min(730 if is_en() else 700, max_w))
        old_cx = self.x() + self.width() // 2
        self.setFixedWidth(int(width))
        avail_h = avail.height() if avail else 900
        height = max(420, min(780, avail_h - 80))
        self.setFixedHeight(int(height))
        if preserve_center:
            self.move(old_cx - int(width) // 2, self.y())

    def show_centered(self, anchor=None):
        self.apply_external_appearance()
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

    # ---------- 主题 / 语言 ----------
    def _apply_theme(self):
        self._palette = current_palette()
        self.setStyleSheet(settings_qss(self._palette))
        self._title_lbl.setText(tr("翻译记录", "Translation history"))
        self._close_btn.setToolTip(tr("关闭", "Close"))
        self._export_btn.setText(tr("导出所选", "Export selected"))
        self._delete_sel_btn.setText(tr("删除所选", "Delete selected"))
        self._delete_time_btn.setText(tr("按时间删除", "Delete by time"))
        self._select_all_cb.setText(tr("全选", "Select all"))

    def apply_external_appearance(self):
        self._built_lang = get_language()
        self._status_text = ""
        self._status_lbl.setText("")
        self._apply_theme()
        self.refresh()
        if self.isVisible():
            self._fit_size(preserve_center=True)

    def _get_retention(self) -> int:
        try:
            return normalize_retention_days(self._retention_getter())
        except Exception:
            return 7

    # ---------- 数据刷新 ----------
    def refresh(self):
        self._records = self._store.list()
        valid = {str(r.get("id")) for r in self._records}
        self._selected_ids &= valid
        self._update_header_subtitle()
        self._rebuild_cards()
        self._update_toolbar()

    def _update_header_subtitle(self):
        n = len(self._records)
        days = self._get_retention()
        try:
            auto = bool(self._auto_save_getter())
        except Exception:
            auto = False
        if is_en():
            text = f"{n} record{'s' if n != 1 else ''} · keep {retention_label(days)}"
            if auto:
                text += " · auto-save on"
        else:
            text = f"共 {n} 条 · 保留 {retention_label(days)}"
            if auto:
                text += " · 自动保存已开启"
        self._sub_lbl.setText(text)

    def _clear_layout(self, lay):
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _rebuild_cards(self):
        self._checks.clear()
        self._cards.clear()
        self._clear_layout(self._content_layout)
        if not self._records:
            empty = QLabel(
                tr(
                    "暂无翻译记录。\n开启「自动保存翻译记录」，或在翻译结果窗点击保存按钮即可保存。",
                    "No translation records yet.\nTurn on “Auto-save translations”, or click the save button in a result card.",
                )
            )
            empty.setProperty("role", "hint")
            empty.setAlignment(Qt.AlignCenter)
            empty.setWordWrap(True)
            empty.setMinimumHeight(180)
            self._content_layout.addWidget(empty)
            empty.show()
            self._content_layout.addStretch(1)
        else:
            for rec in self._records:
                card = self._make_record_card(rec)
                self._content_layout.addWidget(card)
                card.show()
            self._content_layout.addStretch(1)

    def _make_record_card(self, record: dict) -> QFrame:
        rid = str(record.get("id") or "")
        card = QFrame()
        card.setObjectName("historyItem")
        card.record_id = rid
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 9, 12, 8)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(8)
        cb = QCheckBox(card)
        cb.setChecked(rid in self._selected_ids)
        cb.stateChanged.connect(lambda state, r=rid: self._on_item_check(r, state))
        self._checks[rid] = cb
        top.addWidget(cb)
        time_lbl = QLabel(_fmt_ts(record.get("created_at")), card)
        time_lbl.setProperty("role", "historyTime")
        top.addWidget(time_lbl)
        badge = QLabel(method_label(record.get("method") or "selection"), card)
        badge.setProperty("role", "badge")
        top.addWidget(badge)
        top.addStretch(1)
        del_btn = QPushButton(tr("删除", "Delete"), card)
        del_btn.setProperty("role", "dangerLink")
        del_btn.setCursor(Qt.PointingHandCursor)
        del_btn.setFocusPolicy(Qt.NoFocus)
        del_btn.clicked.connect(lambda _=False, r=record: self._confirm_delete_one(r))
        top.addWidget(del_btn)
        lay.addLayout(top)

        model = (record.get("model") or "").strip() or "—"
        meta = QLabel(f"{_direction_text(record)}  ·  {model}", card)
        meta.setProperty("role", "historyMeta")
        meta.setWordWrap(True)
        meta.setTextFormat(Qt.PlainText)
        meta.setToolTip(f"{_direction_text(record)}  ·  {model}")
        lay.addWidget(meta)

        source = record.get("source_text") or ""
        if record.get("method") == "screenshot" or not source.strip():
            source_preview = tr("无原文（截图翻译）", "No source text (screenshot translation)")
        else:
            source_preview = preview_text(source, 120)
        trans_preview = preview_text(record.get("translation") or "", 150)

        src_lbl = QLabel(
            f"<b>{tr('原文：', 'Source: ')}</b>{html.escape(source_preview)}", card
        )
        src_lbl.setProperty("role", "historyPreview")
        src_lbl.setTextFormat(Qt.RichText)
        src_lbl.setWordWrap(True)
        lay.addWidget(src_lbl)

        tr_lbl = QLabel(
            f"<b>{tr('译文：', 'Translation: ')}</b>{html.escape(trans_preview)}", card
        )
        tr_lbl.setProperty("role", "historyPreview")
        tr_lbl.setTextFormat(Qt.RichText)
        tr_lbl.setWordWrap(True)
        lay.addWidget(tr_lbl)

        detail = QLabel("", card)
        detail.setProperty("role", "hint")
        detail.setTextFormat(Qt.PlainText)
        detail.setWordWrap(True)
        detail.setVisible(False)
        src_len = len(record.get("source_text") or "")
        tr_len = len(record.get("translation") or "")
        protocol = protocol_label(record.get("protocol") or "openai")
        provider = (record.get("provider") or "").strip() or "—"
        style = style_mode_label(record.get("style_mode") or "auto")
        save_kind = save_kind_label(record.get("save_kind") or "manual")
        if is_en():
            detail_lines = [
                f"Saved via: {save_kind}   ·   Provider: {provider}   ·   Protocol: {protocol}",
                f"Context mode: {style}   ·   Characters: source {src_len} / translation {tr_len}",
            ]
        else:
            detail_lines = [
                f"保存方式：{save_kind}   ·   服务商：{provider}   ·   接口协议：{protocol}",
                f"语境模式：{style}   ·   字符数：原文 {src_len} / 译文 {tr_len}",
            ]
        detail.setText("\n".join(detail_lines))
        lay.addWidget(detail)

        toggle = QPushButton(tr("详情 ▾", "Details ▾"), card)
        toggle.setProperty("role", "link")
        toggle.setCursor(Qt.PointingHandCursor)
        toggle.setFocusPolicy(Qt.NoFocus)
        toggle.clicked.connect(lambda _=False, d=detail, b=toggle: self._toggle_detail(d, b))
        lay.addWidget(toggle, 0, Qt.AlignLeft)

        card.checkbox = cb
        card.detail_label = detail
        card.detail_btn = toggle
        card.record = dict(record)
        self._cards[rid] = card
        return card

    def _toggle_detail(self, detail: QLabel, btn: QPushButton):
        show = not detail.isVisible()
        detail.setVisible(show)
        btn.setText(tr("收起详情 ▴", "Hide details ▴") if show else tr("详情 ▾", "Details ▾"))

    # ---------- 选择 ----------
    def _on_item_check(self, rid: str, state: int):
        if state == Qt.Checked:
            self._selected_ids.add(rid)
        else:
            self._selected_ids.discard(rid)
        self._update_toolbar()

    def _on_select_all_clicked(self, checked: bool):
        n = len(self._records)
        if n == 0:
            return
        select_all = len(self._selected_ids) < n
        self._selected_ids = {str(r.get("id")) for r in self._records} if select_all else set()
        for rid, cb in self._checks.items():
            cb.blockSignals(True)
            cb.setChecked(rid in self._selected_ids)
            cb.blockSignals(False)
        self._update_toolbar()

    def _update_toolbar(self):
        n = len(self._records)
        selected = len(self._selected_ids)
        self._selected_lbl.setText(tr(f"已选 {selected} 条", f"{selected} selected"))
        self._select_all_cb.blockSignals(True)
        self._select_all_cb.setEnabled(n > 0)
        if n == 0 or selected == 0:
            self._select_all_cb.setCheckState(Qt.Unchecked)
        elif selected == n:
            self._select_all_cb.setCheckState(Qt.Checked)
        else:
            self._select_all_cb.setCheckState(Qt.PartiallyChecked)
        self._select_all_cb.blockSignals(False)
        self._delete_sel_btn.setEnabled(selected > 0)
        self._export_btn.setEnabled(selected > 0)
        self._delete_time_btn.setEnabled(n > 0)

    def selected_records(self) -> list:
        return [r for r in self._records if str(r.get("id")) in self._selected_ids]

    def _set_status(self, text: str):
        self._status_text = text or ""
        self._status_lbl.setText(self._status_text)
        self._status_lbl.setToolTip(self._status_text)

    # ---------- 删除 ----------
    def _confirm(self, title: str, text: str, ok_text: str = None) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(title)
        box.setText(text)
        ok = box.addButton(ok_text or tr("删除", "Delete"), QMessageBox.AcceptRole)
        cancel = box.addButton(tr("取消", "Cancel"), QMessageBox.RejectRole)
        box.setDefaultButton(cancel)
        box.exec_()
        return box.clickedButton() is ok

    def _confirm_delete_one(self, record: dict):
        if self._confirm(
            tr("删除翻译记录", "Delete translation record"),
            tr("确定删除这条翻译记录吗？此操作不可撤销。", "Delete this translation record? This cannot be undone."),
        ):
            self.remove_records([record.get("id")])

    def remove_records(self, ids) -> int:
        ids = [str(i) for i in (ids or []) if i]
        if not ids:
            return 0
        removed = self._store.remove(ids)
        self._selected_ids -= set(ids)
        self.refresh()
        if removed:
            self._set_status(tr(f"已删除 {removed} 条记录", f"Deleted {removed} record(s)"))
            self.changed.emit()
        return removed

    def _on_delete_selected(self):
        recs = self.selected_records()
        if not recs:
            return
        if self._confirm(
            tr("删除所选记录", "Delete selected records"),
            tr(f"确定删除所选 {len(recs)} 条翻译记录吗？此操作不可撤销。",
               f"Delete the {len(recs)} selected translation record(s)? This cannot be undone."),
        ):
            self.remove_records([r.get("id") for r in recs])

    def _on_delete_by_time_menu(self):
        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WA_TranslucentBackground, True)
        menu.setStyleSheet(menu_qss(self._palette))
        for days in HISTORY_RETENTION_OPTIONS:
            act = menu.addAction(
                tr(f"早于 {retention_label(days)}", f"Older than {retention_label(days)}")
            )
            act.triggered.connect(lambda _=False, d=days: self._on_delete_before_days(d))
        menu.addSeparator()
        act_date = menu.addAction(tr("选择日期…", "Choose date…"))
        act_date.triggered.connect(self._on_delete_before_date)
        pos = self._delete_time_btn.mapToGlobal(QPoint(0, self._delete_time_btn.height() + 2))
        menu.exec_(pos)
        menu.deleteLater()

    def _on_delete_before_days(self, days: int):
        cutoff = time.time() - int(days) * 86400.0
        count = sum(1 for r in self._records if float(r.get("created_at", 0) or 0) < cutoff)
        if count == 0:
            self._set_status(tr("没有符合条件的记录", "No matching records"))
            return
        if self._confirm(
            tr("按时间删除记录", "Delete records by time"),
            tr(f"将删除 {count} 条早于 {retention_label(days)}前的记录，此操作不可撤销。确定吗？",
               f"{count} record(s) older than {retention_label(days)} will be deleted. This cannot be undone. Continue?"),
        ):
            self.delete_before_cutoff(cutoff)

    def _on_delete_before_date(self):
        dlg = _DateDeleteDialog(self._palette, self)
        if dlg.exec_() != QDialog.Accepted:
            return
        qd = dlg.chosen_date()
        cutoff = datetime(qd.year(), qd.month(), qd.day()).timestamp() + 86400.0
        date_text = qd.toString("yyyy-MM-dd")
        count = sum(1 for r in self._records if float(r.get("created_at", 0) or 0) < cutoff)
        if count == 0:
            self._set_status(tr("没有符合条件的记录", "No matching records"))
            return
        if self._confirm(
            tr("按日期删除记录", "Delete records by date"),
            tr(f"将删除 {date_text} 及之前的 {count} 条记录，此操作不可撤销。确定吗？",
               f"{count} record(s) on or before {date_text} will be deleted. This cannot be undone. Continue?"),
        ):
            self.delete_before_cutoff(cutoff)

    def delete_before_cutoff(self, cutoff: float) -> int:
        gone = {str(r.get("id")) for r in self._records if float(r.get("created_at", 0) or 0) < cutoff}
        removed = self._store.delete_before(cutoff)
        self._selected_ids -= gone
        self.refresh()
        if removed:
            self._set_status(tr(f"已删除 {removed} 条记录", f"Deleted {removed} record(s)"))
            self.changed.emit()
        return removed

    # ---------- 导出 ----------
    def _get_exporter(self) -> HistoryExporter:
        if self._exporter is None:
            self._exporter = HistoryExporter()
        return self._exporter

    def export_selected(self, fmt: str, path) -> Path:
        recs = self.selected_records()
        if not recs:
            raise HistoryExportError("no records selected")
        out = export_records(recs, fmt, path, exporter=self._get_exporter())
        self._set_status(
            tr(f"已导出 {len(recs)} 条记录到：{out}", f"Exported {len(recs)} record(s) to: {out}")
        )
        return out

    def _on_export_menu(self):
        if not self.selected_records():
            return
        menu = QMenu(self)
        menu.setWindowFlags(menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WA_TranslucentBackground, True)
        menu.setStyleSheet(menu_qss(self._palette))
        items = [
            ("txt", tr("导出纯文本 (.txt)", "Export plain text (.txt)")),
            ("md", tr("导出 Markdown (.md)", "Export Markdown (.md)")),
            ("doc", tr("导出富文本 (.doc)", "Export rich text (.doc)")),
        ]
        chosen = {}
        for fmt, label in items:
            act = menu.addAction(label)
            act.triggered.connect(lambda _=False, f=fmt: chosen.update(fmt=f))
        pos = self._export_btn.mapToGlobal(QPoint(0, self._export_btn.height() + 2))
        menu.exec_(pos)
        menu.deleteLater()
        if chosen.get("fmt"):
            self._on_export(chosen["fmt"])

    def _default_export_path(self, fmt: str) -> str:
        base = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        if not base or not Path(base).exists():
            base = str(Path.home())
        name = f"QuickGloss-history-{datetime.now().strftime('%Y%m%d-%H%M%S')}.{fmt}"
        return str(Path(base) / name)

    def _on_export(self, fmt: str):
        recs = self.selected_records()
        if not recs:
            return
        filters = {
            "txt": tr("纯文本文件 (*.txt)", "Text files (*.txt)"),
            "md": tr("Markdown 文件 (*.md)", "Markdown files (*.md)"),
            "doc": tr("Word 文档 (*.doc)", "Word document (*.doc)"),
        }
        caption = tr("导出翻译记录", "Export translation records")
        path, _ = QFileDialog.getSaveFileName(self, caption, self._default_export_path(fmt), filters[fmt])
        if not path:
            return
        if not path.lower().endswith("." + fmt):
            path = path + "." + fmt
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.export_selected(fmt, path)
        except Exception as exc:
            self._set_status(tr(f"导出失败：{exc}", f"Export failed: {exc}"))
            QMessageBox.warning(self, caption, tr(f"导出失败：{exc}", f"Export failed: {exc}"))
        finally:
            QApplication.restoreOverrideCursor()

    # ---------- 窗口事件 ----------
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

    def _close_exporter(self):
        if self._exporter is not None:
            try:
                self._exporter.close()
            except Exception:
                pass
            self._exporter = None

    def closeEvent(self, e):
        OwnWindows.clear(self._key)
        self._close_exporter()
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
