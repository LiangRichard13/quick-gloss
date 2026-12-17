# -*- coding: utf-8 -*-
"""QuickGloss 品牌标志绘制：蓝紫渐变 + 白色 Q + 右上角光泽星芒。"""

import math

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen


def logo_path(rect: QRectF, circle: bool) -> QPainterPath:
    path = QPainterPath()
    if circle:
        path.addEllipse(rect)
    else:
        radius = rect.width() * 0.24
        path.addRoundedRect(rect, radius, radius)
    return path


def draw_quickgloss_logo(
    painter: QPainter,
    rect: QRectF,
    *,
    circle: bool = False,
    hover: bool = False,
    sparkle_scale: float = 1.0,
):
    """在 painter 上绘制 QuickGloss 品牌图形（圆角方形图标或圆形悬浮按钮）。"""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    w = rect.width()
    h = rect.height()
    s = min(w, h)
    path = logo_path(rect, circle)

    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    if hover:
        grad.setColorAt(0.0, QColor("#6BA8FF"))
        grad.setColorAt(0.55, QColor("#4B8AF8"))
        grad.setColorAt(1.0, QColor("#7E70F8"))
    else:
        grad.setColorAt(0.0, QColor("#4F8DF9"))
        grad.setColorAt(0.55, QColor("#3B82F6"))
        grad.setColorAt(1.0, QColor("#6D5EF5"))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(grad))
    painter.drawPath(path)

    # 内部柔和高光（“gloss”光泽感）
    painter.save()
    painter.setClipPath(path)
    gloss = QPainterPath()
    gloss.moveTo(rect.left(), rect.top() + h * 0.02)
    gloss.lineTo(rect.left() + w * 0.62, rect.top() + h * 0.02)
    gloss.lineTo(rect.left() + w * 0.26, rect.top() + h * 0.56)
    gloss.lineTo(rect.left(), rect.top() + h * 0.56)
    gloss.closeSubpath()
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(255, 255, 255, 22))
    painter.drawPath(gloss)
    painter.setBrush(QColor(255, 255, 255, 26))
    painter.drawEllipse(QRectF(rect.left() + w * 0.16, rect.top() + h * 0.08, w * 0.30, h * 0.14))
    painter.restore()

    # 内描边高光
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor(255, 255, 255, 72 if hover else 55), max(1.0, s * 0.026)))
    painter.drawPath(path)

    # 白色字母 Q
    painter.setPen(QColor("#FFFFFF"))
    f = QFont("Segoe UI")
    f.setBold(True)
    f.setPixelSize(max(8, int(round(s * 0.56))))
    painter.setFont(f)
    qrect = QRectF(rect.left() - s * 0.015, rect.top() - s * 0.015, w, h * 0.99)
    painter.drawText(qrect, Qt.AlignCenter, "Q")

    # 右上角光泽星芒
    cx = rect.left() + w * (0.745 if not circle else 0.735)
    cy = rect.top() + h * (0.245 if not circle else 0.235)
    r_out = s * 0.115 * sparkle_scale
    r_in = s * 0.034 * sparkle_scale
    star = QPainterPath()
    for i in range(8):
        ang = -90 + i * 45
        rad = r_out if i % 2 == 0 else r_in
        px = cx + rad * math.cos(math.radians(ang))
        py = cy + rad * math.sin(math.radians(ang))
        if i == 0:
            star.moveTo(px, py)
        else:
            star.lineTo(px, py)
    star.closeSubpath()
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#FFFFFF"))
    painter.drawPath(star)
    if s >= 22:
        painter.drawEllipse(QPointF(rect.left() + w * 0.825, rect.top() + h * 0.345), s * 0.021, s * 0.021)

    painter.restore()
