# -*- coding: utf-8 -*-
"""开发验证脚本：结果卡片三种复制方式（Markdown / 纯文本 / 富文本）。"""

import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
app = QApplication(sys.argv)
app.setStyle("Fusion")

import app.theme as theme
from app.result_window import ResultWindow

OUT = os.path.join(ROOT, "_shots_copy")
os.makedirs(OUT, exist_ok=True)

SAMPLE = r"""# 标题 Heading

这段是 **加粗**、*斜体*、`行内代码` 与 [链接](https://example.com/doc)。

- 第一项
- 第二项
  - 子项 A
  - 子项 B

1. 步骤一
2. 步骤二

| 符号 | 含义 |
| --- | --- |
| $Q$ | 查询矩阵 |
| $K$ | 键矩阵 |

> 引用一段话：价格是 $5 and $10。

```python
def foo():
    return 1
```

行内公式 $e^{i\pi}+1=0$，独立公式：
$$\mathrm{Attention}(Q,K,V)=\mathrm{softmax}\!\left(\frac{QK^{\top}}{\sqrt{d_k}}\right)V$$

结尾段落。"""

SOURCE_TEXT = "ORIGINAL-SOURCE-MARKER 原始文本"


def wait(ms=100):
    QTest.qWait(ms)
    app.processEvents()


def make_window(dark=False):
    theme.is_dark_mode = lambda: dark
    rw = ResultWindow(font_key="medium")
    rw.set_header("英文 → 简体中文")
    rw.set_retranslate(lambda: None)
    rw.set_source_text(SOURCE_TEXT)
    rw.show_loading()
    rw.show_near(30, 30)
    rw.pinned = True
    rw.push_chunk(SAMPLE)
    rw.finish_streaming(SAMPLE, retry_cb=lambda: None)
    for _ in range(100):
        wait(40)
        if rw._ready and rw._raw:
            break
    wait(500)
    return rw


def wait_rich(rw, timeout=3.0):
    t0 = time.time()
    while rw._rich_copy_pending and time.time() - t0 < timeout:
        wait(30)
    wait(120)
    return not rw._rich_copy_pending


def detail(rw, js):
    box = {}
    rw._js(js, lambda v: box.update(v=v))
    for _ in range(30):
        wait(30)
        if "v" in box:
            break
    return box.get("v")


def main():
    # ---- 浅色：DOM 属性 + 纯文本 ----
    rw = make_window(dark=False)
    dom = json.loads(
        detail(
            rw,
            "(function(){return JSON.stringify({katex:document.querySelectorAll('#content .katex[data-tex]').length,"
            "disp:document.querySelectorAll('#content .katex-display[data-tex]').length});})()",
        )
        or "{}"
    )
    assert dom.get("katex", 0) >= 3 and dom.get("disp", 0) >= 1, dom

    rw._copy_plain()
    wait(300)
    plain = QApplication.clipboard().text()
    md = QApplication.clipboard().mimeData()
    assert not md.hasHtml()
    assert "**" not in plain and "```" not in plain
    assert "加粗、斜体、行内代码 与 链接 (https://example.com/doc)" in plain, plain
    assert "• 第一项" in plain and "  • 子项 A" in plain, plain
    assert "1. 步骤一" in plain and "2. 步骤二" in plain, plain
    assert "符号 | 含义" in plain and "Q | 查询矩阵" in plain, plain
    assert "引用一段话：价格是 $5 and $10。" in plain, plain
    assert "def foo():\n    return 1" in plain, plain
    assert plain.count("e^{i\\pi}+1=0") == 1 and plain.count("\\mathrm{Attention}") == 1, plain
    print("PLAIN OK", flush=True)

    # ---- 浅色：富文本（模拟结果窗内 Web 视图未持有焦点的情况） ----
    rw._view.clearFocus()
    assert not rw._view.hasFocus(), "precondition: web view should not have focus"
    rw._copy_rich()
    assert wait_rich(rw), "rich copy timeout (light)"
    md = QApplication.clipboard().mimeData()
    assert md.hasHtml() and md.hasText()
    html_light = md.html()
    assert md.text() == plain
    open(os.path.join(OUT, "rich_light.html"), "w", encoding="utf-8").write(html_light)
    for needle in ("<h1", "<strong", "<em", "<table", "<pre", "<blockquote", "katex-display", "https://example.com/doc"):
        assert needle in html_light, needle
    assert "rgb(31, 35, 40)" in html_light and "rgb(243, 244, 246)" in html_light
    assert "rgb(231, 233, 237)" not in html_light and "var(--" not in html_light
    assert not detail(rw, "window.getSelection().toString().length"), "selection not cleared"
    print("LIGHT RICH OK", flush=True)

    # ---- 查看原文时复制，仍复制译文并恢复原文视图 ----
    rw._toggle_source()
    wait(300)
    assert rw._show_source
    rw._copy_plain()
    wait(300)
    assert "标题 Heading" in QApplication.clipboard().text() and SOURCE_TEXT not in QApplication.clipboard().text()
    rw._copy_rich()
    assert wait_rich(rw), "rich copy timeout (source view)"
    md = QApplication.clipboard().mimeData()
    assert "标题 Heading" in md.text() and SOURCE_TEXT not in md.text()
    assert "标题 Heading" in md.html() and SOURCE_TEXT not in md.html()
    wait(350)
    assert rw._show_source, "source view not restored"
    shown = detail(rw, "document.getElementById('content').innerText")
    assert SOURCE_TEXT.split()[0] in (shown or ""), (shown or "")[:120]
    print("SOURCE-VIEW RICH OK", flush=True)
    rw.pinned = False
    rw.close()
    wait(200)

    # ---- 深色：富文本统一浅色配色 ----
    rw2 = make_window(dark=True)
    rw2._copy_rich()
    assert wait_rich(rw2), "rich copy timeout (dark)"
    md = QApplication.clipboard().mimeData()
    assert md.hasHtml()
    html_dark = md.html()
    open(os.path.join(OUT, "rich_dark.html"), "w", encoding="utf-8").write(html_dark)
    for bad in ("rgb(18, 20, 24)", "rgb(30, 33, 40)", "rgb(231, 233, 237)", "rgb(154, 162, 175)",
                "rgb(52, 58, 70)", "rgb(21, 24, 30)", "rgb(42, 47, 57)", "rgb(59, 130, 246)", "var(--"):
        assert bad not in html_dark, f"dark color leaked: {bad}"
    for good in ("rgb(255, 255, 255)", "rgb(31, 35, 40)", "rgb(243, 244, 246)", "rgb(229, 231, 235)"):
        assert good in html_dark, f"missing light color: {good}"
    assert md.text() == plain
    print("DARK RICH OK", flush=True)
    rw2.pinned = False
    rw2.close()
    wait(200)

    # ---- 链接：协议补全、点击打开、拦截相对链接、导航失败不影响结果页 ----
    import app.result_window as rwmod

    opened = []
    old_open = rwmod._ResultPage._open_external_url
    rwmod._ResultPage._open_external_url = lambda self, url: opened.append(url.toString())
    try:
        theme.is_dark_mode = lambda: False
        rw3 = ResultWindow(font_key="medium")
        link_src = (
            "[官网](https://example.org/doc) [无协议](www.example.com/d) [省略](example.net/p) "
            "[邮件](mailto:a@b.com) [相对](foo.html) [锚点](#top) [坏](javascript:alert(1))"
        )
        rw3.set_header("英文 → 简体中文")
        rw3.show_loading()
        rw3.show_near(40, 30)
        rw3.pinned = True
        rw3.push_chunk(link_src)
        rw3.finish_streaming(link_src, retry_cb=lambda: None)
        for _ in range(100):
            wait(40)
            if rw3._ready and rw3._raw:
                break
        wait(500)
        info = json.loads(
            detail(
                rw3,
                "(function(){return JSON.stringify(Array.prototype.map.call("
                "document.querySelectorAll('#content a[href]'), function(a){"
                "return [a.innerText,a.getAttribute('href'),a.getAttribute('rel'),a.getAttribute('title')];}));})()",
            )
            or "[]"
        )
        by_text = {row[0]: row for row in info}
        assert by_text["官网"][1] == "https://example.org/doc"
        assert by_text["无协议"][1] == "https://www.example.com/d"
        assert by_text["省略"][1] == "https://example.net/p"
        assert by_text["邮件"][1] == "mailto:a@b.com"
        assert by_text["相对"][1] == "foo.html"
        assert "坏" not in by_text
        assert all(row[2] == "noopener noreferrer" and row[3] == row[1] for row in info)
        # JS 点击外链 -> 经系统打开回调；相对链接被拦截；结果页保持存活且 JS 继续可用
        detail(rw3, "document.querySelector('#content a').click()")
        wait(450)
        assert opened == ["https://example.org/doc"], opened
        assert rw3._ready and rw3._stack.currentWidget() is rw3._view
        assert rw3._page.url().toString().endswith("/result.html")
        detail(rw3, "Array.prototype.forEach.call(document.querySelectorAll('#content a'), function(a){ if(a.getAttribute('href')==='foo.html') a.click(); });")
        wait(450)
        assert opened == ["https://example.org/doc"] and rw3._ready
        assert rw3._page.url().toString().endswith("/result.html")
        assert detail(rw3, "6*7") == 42
        # 点击链接后复制仍可用
        rw3._copy_plain()
        wait(350)
        assert "官网" in QApplication.clipboard().text()
        print("LINKS OK", flush=True)
        rw3.pinned = False
        rw3.close()
        wait(150)
    finally:
        rwmod._ResultPage._open_external_url = old_open
    print("COPY MODES TEST OK", flush=True)


if __name__ == "__main__":
    main()
