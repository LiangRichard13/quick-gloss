# -*- coding: utf-8 -*-
"""构建后兜底：扫描 dist 中缺失的 DLL 依赖，并从 conda/Anaconda 的 Library\\bin 等目录补齐。

Anaconda 的 PyQt5 使用 *_conda.dll 命名且 Qt DLL 位于 Library\\bin，
PyInstaller 偶尔无法解析这些依赖（表现为冻结后启动报 DLL load failed）。
本脚本在打包结束后运行，幂等，可重复执行。
"""

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist" / "WordTranslator"
INTERNAL = DIST / "_internal"
PREFIX = Path(sys.prefix)
CANDIDATE_DIRS = [
    PREFIX / "Library" / "bin",
    PREFIX / "DLLs",
    PREFIX / "Library" / "usr" / "bin",
]


def collect_missing():
    try:
        import pefile
    except Exception as exc:
        print("patch_build_dlls: pefile not available:", exc)
        return {}
    if not INTERNAL.exists():
        return {}
    present = {p.name.lower() for p in DIST.rglob("*.dll")}
    missing = {}
    targets = list(DIST.rglob("*.pyd")) + list(DIST.rglob("*.dll")) + list(DIST.rglob("*.exe"))
    for p in targets:
        try:
            pe = pefile.PE(str(p), fast_load=True)
            pe.parse_data_directories(
                directories=[
                    pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                    pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"],
                ]
            )
        except Exception:
            continue
        for attr in ("DIRECTORY_ENTRY_IMPORT", "DIRECTORY_ENTRY_DELAY_IMPORT"):
            for entry in getattr(pe, attr, []) or []:
                try:
                    name = entry.dll.decode(errors="ignore")
                except Exception:
                    continue
                low = name.lower()
                if low in present or low.startswith("api-ms-win") or low.startswith("ext-ms-win"):
                    continue
                missing.setdefault(low, name)
    return missing


def find_in_prefix(name: str):
    for d in CANDIDATE_DIRS:
        if not d.exists():
            continue
        direct = d / name
        if direct.exists():
            return direct
        low = name.lower()
        try:
            for f in d.iterdir():
                if f.is_file() and f.name.lower() == low:
                    return f
        except Exception:
            pass
    return None


def _exists_in_system(name: str) -> bool:
    sysdir = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    try:
        low = name.lower()
        for f in sysdir.iterdir():
            if f.name.lower() == low:
                return True
    except Exception:
        pass
    return False


def main() -> int:
    if not INTERNAL.exists():
        print("patch_build_dlls: dist not found:", INTERNAL)
        return 1
    copied = []
    skipped = []
    for low, original in sorted(collect_missing().items()):
        if _exists_in_system(original):
            continue
        src = find_in_prefix(original)
        if src is None:
            skipped.append(original)
            continue
        dst = INTERNAL / src.name
        if dst.exists():
            continue
        try:
            shutil.copy2(src, dst)
            copied.append(src.name)
        except Exception as exc:
            print("patch_build_dlls: copy failed", src, exc)
    present = {p.name.lower() for p in DIST.rglob("*.dll")}
    still = [n for n in skipped if n.lower() not in present]
    print(f"patch_build_dlls: copied {len(copied)} DLL(s)")
    for c in sorted(copied):
        print("  +", c)
    if still:
        print("patch_build_dlls: not found in prefix (probably optional Qt plugins):")
        for s in sorted(set(still))[:15]:
            print("  ?", s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
