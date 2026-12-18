# -*- coding: utf-8 -*-
"""划词翻译 —— 程序入口。"""

import datetime
import os
import sys
import traceback


def _install_excepthook():
    """窗口模式无控制台，未捕获异常写入 %APPDATA%\\WordTranslator\\error.log 便于排查。"""

    def hook(exc_type, exc, tb):
        try:
            base = os.environ.get("APPDATA") or os.path.expanduser("~")
            d = os.path.join(base, "WordTranslator")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "error.log"), "a", encoding="utf-8") as f:
                f.write(f"[{datetime.datetime.now().isoformat(timespec='seconds')}]\n")
                traceback.print_exception(exc_type, exc, tb, file=f)
                f.write("\n")
        except Exception:
            pass

    sys.excepthook = hook


def _ensure_certifi():
    r"""conda 的 certifi 指向 sys.base_prefix\Library\ssl\cacert.pem，冻结后需回退到随包资源。"""
    try:
        import certifi

        if os.path.exists(certifi.where()):
            return
        alt = os.path.join(getattr(sys, "_MEIPASS", ""), "Library", "ssl", "cacert.pem")
        if os.path.exists(alt):
            certifi.where = lambda: alt
    except Exception:
        pass


def main():
    _install_excepthook()
    _ensure_certifi()

    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QApplication

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)

    app = QApplication(sys.argv)
    app.setApplicationName("WordTranslator")
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")

    from app.controller import TranslatorApp

    ctrl = TranslatorApp(app)

    if "--render-test" in sys.argv:
        from PyQt5.QtCore import QTimer

        from app.result_window import ResultWindow

        idx = sys.argv.index("--render-test")
        out_path = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else "render_test.png"
        rw = ResultWindow(font_key="medium")
        rw.pinned = True
        rw.set_header("英文 → 简体中文")
        sample = (
            "**注意力机制**是 Transformer 的核心：\n\n"
            "$$\\mathrm{Attention}(Q,K,V)=\\mathrm{softmax}\\!\\left(\\frac{QK^{\\top}}{\\sqrt{d_k}}\\right)V$$\n\n"
            "其中 $d_k$ 为键向量维度，行内公式 $e^{i\\pi}+1=0$。\n\n"
            "- 支持 **Markdown** 列表与 `行内代码`\n- 公式与表格正常渲染"
        )
        rw.show_loading()
        rw.show_near(60, 40)

        def _feed():
            rw.push_chunk(sample)
            rw.finish_streaming(sample)

        def _shot():
            pix = app.primaryScreen().grabWindow(rw.winId())
            saved = pix.save(out_path)
            marker = os.environ.get("WT_SMOKE_FILE")
            status = f"RENDER {'OK' if saved else 'FAIL'} size={pix.width()}x{pix.height()} out={out_path}"
            if marker:
                try:
                    with open(marker, "w", encoding="utf-8") as f:
                        f.write(status)
                except Exception:
                    pass
            try:
                print(status, flush=True)
            except Exception:
                pass
            rw.close()
            app.quit()

        QTimer.singleShot(300, _feed)
        QTimer.singleShot(3800, _shot)
        sys.exit(app.exec_())

    if "--smoke-test" in sys.argv:
        from PyQt5.QtCore import QTimer

        def _finish():
            status = "SMOKE OK"
            try:
                from openai import OpenAI  # noqa: F401
            except Exception as exc:
                status = f"SMOKE OPENAI FAIL: {exc!r}"
            api_url = os.environ.get("WT_SMOKE_API_URL")
            if api_url:
                import threading

                from app.translator import stream_translate, test_connection

                tcfg = {"api_key": "test-key", "base_url": api_url, "model": "mock-model"}
                ok, msg = test_connection(tcfg)
                status += f" | TEST={ok}:{msg[:140]}"
                try:
                    res = stream_translate(
                        tcfg, [{"role": "user", "content": "hi"}], threading.Event(), lambda p: None
                    )
                    status += f" | STREAM LEN={len(res)}"
                except Exception as exc:
                    status += f" | STREAM FAIL={type(exc).__name__}:{str(exc)[:300]}"
            anthropic_url = os.environ.get("WT_SMOKE_ANTHROPIC_URL")
            if anthropic_url:
                import threading

                from app.translator import stream_translate, test_connection

                acfg = {
                    "api_key": "test-key",
                    "base_url": anthropic_url,
                    "model": "mock-model",
                    "api_protocol": "anthropic",
                }
                ok, msg = test_connection(acfg)
                status += f" | A_TEST={ok}:{msg[:100]}"
                try:
                    res = stream_translate(
                        acfg, [{"role": "user", "content": "hi"}], threading.Event(), lambda p: None
                    )
                    status += f" | A_STREAM LEN={len(res)}"
                except Exception as exc:
                    status += f" | A_STREAM FAIL={type(exc).__name__}:{str(exc)[:200]}"
            if os.environ.get("WT_SMOKE_SCREENSHOT"):
                try:
                    from PyQt5.QtCore import QRect

                    from app.screenshot import ScreenshotOverlay, image_to_png_base64

                    overlay = ScreenshotOverlay()
                    shot_img, shot_rect = overlay._crop_selection(QRect(10, 10, 200, 120))
                    shot_b64 = image_to_png_base64(shot_img)
                    status += f" | SHOT OK {shot_img.width()}x{shot_img.height()} b64={len(shot_b64)} rect={shot_rect.width()}x{shot_rect.height()}"
                    overlay.deleteLater()
                except Exception as exc:
                    status += f" | SHOT FAIL={type(exc).__name__}:{str(exc)[:200]}"
            if os.environ.get("WT_SMOKE_HISTORY"):
                tmpdir = None
                try:
                    import tempfile

                    from app.history import HistoryStore, build_record
                    from app.history_export import export_records

                    tmpdir = tempfile.mkdtemp(prefix="qg_smoke_hist_")
                    store = HistoryStore(os.path.join(tmpdir, "history.json"))
                    ok_add = store.add(
                        build_record(
                            source_text="Hello world", translation="**译文** $E=mc^2$",
                            source_script="en", target_lang="简体中文", model="mock-model",
                            provider="Test", protocol="openai", method="selection", save_kind="auto",
                        )
                    )
                    recs = store.list()
                    md_p = os.path.join(tmpdir, "out.md")
                    txt_p = os.path.join(tmpdir, "out.txt")
                    doc_p = os.path.join(tmpdir, "out.doc")
                    export_records(recs, "md", md_p)
                    export_records(recs, "txt", txt_p)
                    export_records(recs, "doc", doc_p)
                    md_text = open(md_p, encoding="utf-8").read()
                    txt_text = open(txt_p, encoding="utf-8-sig").read()
                    doc_html = open(doc_p, encoding="utf-8").read()
                    ok = (
                        ok_add and store.count() == 1 and "**译文**" in md_text
                        and "译文" in txt_text and "<strong" in doc_html and "style=" in doc_html
                    )
                    if ok:
                        status += (
                            f" | HISTORY OK records={store.count()} md={len(md_text)} "
                            f"txt={len(txt_text)} doc={len(doc_html)}"
                        )
                    else:
                        status += " | HISTORY FAIL=content"
                except Exception as exc:
                    status += f" | HISTORY FAIL={type(exc).__name__}:{str(exc)[:200]}"
                finally:
                    if tmpdir:
                        import shutil

                        shutil.rmtree(tmpdir, ignore_errors=True)
            marker = os.environ.get("WT_SMOKE_FILE")
            if marker:
                try:
                    with open(marker, "w", encoding="utf-8") as f:
                        f.write(status)
                except Exception:
                    pass
            try:
                print(status, flush=True)
            except Exception:
                pass
            ctrl.quit()

        QTimer.singleShot(2500, _finish)

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
