# -*- coding: utf-8 -*-
"""全屏框选截图：冻结虚拟桌面画面 + 变暗遮罩 + 鼠标框选，输出 PNG 用于 VLM 翻译。"""

import base64

from PyQt5.QtCore import QBuffer, QIODevice, QPoint, QRect, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QApplication, QWidget

from .debug_log import dlog
from .i18n import tr
from .selection import OwnWindows
from .theme import current_palette


def _virtual_geometry() -> QRect:
    rect = QRect()
    for scr in QApplication.screens():
        rect = rect.united(scr.geometry())
    return rect


class ScreenshotOverlay(QWidget):
    """跨显示器全屏截图选区覆盖层。

    finished(QImage | None, QRect): 选区完成时发出裁剪后的图像与全局坐标选区；
    取消时发出 (None, QRect())。
    """

    finished = pyqtSignal(object, object)
    KEY = "screenshot_overlay"

    def __init__(self, parent=None):
        super().__init__(
            parent,
            Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.NoDropShadowWindowHint,
        )
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self._palette = current_palette()
        self._vgeo = _virtual_geometry()
        self._grabs = []  # [(screen_geometry_logical, QPixmap)]
        self._sel_start = None
        self._sel_now = None
        self._done = False
        self.setGeometry(self._vgeo)
        self._capture_desktop()

    # ---------- 截屏 ----------
    def _capture_desktop(self):
        for scr in QApplication.screens():
            try:
                pix = scr.grabWindow(0)
                if not pix.isNull():
                    pix.setDevicePixelRatio(scr.devicePixelRatio())
                    self._grabs.append((QRect(scr.geometry()), pix))
            except Exception as exc:
                dlog("screen grab failed", repr(exc))

    # ---------- 生命周期 ----------
    def start(self):
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        try:
            import ctypes

            hwnd = int(self.winId())
            u = ctypes.windll.user32
            u.keybd_event(0x12, 0, 0, 0)
            u.keybd_event(0x12, 0, 2, 0)
            u.SetForegroundWindow(hwnd)
            u.SetFocus(hwnd)
        except Exception:
            pass
        self.raise_()
        self._sync_rect()

    def _finish(self, image=None, rect=None):
        if self._done:
            return
        self._done = True
        OwnWindows.clear(self.KEY)
        self.hide()
        try:
            self.releaseMouse()
        except Exception:
            pass
        try:
            self.releaseKeyboard()
        except Exception:
            pass
        self.close()
        if image is None:
            self.finished.emit(None, QRect())
        else:
            self.finished.emit(image, QRect(rect))

    def _cancel(self):
        self._finish(None, QRect())

    # ---------- 几何与登记 ----------
    def _sync_rect(self):
        g = self.frameGeometry()
        OwnWindows.set_rect(self.KEY, (g.x(), g.y(), g.width(), g.height()))

    def _selection_local(self) -> QRect:
        if self._sel_start is None or self._sel_now is None:
            return QRect()
        return QRect(self._sel_start, self._sel_now).normalized()

    # ---------- 事件 ----------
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
        OwnWindows.clear(self.KEY)
        super().hideEvent(e)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_Q):
            self._cancel()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._sel_start = e.pos()
            self._sel_now = e.pos()
            self.update()
        elif e.button() == Qt.RightButton:
            self._cancel()

    def mouseMoveEvent(self, e):
        if self._sel_start is not None:
            self._sel_now = e.pos()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self._sel_start is not None:
            self._sel_now = e.pos()
            sel = self._selection_local()
            if sel.width() >= 6 and sel.height() >= 6:
                image, global_rect = self._crop_selection(sel)
                self._finish(image, global_rect)
            else:
                # 点一下或选区过小：保持覆盖层，重新框选
                self._sel_start = None
                self._sel_now = None
                self.update()
        elif e.button() == Qt.RightButton:
            self._cancel()

    # ---------- 绘制 ----------
    def _draw_screens(self, painter: QPainter):
        tl = self._vgeo.topLeft()
        for sgeom, pix in self._grabs:
            target = QRect(sgeom.topLeft() - tl, sgeom.size())
            painter.drawPixmap(target, pix)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        self._draw_screens(p)
        p.fillRect(self.rect(), QColor(0, 0, 0, 120))
        sel = self._selection_local()
        if not sel.isNull() and sel.width() > 0 and sel.height() > 0:
            p.save()
            p.setClipRect(sel)
            self._draw_screens(p)
            p.restore()
            p.setPen(QPen(QColor(self._palette.get("accent", "#3B82F6")), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(sel.adjusted(1, 1, -1, -1))
            label = f"{sel.width()} × {sel.height()}"
            f = QFont("Microsoft YaHei UI")
            f.setPixelSize(12)
            p.setFont(f)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(label) + 14
            th = fm.height() + 8
            lx = max(4, min(sel.left(), self.width() - tw - 4))
            ly = sel.top() - th - 6
            if ly < 4:
                ly = min(self.height() - th - 4, sel.bottom() + 6)
            badge = QRect(int(lx), int(ly), int(tw), int(th))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 170))
            p.drawRoundedRect(QRectF(badge), 6, 6)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(badge, Qt.AlignCenter, label)
        else:
            hint = tr("拖动框选要翻译的文字   ·   Esc / 右键取消", "Drag to select text to translate   ·   Esc / right-click to cancel")
            f = QFont("Microsoft YaHei UI")
            f.setPixelSize(14)
            f.setBold(True)
            p.setFont(f)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(hint) + 32
            th = fm.height() + 16
            box = QRect(int((self.width() - tw) // 2), 28, int(tw), int(th))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 178))
            p.drawRoundedRect(QRectF(box), 9, 9)
            p.setPen(QColor("#FFFFFF"))
            p.drawText(box, Qt.AlignCenter, hint)
        p.end()

    # ---------- 裁剪 ----------
    def _crop_selection(self, sel_local: QRect):
        """从各屏幕原始截图中裁剪并合成选区，返回 (QImage, 全局坐标选区 QRect)。"""
        global_rect = QRect(sel_local)
        global_rect.translate(self._vgeo.topLeft())
        scale = 1.0
        for _sgeom, pix in self._grabs:
            dpr = pix.devicePixelRatio() or 1.0
            if dpr > scale:
                scale = dpr
        if scale <= 0:
            scale = 1.0
        out_w = max(1, int(round(global_rect.width() * scale)))
        out_h = max(1, int(round(global_rect.height() * scale)))
        canvas = QImage(out_w, out_h, QImage.Format_ARGB32)
        canvas.fill(Qt.transparent)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        for sgeom, pix in self._grabs:
            inter = sgeom.intersected(global_rect)
            if inter.isEmpty():
                continue
            dpr = pix.devicePixelRatio() or 1.0
            sx = (inter.left() - sgeom.left()) * dpr
            sy = (inter.top() - sgeom.top()) * dpr
            sw = inter.width() * dpr
            sh = inter.height() * dpr
            src = QRect(
                int(round(sx)),
                int(round(sy)),
                max(1, int(round(sw))),
                max(1, int(round(sh))),
            )
            part = pix.copy(src)
            part.setDevicePixelRatio(1.0)
            dx = (inter.left() - global_rect.left()) * scale
            dy = (inter.top() - global_rect.top()) * scale
            dw = inter.width() * scale
            dh = inter.height() * scale
            painter.drawPixmap(QRectF(dx, dy, dw, dh), part, QRectF(part.rect()))
        painter.end()
        return canvas, global_rect


def image_to_png_base64(image: QImage, max_long_edge: int = 2000) -> str:
    """把选区图像编码为 PNG base64；长边超过 max_long_edge 时等比缩小。"""
    img = image
    if max(img.width(), img.height()) > max_long_edge:
        img = img.scaled(max_long_edge, max_long_edge, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    data = bytes(buf.data())
    buf.close()
    return base64.b64encode(data).decode("ascii")
