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
        var rendered = katex.renderToString(item.tex, {
          displayMode: item.display,
          throwOnError: false,
          strict: "ignore",
          trust: false
        });
        // 附加原始 TeX，供“复制纯文本”时还原公式内容（不会影响渲染样式）
        var attr = ' data-tex="' + escapeHtml(item.tex) + '"' + (item.display ? ' data-display="1"' : "");
        if (item.display) {
          var withAttr = rendered.replace('<span class="katex-display">', '<span class="katex-display"' + attr + ">");
          if (withAttr === rendered) {
            withAttr = rendered.replace('<span class="katex">', '<span class="katex"' + attr + ">");
          }
          return withAttr;
        }
        return rendered.replace('<span class="katex">', '<span class="katex"' + attr + ">");
      } catch (e) {
        return "<code>" + escapeHtml(item.tex) + "</code>";
      }
    });
  }

  function normalizeLinks(root) {
    if (!root || !root.querySelectorAll) return;
    var links = root.querySelectorAll("a[href]");
    for (var i = 0; i < links.length; i++) {
      var a = links[i];
      var href = (a.getAttribute("href") || "").trim();
      if (!href) continue;
      if (href.charAt(0) === "#") {
        a.removeAttribute("href");
        continue;
      }
      if (/^www\./i.test(href)) {
        href = "https://" + href;
      } else if (/^\/\//.test(href)) {
        href = "https:" + href;
      } else if (
        !/^[a-zA-Z][a-zA-Z0-9+.-]*:/.test(href) &&
        /^[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+([\/?#].*)?$/.test(href)
      ) {
        var host = href.split(/[\/?#]/)[0].toLowerCase();
        var last = host.slice(host.lastIndexOf(".") + 1);
        // 避免把 foo.html / README.md 等相对文件名误判成域名
        if (!/^(html?|xhtml|md|markdown|txt|pdf|png|jpe?g|gif|svg|webp|bmp|ico|css|js|mjs|json|xml|ya?ml|toml|zip|rar|7z|tar|gz|docx?|xlsx?|pptx?|exe|msi|bat|cmd|ps1|sh|py|java|class|c|cpp|h|hpp|go|rs|rb|php|tsx?|jsx|vue)$/.test(last)) {
          href = "https://" + href;
        }
      }
      a.setAttribute("href", href);
      a.removeAttribute("target");
      a.setAttribute("rel", "noopener noreferrer");
      a.setAttribute("title", href);
    }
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

  var _BLOCK_TAGS = {
    P: 1, DIV: 1, H1: 1, H2: 1, H3: 1, H4: 1, H5: 1, H6: 1,
    BLOCKQUOTE: 1, FIGURE: 1, FIGCAPTION: 1, DL: 1, DT: 1, DD: 1,
    DETAILS: 1, SUMMARY: 1, SECTION: 1, ARTICLE: 1, HEADER: 1, FOOTER: 1
  };

  function tablePlain(table) {
    var rows = table.querySelectorAll("tr");
    var lines = [];
    for (var i = 0; i < rows.length; i++) {
      var cells = rows[i].querySelectorAll("th, td");
      var parts = [];
      for (var j = 0; j < cells.length; j++) {
        var cell = cells[j];
        var cellText = "";
        for (var k = 0; k < cell.childNodes.length; k++) cellText += plainOfNode(cell.childNodes[k]);
        parts.push(cellText.replace(/\s+/g, " ").trim());
      }
      if (parts.length) lines.push(parts.join(" | "));
    }
    return "\n" + lines.join("\n") + "\n";
  }

  function listPlain(list, depth) {
    var ordered = list.tagName === "OL";
    var idx = parseInt(list.getAttribute("start") || "1", 10) || 1;
    var indent = "";
    for (var d = 0; d < depth; d++) indent += "  ";
    var out = "";
    for (var i = 0; i < list.children.length; i++) {
      var li = list.children[i];
      if (li.tagName !== "LI") continue;
      var marker = ordered ? (idx++) + ". " : "• ";
      var body = "";
      var nested = "";
      for (var j = 0; j < li.childNodes.length; j++) {
        var ch = li.childNodes[j];
        if (ch.nodeType === 1 && (ch.tagName === "UL" || ch.tagName === "OL")) {
          nested += listPlain(ch, depth + 1);
        } else {
          body += plainOfNode(ch);
        }
      }
      body = body.replace(/\s*\n\s*/g, " ").replace(/[ \t]{2,}/g, " ").trim();
      if (body) out += indent + marker + body + "\n";
      out += nested;
    }
    return out;
  }

  function plainOfNode(node) {
    if (node.nodeType === 3) return node.nodeValue.replace(/\u00a0/g, " ");
    if (node.nodeType !== 1) return "";
    var tag = node.tagName;
    var cls = node.classList;
    if (cls && cls.contains("katex-display")) {
      var dt = node.getAttribute("data-tex");
      return dt === null ? "" : "\n" + dt + "\n";
    }
    if (cls && cls.contains("katex")) {
      var ti = node.getAttribute("data-tex");
      return ti === null ? "" : ti;
    }
    if (tag === "BR") return "\n";
    if (tag === "HR") return "\n\n";
    if (tag === "IMG") return node.getAttribute("alt") || "";
    if (tag === "PRE") {
      return "\n" + node.textContent.replace(/\u00a0/g, " ").replace(/\n+$/, "") + "\n";
    }
    if (tag === "TABLE") return tablePlain(node);
    if (tag === "UL" || tag === "OL") return "\n" + listPlain(node, 0) + "\n";
    if (tag === "A") {
      var aText = "";
      for (var a = 0; a < node.childNodes.length; a++) aText += plainOfNode(node.childNodes[a]);
      var href = node.getAttribute("href") || "";
      if (href && /^https?:/i.test(href) && href.indexOf(aText.trim()) === -1) {
        return aText + " (" + href + ")";
      }
      return aText;
    }
    var inner = "";
    for (var i = 0; i < node.childNodes.length; i++) inner += plainOfNode(node.childNodes[i]);
    if (_BLOCK_TAGS[tag]) return "\n" + inner + "\n";
    return inner;
  }

  function renderPlainText(root) {
    var raw = plainOfNode(root);
    return raw
      .replace(/\r/g, "")
      .replace(/[ \t]+\n/g, "\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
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
    normalizeLinks(content);
    if (followBottom && nearBottom) {
      window.scrollTo(0, document.documentElement.scrollHeight);
    }
  };

  window.clearContent = function () {
    content.innerHTML = "";
  };

  // 纯文本导出：传入 Markdown 时在离屏容器渲染（不影响当前显示），不传则取当前内容。
  window.getPlainText = function (markdownText) {
    var root = content;
    if (typeof markdownText === "string") {
      root = document.createElement("div");
      root.innerHTML = renderMarkdown(markdownText);
      normalizeLinks(root);
    }
    return renderPlainText(root);
  };

  // 富文本复制：选中渲染后的内容，由 Chromium 生成带内联样式的 HTML。
  window.selectContentForCopy = function () {
    if (!content) return false;
    var range = document.createRange();
    range.selectNodeContents(content);
    var sel = window.getSelection();
    if (!sel) return false;
    sel.removeAllRanges();
    sel.addRange(range);
    return true;
  };

  window.clearCopySelection = function () {
    var sel = window.getSelection();
    if (sel) sel.removeAllRanges();
  };

  // 历史记录导出：把 Markdown 渲染为自带内联样式的富文本 HTML（不依赖页面 CSS，KaTeX 布局样式随元素内联）。
  var _EXPORT_STYLE_PROPS = [
    "color", "background-color", "font-family", "font-size", "font-weight", "font-style",
    "text-decoration-line", "text-align", "line-height", "white-space", "word-break", "overflow-wrap",
    "display", "vertical-align", "list-style-type", "list-style-position",
    "margin-top", "margin-right", "margin-bottom", "margin-left",
    "padding-top", "padding-right", "padding-bottom", "padding-left",
    "border-top-width", "border-top-style", "border-top-color",
    "border-right-width", "border-right-style", "border-right-color",
    "border-bottom-width", "border-bottom-style", "border-bottom-color",
    "border-left-width", "border-left-style", "border-left-color",
    "border-top-left-radius", "border-top-right-radius", "border-bottom-left-radius", "border-bottom-right-radius",
    "box-sizing", "overflow-x", "overflow-y", "width", "height", "min-width", "max-width",
    "position", "top", "right", "bottom", "left", "letter-spacing", "text-indent", "text-transform",
    "clip", "clip-path", "transform", "opacity", "border-collapse", "border-spacing"
  ];

  function _inlineStyleFor(node) {
    var cs = window.getComputedStyle(node);
    var parts = [];
    for (var i = 0; i < _EXPORT_STYLE_PROPS.length; i++) {
      var prop = _EXPORT_STYLE_PROPS[i];
      var val = cs.getPropertyValue(prop);
      if (!val) continue;
      if (prop === "background-color" && val === "rgba(0, 0, 0, 0)") continue;
      parts.push(prop + ":" + val);
    }
    var style = parts.join(";");
    if (node.tagName === "TABLE") style += ";display:table;overflow:visible;";
    if (node.tagName === "TH" || node.tagName === "TD") style += ";vertical-align:top;";
    return style;
  }

  function _serializeExportNode(node) {
    if (node.nodeType === 3) return escapeHtml(node.nodeValue);
    if (node.nodeType !== 1) return "";
    var tag = node.tagName;
    if (tag === "SCRIPT" || tag === "STYLE") return "";
    if (node.classList && node.classList.contains("katex-mathml")) return "";
    var attrs = "";
    for (var i = 0; i < node.attributes.length; i++) {
      var at = node.attributes[i];
      var name = at.name;
      if (name === "class" || name === "style" || name === "data-tex" || name === "data-display" || name === "aria-hidden") continue;
      attrs += " " + name + '="' + escapeHtml(at.value) + '"';
    }
    var style = _inlineStyleFor(node);
    if (style) attrs += ' style="' + escapeHtml(style) + '"';
    var lower = tag.toLowerCase();
    if (lower === "br" || lower === "hr" || lower === "img" || lower === "input" || lower === "col") {
      return "<" + lower + attrs + ">";
    }
    var inner = "";
    for (var j = 0; j < node.childNodes.length; j++) inner += _serializeExportNode(node.childNodes[j]);
    return "<" + lower + attrs + ">" + inner + "</" + lower + ">";
  }

  window.buildRichExportHtml = function (markdownText) {
    var holder = document.createElement("div");
    holder.style.cssText =
      "position:absolute;left:-100000px;top:0;width:640px;visibility:hidden;" +
      "font-family:'Segoe UI','Microsoft YaHei UI','Microsoft YaHei','PingFang SC',sans-serif;" +
      "font-size:15px;line-height:1.68;color:#1f2328;background-color:#ffffff;" +
      "--bg:#ffffff;--text:#1f2328;--subtext:#6b7280;--border:#e5e7eb;--accent:#2563eb;" +
      "--code-bg:#f3f4f6;--code-border:#e5e7eb;";
    holder.innerHTML = renderMarkdown(markdownText || "");
    normalizeLinks(holder);
    document.body.appendChild(holder);
    var out = "";
    try {
      for (var i = 0; i < holder.childNodes.length; i++) out += _serializeExportNode(holder.childNodes[i]);
    } finally {
      document.body.removeChild(holder);
    }
    return out;
  };

  window.getContentHeight = function () {
    var rect = content.getBoundingClientRect();
    return Math.ceil(rect.height);
  };
})();
