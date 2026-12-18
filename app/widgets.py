# -*- coding: utf-8 -*-
"""自绘小控件。"""

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PyQt5.QtWidgets import QAbstractButton, QCheckBox, QComboBox


class SwitchButton(QAbstractButton):
    """现代风格的开关（替代默认 QCheckBox）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(42, 24)
        self.setFocusPolicy(Qt.NoFocus)
        self._on_color = QColor("#2563EB")
        self._off_color = QColor("#9CA3AF")

    def set_colors(self, on_color: str, off_color: str):
        self._on_color = QColor(on_color)
        self._off_color = QColor(off_color)
        self.update()

    def sizeHint(self):
        return QSize(42, 24)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        track = QRectF(1, 2, w - 2, h - 4)
        r = track.height() / 2.0
        p.setPen(Qt.NoPen)
        p.setBrush(self._on_color if self.isChecked() else self._off_color)
        p.drawRoundedRect(track, r, r)
        d = track.height() - 4
        x = track.right() - d - 2 if self.isChecked() else track.left() + 2
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, track.top() + 2, d, d))
        p.end()


class CheckBox(QCheckBox):
    """自绘复选框：全选为强调色实心 + 白色对勾，半选为描边 + 短横。"""

    def __init__(self, text="", parent=None, palette=None):
        super().__init__(text, parent)
        self._palette = dict(palette or {})
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_Hover, True)

    def set_theme_palette(self, palette: dict):
        self._palette = dict(palette or {})
        self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def sizeHint(self):
        fm = self.fontMetrics()
        gap = 7 if self.text() else 0
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        return QSize(16 + gap + text_w + 2, max(18, fm.height() + 2))

    def minimumSizeHint(self):
        return self.sizeHint()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        pal = self._palette
        accent = QColor(pal.get("accent", "#2563EB"))
        input_bg = QColor(pal.get("input_bg", "#FFFFFF"))
        input_hover = QColor(pal.get("input_hover", "#AEB9C8"))
        border = QColor(pal.get("border", "#DDE1E7"))
        text_color = QColor(pal.get("text", "#1F2328"))
        hint_color = QColor(pal.get("subtext", "#6B7280"))
        disabled = not self.isEnabled()
        state = self.checkState()
        checked = state == Qt.Checked
        partial = state == Qt.PartiallyChecked

        box = QRectF(0.5, (self.height() - 16) / 2.0 + 0.5, 15.0, 15.0)
        if disabled:
            border_color = border
            fill = input_bg
        elif checked:
            border_color = accent
            fill = accent
        elif partial:
            border_color = accent
            fill = input_bg
        else:
            border_color = accent if self._hover else input_hover
            fill = input_bg

        pen = QPen(border_color, 1.0)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(fill)
        p.drawRoundedRect(box, 4.0, 4.0)

        if checked or partial:
            mark_color = accent if disabled else (
                QColor("#FFFFFF") if checked else accent
            )
            if checked and disabled:
                mark_color = QColor(accent.red(), accent.green(), accent.blue(), 150)
            if checked:
                cx, cy = box.left(), box.top()
                path = QPainterPath()
                path.moveTo(cx + 3.6, cy + 7.9)
                path.lineTo(cx + 6.5, cy + 10.9)
                path.lineTo(cx + 11.8, cy + 5.0)
                check_pen = QPen(mark_color, 1.9)
                check_pen.setCapStyle(Qt.RoundCap)
                check_pen.setJoinStyle(Qt.RoundJoin)
                p.setPen(check_pen)
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)
            else:
                dash_pen = QPen(mark_color, 2.0)
                dash_pen.setCapStyle(Qt.RoundCap)
                p.setPen(dash_pen)
                y = box.center().y()
                p.drawLine(QPointF(box.left() + 4.0, y), QPointF(box.right() - 4.0, y))

        if self.text():
            p.setPen(hint_color if disabled else text_color)
            p.setFont(self.font())
            text_rect = QRectF(16 + 7, 0, self.width() - 23, self.height())
            p.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())
        p.end()


class ComboBox(QComboBox):
    """带自绘 chevron 箭头的下拉框（配合 QSS 隐藏系统默认箭头）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._chevron_color = QColor("#6B7280")

    def set_chevron_color(self, color: str):
        self._chevron_color = QColor(color)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        pen = QPen(self._chevron_color, 1.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        cx = self.width() - 14.0
        cy = self.height() / 2.0
        p.drawPolyline(
            QPolygonF([QPointF(cx - 4, cy - 2), QPointF(cx, cy + 2), QPointF(cx + 4, cy - 2)])
        )
        p.end()
