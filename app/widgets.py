# -*- coding: utf-8 -*-
"""自绘小控件。"""

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt5.QtWidgets import QAbstractButton, QComboBox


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
