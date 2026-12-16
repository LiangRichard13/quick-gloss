# -*- coding: utf-8 -*-
"""划词后浮现在光标旁的小圆钮（不抢焦点，不激活窗口）。"""

import ctypes

from PyQt5.QtCore import QPoint, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen
from PyQt5.QtWidgets import QApplication, QWidget

from .debug_log import dlog
from .selection import OwnWindows


class FloatingButton(QWidget):
    clicked = pyqtSignal()

    DEFAULT_SIZE = 38
    KEY = "floating_button"

    def __init__(self, parent=None, size: int = 38, offset_x: int = 14, offset_y: int = 16):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._offset_x = int(offset_x)
        self._offset_y = int(offset_y)
        self._size = max(24, min(96, int(size)))
        self.setFixedSize(self._size, self._size)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setToolTip("点击翻译选中文本")
        self._anchor = (0, 0)
        self._hover = False
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    def anchor(self):
        return self._anchor

    def configure(self, size=None, offset_x=None, offset_y=None):
        """更新悬浮按钮的尺寸与相对鼠标的偏移（正数在右/下，负数在左/上）。"""
        if size is not None:
            self._size = max(24, min(96, int(size)))
            self.setFixedSize(self._size, self._size)
        if offset_x is not None:
            self._offset_x = int(offset_x)
        if offset_y is not None:
            self._offset_y = int(offset_y)
        if self.isVisible():
            self._sync_rect()
        self.update()

    def show_at(self, x: int, y: int, anchor=None):
        self._anchor = tuple(anchor) if anchor else (int(x), int(y))
        screen = QApplication.screenAt(QPoint(int(x), int(y))) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        w, h = self.width(), self.height()
        ox, oy = self._offset_x, self._offset_y
        bx = int(x) + ox if ox >= 0 else int(x) - w + ox
        by = int(y) + oy if oy >= 0 else int(y) - h + oy
        # 靠近右/下边缘时按原间距镜像到另一侧，避免越界
        if ox >= 0 and bx + w > geo.right() - 4:
            bx = int(x) - w - ox
        if oy >= 0 and by + h > geo.bottom() - 4:
            by = int(y) - h - oy
        bx = max(geo.left() + 2, min(bx, geo.right() - w - 2))
        by = max(geo.top() + 2, min(by, geo.bottom() - h - 2))
        dlog('floating show_at', bx, by, 'anchor', self._anchor)
        self.move(bx, by)
        self.show()
        self.raise_()
        self._sync_rect()
        self._hide_timer.start(9000)

    # ---------- 事件 ----------
    def showEvent(self, e):
        super().showEvent(e)
        self._apply_noactivate()
        self._sync_rect()

    def hideEvent(self, e):
        self._hide_timer.stop()
        OwnWindows.clear(self.KEY)
        super().hideEvent(e)

    def moveEvent(self, e):
        super().moveEvent(e)
        self._sync_rect()

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            e.accept()
        else:
            e.ignore()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.pos()):
            dlog('floating clicked')
            self._hide_timer.stop()
            self.hide()
            self.clicked.emit()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)

    # ---------- 内部 ----------
    def _sync_rect(self):
        g = self.frameGeometry()
        OwnWindows.set_rect(self.KEY, (g.x(), g.y(), g.width(), g.height()))

    def _apply_noactivate(self):
        """补充 Win32 扩展样式，确保点击按钮时不抢前台焦点。"""
        try:
            hwnd = int(self.winId())
            GWL_EXSTYLE = -20
            WS_EX_NOACTIVATE = 0x08000000
            WS_EX_TOOLWINDOW = 0x00000080
            ex = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)
        except Exception:
            pass

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        s = float(self.width())
        k = s / 38.0
        inset = 3.5 * k
        r = QRectF(inset, inset, s - 2 * inset, s - 2 * inset)
        # 柔和投影
        p.setPen(Qt.NoPen)
        for i, alpha in ((2.5 * k, 12), (1.6 * k, 24), (0.8 * k, 40)):
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawEllipse(r.adjusted(-i, -i + 1.2 * k, i, i + 1.2 * k))
        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        if self._hover:
            grad.setColorAt(0, QColor("#60A5FA"))
            grad.setColorAt(1, QColor("#3B82F6"))
        else:
            grad.setColorAt(0, QColor("#4F8FF7"))
            grad.setColorAt(1, QColor("#2563EB"))
        p.setBrush(QBrush(grad))
        p.setPen(Qt.NoPen)
        p.drawEllipse(r)
        p.setPen(QPen(QColor(255, 255, 255, 60), max(1.0, k)))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(r.adjusted(0.5 * k, 0.5 * k, -0.5 * k, -0.5 * k))
        p.setPen(QColor("#FFFFFF"))
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(max(9, int(round(s * 0.37))))
        f.setBold(True)
        p.setFont(f)
        p.drawText(self.rect(), Qt.AlignCenter, "译")
        p.end()
