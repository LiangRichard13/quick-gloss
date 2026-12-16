# -*- coding: utf-8 -*-
"""可选调试日志：设置环境变量 WT_DEBUG_LOG=<文件路径> 时写入事件轨迹，默认零开销。"""

import os
from datetime import datetime

_PATH = os.environ.get("WT_DEBUG_LOG")


def dlog(*args):
    if not _PATH:
        return
    try:
        with open(_PATH, "a", encoding="utf-8") as f:
            ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            f.write(f"[{ts}] " + " ".join(str(a) for a in args) + "\n")
    except Exception:
        pass
