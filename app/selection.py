# -*- coding: utf-8 -*-
"""全局鼠标/键盘监听：识别拖选、双击、三击与全局快捷键。"""

import ctypes
import threading
import time
from ctypes import wintypes

from PyQt5.QtCore import QObject, pyqtSignal
from pynput import keyboard, mouse
from pynput.mouse import Button

from .debug_log import dlog
from .i18n import tr


class _CURSORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hCursor", ctypes.c_void_p),
        ("ptScreenPos", wintypes.POINT),
    ]


try:
    _USER32 = ctypes.windll.user32
    _USER32.LoadCursorW.restype = ctypes.c_void_p
    _USER32.LoadCursorW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _USER32.GetCursorInfo.restype = wintypes.BOOL
    _USER32.GetCursorInfo.argtypes = [ctypes.POINTER(_CURSORINFO)]
    _IBEAM_HANDLE = int(_USER32.LoadCursorW(None, ctypes.c_void_p(32513)))  # IDC_IBEAM
except Exception:
    _USER32 = None
    _IBEAM_HANDLE = 0


def is_text_cursor() -> bool:
    """当前鼠标指针是否为系统 I-beam（文本光标）。

    用于区分真正的划词操作与拖动窗口标题栏、滚动条、滑块等普通拖拽。
    查询失败时返回 True（保持原有行为，避免误伤正常划词）。
    """
    if _USER32 is None or not _IBEAM_HANDLE:
        return True
    try:
        ci = _CURSORINFO()
        ci.cbSize = ctypes.sizeof(_CURSORINFO)
        if not _USER32.GetCursorInfo(ctypes.byref(ci)):
            return True
        if not (ci.flags & 0x0001):  # CURSOR_SHOWING
            return False
        return bool(ci.hCursor) and int(ci.hCursor) == _IBEAM_HANDLE
    except Exception:
        return True


def is_shift_down() -> bool:
    """当前是否按住 Shift（用于支持 Shift+点击扩展选区）。"""
    try:
        u = ctypes.windll.user32
        state = (
            u.GetAsyncKeyState(0x10)  # VK_SHIFT
            | u.GetAsyncKeyState(0xA0)  # VK_LSHIFT
            | u.GetAsyncKeyState(0xA1)  # VK_RSHIFT
        )
        return bool(state & 0x8000)
    except Exception:
        return False


class OwnWindows:
    """记录本程序所有可见顶层窗口的屏幕矩形（线程安全），
    全局监听线程据此忽略落在自家窗口上的点击。"""

    _lock = threading.Lock()
    _rects = {}

    @classmethod
    def set_rect(cls, key, rect):
        with cls._lock:
            if rect is None:
                cls._rects.pop(key, None)
            else:
                cls._rects[key] = tuple(int(v) for v in rect)

    @classmethod
    def clear(cls, key):
        with cls._lock:
            cls._rects.pop(key, None)

    @classmethod
    def contains(cls, x, y) -> bool:
        with cls._lock:
            for (rx, ry, rw, rh) in cls._rects.values():
                if rx <= x <= rx + rw and ry <= y <= ry + rh:
                    return True
        return False


def qt_to_pynput_hotkey(seq: str):
    """把 Qt 按键串（如 Ctrl+Alt+T）转换为 pynput GlobalHotKeys 语法；无效返回 None。"""
    if not seq or not seq.strip():
        return None
    parts = [p.strip() for p in seq.split("+") if p.strip()]
    if not parts:
        return None
    mod_map = {
        "ctrl": "<ctrl>", "control": "<ctrl>",
        "alt": "<alt>",
        "shift": "<shift>",
        "meta": "<cmd>", "win": "<cmd>", "cmd": "<cmd>",
    }
    special_map = {
        "space": "<space>", "tab": "<tab>", "return": "<enter>", "enter": "<enter>",
        "esc": "<esc>", "escape": "<esc>", "backspace": "<backspace>",
        "delete": "<delete>", "del": "<delete>", "insert": "<insert>",
        "home": "<home>", "end": "<end>", "pageup": "<page_up>", "pagedown": "<page_down>",
        "up": "<up>", "down": "<down>", "left": "<left>", "right": "<right>",
        "print": "<print_screen>",
    }
    out = []
    has_main = False
    for p in parts:
        low = p.lower()
        if low in mod_map:
            out.append(mod_map[low])
            continue
        if low in special_map:
            out.append(special_map[low])
            has_main = True
            continue
        if len(p) == 1 and (p.isalnum()):
            out.append(p.lower())
            has_main = True
            continue
        if low.startswith("f") and low[1:].isdigit() and 1 <= int(low[1:]) <= 24:
            out.append(f"<{low}>")
            has_main = True
            continue
        return None
    if not has_main:
        return None
    return "+".join(out)


class SelectionMonitor(QObject):
    """在后台线程监听鼠标/键盘，手势判定后在主线程发出信号。

    sigGesture(x, y, kind): kind ∈ {'drag', 'double', 'triple'}
    sigPress(x, y, button_name, own): 任意鼠标按下（含自家窗口），用于关闭弹窗
    sigHotkey(): 全局快捷键按下
    sigHotkeyError(msg): 快捷键注册失败
    """

    sigGesture = pyqtSignal(int, int, str)
    sigPress = pyqtSignal(int, int, str, bool)
    sigHotkey = pyqtSignal()
    sigScreenshotHotkey = pyqtSignal()
    sigClipboardHotkey = pyqtSignal()
    sigHotkeyError = pyqtSignal(str)

    DRAG_THRESHOLD = 8  # 像素
    SAME_POS_TOL = 6

    def __init__(self, delay_ms: int = 300, parent=None):
        super().__init__(parent)
        self._delay = max(0, int(delay_ms)) / 1000.0
        self._dbl_time = self._get_dbl_time()
        self._mouse_listener = None
        self._hotkey_listener = None
        self._hotkey_seq = None
        self._shot_hotkey_seq = None
        self._clip_hotkey_seq = None
        self._paused = False

        # 鼠标状态（仅监听线程访问）
        self._pressing = False
        self._ignoring = False
        self._press_pos = None
        self._press_time = 0.0
        self._dragged = False
        self._press_on_text = False
        self._shift_press = False
        self._click_count = 0
        self._last_click_time = 0.0
        self._last_click_pos = (0.0, 0.0)
        self._gen = 0
        self._pending_timer = None

    @staticmethod
    def _get_dbl_time() -> float:
        try:
            return max(0.2, ctypes.windll.user32.GetDoubleClickTime() / 1000.0)
        except Exception:
            return 0.5

    # ---------- 生命周期 ----------
    def start(self, hotkey_seq: str = None, shot_hotkey_seq: str = None, clip_hotkey_seq: str = None):
        if hotkey_seq is not None:
            self._hotkey_seq = hotkey_seq
        if shot_hotkey_seq is not None:
            self._shot_hotkey_seq = shot_hotkey_seq
        if clip_hotkey_seq is not None:
            self._clip_hotkey_seq = clip_hotkey_seq
        self._paused = False
        self._start_mouse()
        self._start_hotkey()

    def set_delay(self, delay_ms: int):
        self._delay = max(0, int(delay_ms)) / 1000.0

    def set_hotkey(self, seq: str):
        self._hotkey_seq = seq
        self._restart_hotkey()

    def set_screenshot_hotkey(self, seq: str):
        self._shot_hotkey_seq = seq
        self._restart_hotkey()

    def set_clipboard_hotkey(self, seq: str):
        self._clip_hotkey_seq = seq
        self._restart_hotkey()

    def _restart_hotkey(self):
        self._stop_hotkey()
        self._start_hotkey()

    def set_paused(self, paused: bool):
        # 暂停仅停止鼠标划词与划词快捷键；截图快捷键始终可用
        self._paused = bool(paused)
        if self._paused:
            self._cancel_pending()
            self._stop_mouse()
        else:
            self._start_mouse()

    def shutdown(self):
        self._cancel_pending()
        self._stop_mouse()
        self._stop_hotkey()

    # ---------- 鼠标监听 ----------
    def _start_mouse(self):
        if self._mouse_listener is not None:
            return
        try:
            self._mouse_listener = mouse.Listener(on_click=self._on_click, on_move=self._on_move)
            self._mouse_listener.daemon = True
            self._mouse_listener.start()
            dlog('mouse listener started')
        except Exception as exc:
            dlog('mouse listener failed', repr(exc))
            self._mouse_listener = None

    def _stop_mouse(self):
        if self._mouse_listener is not None:
            try:
                self._mouse_listener.stop()
            except Exception:
                pass
            self._mouse_listener = None

    def _on_click(self, x, y, button, pressed):
        dlog('mouse', button, pressed, int(x), int(y), 'own=', OwnWindows.contains(x, y))
        if button == Button.left:
            if pressed:
                self._handle_left_press(x, y)
            else:
                self._handle_left_release(x, y)
        elif pressed:
            own = OwnWindows.contains(x, y)
            self.sigPress.emit(int(x), int(y), getattr(button, "name", str(button)), own)

    def _on_move(self, x, y):
        if self._pressing and not self._ignoring and not self._dragged and self._press_pos:
            dx = x - self._press_pos[0]
            dy = y - self._press_pos[1]
            if dx * dx + dy * dy >= self.DRAG_THRESHOLD ** 2:
                self._dragged = True

    def _handle_left_press(self, x, y):
        own = OwnWindows.contains(x, y)
        self.sigPress.emit(int(x), int(y), "left", own)
        self._cancel_pending()
        if own:
            self._ignoring = True
            self._pressing = False
            self._press_pos = None
            self._click_count = 0
            self._last_click_time = 0.0
            return
        self._ignoring = False
        self._pressing = True
        self._dragged = False
        self._press_on_text = is_text_cursor()
        self._shift_press = is_shift_down()
        self._press_pos = (float(x), float(y))
        self._press_time = time.monotonic()
        dlog('press on_text=', self._press_on_text, 'shift=', self._shift_press)

    def _handle_left_release(self, x, y):
        if self._ignoring:
            self._ignoring = False
            self._pressing = False
            self._press_pos = None
            return
        if not self._pressing or self._press_pos is None:
            return
        self._pressing = False
        on_text = self._press_on_text
        shift = self._shift_press
        self._press_on_text = False
        self._shift_press = False
        dlog(
            'release', int(x), int(y),
            'dragged=', self._dragged, 'click_count=', self._click_count,
            'on_text=', on_text, 'shift=', shift,
        )
        dx = x - self._press_pos[0]
        dy = y - self._press_pos[1]
        dist2 = dx * dx + dy * dy
        self._press_pos = None
        now = time.monotonic()
        if self._dragged or dist2 > self.DRAG_THRESHOLD ** 2 or shift:
            self._click_count = 0
            self._last_click_time = 0.0
            if not on_text:
                # 拖动窗口标题栏 / 滚动条 / 滑块等非文本拖拽：忽略
                dlog('drag ignored (press not on text cursor)')
                return
            dlog('schedule drag')
            self._schedule("drag", x, y, self._delay)
            return
        # 普通点击：仅在文本光标上的点击才计入双击/三击
        if not on_text:
            self._click_count = 0
            self._last_click_time = 0.0
            return
        if (
            (now - self._last_click_time) <= self._dbl_time
            and ((x - self._last_click_pos[0]) ** 2 + (y - self._last_click_pos[1]) ** 2)
            <= self.SAME_POS_TOL ** 2
        ):
            self._click_count += 1
        else:
            self._click_count = 1
        self._last_click_time = now
        self._last_click_pos = (float(x), float(y))
        if self._click_count == 2:
            wait = max(0.25, self._dbl_time * 0.75)
            dlog('schedule double wait=', wait)
            self._schedule("double", x, y, wait)
        elif self._click_count == 3:
            self._cancel_pending()
            self._click_count = 0
            self._last_click_time = 0.0
            self.sigGesture.emit(int(x), int(y), "triple")
        elif self._click_count > 3:
            self._click_count = 0

    def _schedule(self, kind: str, x, y, delay: float):
        self._cancel_pending()
        self._gen += 1
        gen = self._gen

        def fire():
            if gen != self._gen:
                return
            self._pending_timer = None
            if kind == "double":
                self._click_count = 0
                self._last_click_time = 0.0
            dlog('emit gesture', kind, int(x), int(y))
            self.sigGesture.emit(int(x), int(y), kind)

        t = threading.Timer(max(0.01, delay), fire)
        t.daemon = True
        self._pending_timer = t
        t.start()

    def _cancel_pending(self):
        self._gen += 1
        t = self._pending_timer
        self._pending_timer = None
        if t is not None:
            try:
                t.cancel()
            except Exception:
                pass

    # ---------- 全局快捷键 ----------
    def _start_hotkey(self):
        if self._hotkey_listener is not None:
            return
        mapping = {}
        invalid = []
        if self._hotkey_seq:
            spec = qt_to_pynput_hotkey(self._hotkey_seq)
            if spec:
                mapping[spec] = self._on_hotkey
            else:
                invalid.append(self._hotkey_seq)
        if self._shot_hotkey_seq:
            spec2 = qt_to_pynput_hotkey(self._shot_hotkey_seq)
            if spec2 and spec2 not in mapping:
                mapping[spec2] = self._on_shot_hotkey
            elif not spec2:
                invalid.append(self._shot_hotkey_seq)
        if self._clip_hotkey_seq:
            spec3 = qt_to_pynput_hotkey(self._clip_hotkey_seq)
            if spec3 and spec3 not in mapping:
                mapping[spec3] = self._on_clipboard_hotkey
            elif not spec3:
                invalid.append(self._clip_hotkey_seq)
        for bad in invalid:
            self.sigHotkeyError.emit(tr(f"快捷键格式无效：{bad}", f"Invalid hotkey: {bad}"))
        if not mapping:
            return
        try:
            dlog('register hotkeys', ','.join(mapping.keys()))
            self._hotkey_listener = keyboard.GlobalHotKeys(mapping)
            self._hotkey_listener.daemon = True
            self._hotkey_listener.start()
        except Exception as exc:
            self._hotkey_listener = None
            dlog('hotkey register failed', exc)
            self.sigHotkeyError.emit(tr(f"快捷键注册失败：{exc}", f"Hotkey registration failed: {exc}"))

    def _stop_hotkey(self):
        if self._hotkey_listener is not None:
            try:
                self._hotkey_listener.stop()
            except Exception:
                pass
            self._hotkey_listener = None

    def _on_hotkey(self):
        if self._paused:
            return
        self.sigHotkey.emit()

    def _on_shot_hotkey(self):
        self.sigScreenshotHotkey.emit()

    def _on_clipboard_hotkey(self):
        self.sigClipboardHotkey.emit()
