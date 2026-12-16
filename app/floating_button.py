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

    SIZE = 38
    KEY = "floating_button"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(self.SIZE, self.SIZE)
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

    def show_at(self, x: int, y: int, anchor=None):
        self._anchor = tuple(anchor) if anchor else (int(x), int(y))
        screen = QApplication.screenAt(QPoint(int(x), int(y))) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        bx = int(x) + 14
        by = int(y) + 16
        if bx + self.width() > geo.right() - 4:
            bx = int(x) - self.width() - 10
        if by + self.height() > geo.bottom() - 4:
            by = int(y) - self.height() - 10
        bx = max(geo.left() + 2, min(bx, geo.right() - self.width() - 2))
        by = max(geo.top() + 2, min(by, geo.bottom() - self.height() - 2))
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
        r = QRectF(3.5, 3.5, self.width() - 7, self.height() - 7)
        # 柔和投影
        p.setPen(Qt.NoPen)
        for i, alpha in ((2.5, 12), (1.6, 24), (0.8, 40)):
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawEllipse(r.adjusted(-i, -i + 1.2, i, i + 1.2))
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
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(r.adjusted(0.5, 0.5, -0.5, -0.5))
        p.setPen(QColor("#FFFFFF"))
        f = QFont("Microsoft YaHei UI")
        f.setPixelSize(14)
        f.setBold(True)
        p.setFont(f)
        p.drawText(self.rect(), Qt.AlignCenter, "译")
        p.end()
