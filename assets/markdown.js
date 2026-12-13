/* ==========================================================================
   assets/markdown.js — Leitor Markdown leve e seguro (zero dependências)
   Permite escrever novos posts em posts/<slug>.md mantendo total
   compatibilidade com posts antigos em .html.
   ========================================================================== */
(function () {
  "use strict";

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeUrl(raw) {
    var u = String(raw || "").trim();
    if (!u) return "#";
    if (/^(https?:|mailto:|\/|\.\.?\/|[a-zA-Z0-9_-])/.test(u) && !/^javascript:/i.test(u)) {
      if (u.indexOf("../photos/") === 0) return u.replace(/^\.\.\//, "");
      return u;
    }
    return "#";
  }

  function stripFrontmatter(md) {
    var text = String(md || "").replace(/\r\n?/g, "\n");
    if (text.indexOf("---\n") === 0) {
      var end = text.indexOf("\n---\n", 4);
      if (end !== -1) return text.slice(end + 5);
    }
    return text;
  }

  function inline(text) {
    var placeholders = [];
    function stash(html) {
      var key = "\x00TOK" + placeholders.length + "\x00";
      placeholders.push(html);
      return key;
    }

    var s = esc(text);

    // Inline code
    s = s.replace(/`([^`]+)`/g, function (_, code) {
      return stash("<code>" + code + "</code>");
    });

    // Images ![alt](url)
    s = s.replace(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;([^&]*)&quot;)?\)/g, function (_, alt, url) {
      var src = esc(safeUrl(url));
      return stash('<img src="' + src + '" alt="' + alt + '" data-lightbox="' + alt + '" loading="lazy" />');
    });

    // Links [text](url)
    s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, function (_, label, url) {
      var href = esc(safeUrl(url));
      var ext = /^https?:/i.test(url) ? ' target="_blank" rel="noopener"' : "";
      return stash('<a href="' + href + '"' + ext + ">" + label + "</a>");
    });

    // Bold, Italic, Strikethrough
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/__([^_]+)__/g, "<strong>$1</strong>");
    s = s.replace(/\*([^*]+)\*/g, "<em>$1</em>");
    s = s.replace(/~~([^~]+)~~/g, "<del>$1</del>");

    return s.replace(/\x00TOK(\d+)\x00/g, function (_, idx) {
      return placeholders[Number(idx)] || "";
    });
  }

  function renderTable(lines) {
    var parseRow = function (line) {
      return line
        .trim()
        .replace(/^\|/, "")
        .replace(/\|$/, "")
        .split("|")
        .map(function (c) { return c.trim(); });
    };
    var head = parseRow(lines[0]);
    var bodyRows = lines.slice(2).map(parseRow);
    var html = "<table><thead><tr>";
    head.forEach(function (cell) {
      html += "<th>" + inline(cell) + "</th>";
    });
    html += "</tr></thead><tbody>";
    bodyRows.forEach(function (row) {
      html += "<tr>";
      row.forEach(function (cell) {
        html += "<td>" + inline(cell) + "</td>";
      });
      html += "</tr>";
    });
    html += "</tbody></table>";
    return html;
  }

  function renderMarkdown(rawMd) {
    var lines = stripFrontmatter(rawMd).split("\n");
    var out = [];
    var i = 0;

    while (i < lines.length) {
      var line = lines[i];
      var trimmed = line.trim();

      if (!trimmed) {
        i++;
        continue;
      }

      // Fenced code block
      if (/^```/.test(trimmed)) {
        var codeLines = [];
        i++;
        while (i < lines.length && !/^```/.test(lines[i].trim())) {
          codeLines.push(lines[i]);
          i++;
        }
        i++; // skip closing ```
        out.push("<pre><code>" + esc(codeLines.join("\n")) + "</code></pre>");
        continue;
      }

      // Horizontal rule
      if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
        out.push("<hr />");
        i++;
        continue;
      }

      // Heading
      var hMatch = trimmed.match(/^(#{1,4})\s+(.*)$/);
      if (hMatch) {
        var lvl = Math.min(4, Math.max(2, hMatch[1].length + 1));
        if (hMatch[1].length === 1) lvl = 2;
        out.push("<h" + lvl + ">" + inline(hMatch[2]) + "</h" + lvl + ">");
        i++;
        continue;
      }

      // Blockquote
      if (/^>\s?/.test(trimmed)) {
        var bq = [];
        while (i < lines.length && /^>\s?/.test(lines[i].trim())) {
          bq.push(lines[i].trim().replace(/^>\s?/, ""));
          i++;
        }
        out.push("<blockquote><p>" + inline(bq.join(" ")) + "</p></blockquote>");
        continue;
      }

      // Table
      if (
        trimmed.indexOf("|") !== -1 &&
        i + 1 < lines.length &&
        /^\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1].trim())
      ) {
        var tblLines = [lines[i], lines[i + 1]];
        i += 2;
        while (i < lines.length && lines[i].trim().indexOf("|") !== -1) {
          tblLines.push(lines[i]);
          i++;
        }
        out.push(renderTable(tblLines));
        continue;
      }

      // Unordered list
      if (/^[-*+]\s+/.test(trimmed)) {
        var ul = [];
        while (i < lines.length && /^[-*+]\s+/.test(lines[i].trim())) {
          ul.push("<li>" + inline(lines[i].trim().replace(/^[-*+]\s+/, "")) + "</li>");
          i++;
        }
        out.push("<ul>" + ul.join("") + "</ul>");
        continue;
      }

      // Ordered list
      if (/^\d+\.\s+/.test(trimmed)) {
        var ol = [];
        while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
          ol.push("<li>" + inline(lines[i].trim().replace(/^\d+\.\s+/, "")) + "</li>");
          i++;
        }
        out.push("<ol>" + ol.join("") + "</ol>");
        continue;
      }

      // Paragraph (accumulate until blank or block start)
      var para = [];
      while (
        i < lines.length &&
        lines[i].trim() &&
        !/^(#{1,4}\s|```|>|[-*+]\s|\d+\.\s|(-{3,}|\*{3,}|_{3,})$)/.test(lines[i].trim())
      ) {
        para.push(lines[i].trim());
        i++;
      }
      out.push("<p>" + inline(para.join(" ")) + "</p>");
    }

    return out.join("\n");
  }

  window.Site = window.Site || {};
  window.Site.renderMarkdown = renderMarkdown;
})();
