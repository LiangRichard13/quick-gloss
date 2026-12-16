(function () {
  "use strict";

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // 代码块 / 行内代码优先保护，其次匹配公式：
  // $$...$$ 与 \[...\] 为独立公式（允许跨行）；\(...\) 为行内公式；
  // $...$ 按 Pandoc 规则：左侧 $ 后不能是空白、右侧 $ 前不能是空白且其后不能紧跟数字，避免 "$5 and $10" 误判。
  var protectedRe = /(```[\s\S]*?```|`[^`\n]*`)|(\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$(?!\s)(?:\\.|[^$\n\\])+?(?<!\s)\$(?!\d))/g;

  function extractMath(text) {
    var store = [];
    var out = String(text).replace(protectedRe, function (m, code, math) {
      if (code) return code;
      if (!math) return m;
      var tex, display;
      if (math.slice(0, 2) === "$$") {
        tex = math.slice(2, -2);
        display = true;
      } else if (math.slice(0, 2) === "\\[") {
        tex = math.slice(2, -2);
        display = true;
      } else if (math.slice(0, 2) === "\\(") {
        tex = math.slice(2, -2);
        display = false;
      } else {
        tex = math.slice(1, -1);
        display = false;
      }
      store.push({ tex: tex, display: display });
      return "@@ZXQMATH" + (store.length - 1) + "QXZ@@";
    });
    return { text: out, store: store };
  }

  function restoreMath(html, store) {
    return html.replace(/@@ZXQMATH(\d+)QXZ@@/g, function (m, idx) {
      var item = store[parseInt(idx, 10)];
      if (!item) return m;
      try {
        return katex.renderToString(item.tex, {
          displayMode: item.display,
          throwOnError: false,
          strict: "ignore",
          trust: false
        });
      } catch (e) {
        return "<code>" + escapeHtml(item.tex) + "</code>";
      }
    });
  }

  function renderMarkdown(text) {
    var ex = extractMath(text);
    var html;
    try {
      html = marked.parse(ex.text, { gfm: true, breaks: true });
    } catch (e) {
      return "<pre>" + escapeHtml(text) + "</pre>";
    }
    try {
      html = DOMPurify.sanitize(html, { USE_PROFILES: { html: true } });
    } catch (e) {
      /* 保留未净化 HTML，仍受本地页面限制 */
    }
    return restoreMath(html, ex.store);
  }

  var content = document.getElementById("content");

  window.setTheme = function (t) {
    var r = document.documentElement.style;
    r.setProperty("--bg", t.bg);
    r.setProperty("--text", t.text);
    r.setProperty("--subtext", t.subtext);
    r.setProperty("--border", t.border);
    r.setProperty("--accent", t.accent);
    r.setProperty("--code-bg", t.code_bg);
    r.setProperty("--code-border", t.code_border);
    r.setProperty("--font-size", t.font_size + "px");
    document.documentElement.style.background = t.bg;
    document.body.style.background = t.bg;
  };

  window.setMarkdown = function (text, followBottom) {
    var nearBottom =
      window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 48;
    content.innerHTML = renderMarkdown(text || "");
    if (followBottom && nearBottom) {
      window.scrollTo(0, document.documentElement.scrollHeight);
    }
  };

  window.clearContent = function () {
    content.innerHTML = "";
  };

  window.getContentHeight = function () {
    var rect = content.getBoundingClientRect();
    return Math.ceil(rect.height);
  };
})();
