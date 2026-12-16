# -*- coding: utf-8 -*-
"""剪贴板快照/恢复与模拟 Ctrl+C 取词。"""

import ctypes

from PyQt5.QtCore import QMimeData
from PyQt5.QtWidgets import QApplication
from pynput.keyboard import Controller, Key

_kb = Controller()


def get_clipboard_seq() -> int:
    try:
        return int(ctypes.windll.user32.GetClipboardSequenceNumber())
    except Exception:
        return 0


def snapshot_clipboard():
    """深拷贝当前剪贴板全部格式，返回 QMimeData；失败返回 None。"""
    try:
        cb = QApplication.clipboard()
        src = cb.mimeData()
        if src is None:
            return None
        clone = QMimeData()
        for fmt in src.formats():
            try:
                clone.setData(fmt, src.data(fmt))
            except Exception:
                pass
        return clone
    except Exception:
        return None


def restore_clipboard(snapshot) -> None:
    if snapshot is None:
        return
    try:
        QApplication.clipboard().setMimeData(snapshot)
    except Exception:
        pass


def send_ctrl_c() -> None:
    """向当前前台窗口发送一次 Ctrl+C。"""
    try:
        with _kb.pressed(Key.ctrl):
            _kb.press("c")
            _kb.release("c")
    except Exception:
        pass
