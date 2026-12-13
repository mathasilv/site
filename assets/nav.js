/* ==========================================================================
   assets/nav.js — Renderiza o cabeçalho horizontal Y2K Chromecore e o rodapé
   compartilhados (sem GIFs, sem barra OS falsa, sem marquee).
   ========================================================================== */
(function () {
  "use strict";

  var LINKS = [
    { href: "index.html",    label: "INDEX",   code: "01" },
    { href: "projects.html", label: "POSTS",   code: "02" },
    { href: "gallery.html",  label: "GALLERY", code: "03" },
    { href: "mailto:msouza449@gmail.com", label: "CONTACT", code: "04" }
  ];

  // Emblema vetorial Chromecore puro (esfera + anel orbital metálico)
  var CHROME_EMBLEM_SVG =
    '<svg class="chrome-emblem" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">' +
    "  <defs>" +
    '    <radialGradient id="orbGrad" cx="34%" cy="28%" r="68%">' +
    '      <stop offset="0%" stop-color="#ffffff"/>' +
    '      <stop offset="28%" stop-color="#b6e7ff"/>' +
    '      <stop offset="58%" stop-color="#2c6fa3"/>' +
    '      <stop offset="86%" stop-color="#0b2347"/>' +
    '      <stop offset="100%" stop-color="#68b6e0"/>' +
    "    </radialGradient>" +
    '    <linearGradient id="ringGrad" x1="0%" y1="0%" x2="100%" y2="100%">' +
    '      <stop offset="0%" stop-color="#ffffff"/>' +
    '      <stop offset="42%" stop-color="#89a8c9"/>' +
    '      <stop offset="55%" stop-color="#1f3654"/>' +
    '      <stop offset="82%" stop-color="#7ceeff"/>' +
    '      <stop offset="100%" stop-color="#ffffff"/>' +
    "    </linearGradient>" +
    "  </defs>" +
    '  <ellipse cx="32" cy="32" rx="28" ry="11" transform="rotate(-24 32 32)" fill="none" stroke="url(#ringGrad)" stroke-width="3.2"/>' +
    '  <circle cx="32" cy="32" r="16" fill="url(#orbGrad)" stroke="#ffffff" stroke-width="1.2"/>' +
    '  <ellipse cx="26" cy="24" rx="6" ry="3.2" transform="rotate(-28 26 24)" fill="rgba(255,255,255,0.75)"/>' +
    '  <circle cx="53" cy="23" r="3.4" fill="#6ef2ff" stroke="#004470" stroke-width="1"/>' +
    "</svg>";

  function currentName() {
    var p = location.pathname.split("/").pop() || "index.html";
    if (p === "post.html" || p === "project-detail.html") return "projects.html";
    return p;
  }

  function renderHeader(target) {
    if (!target) return;
    var cur = currentName();
    var navHtml = LINKS.map(function (link) {
      var isActive = link.href === cur;
      var cls = "nav-tab" + (isActive ? " is-active" : "");
      var aria = isActive ? ' aria-current="page"' : "";
      return (
        '<a href="' + link.href + '" class="' + cls + '"' + aria + ">" +
        '  <span class="tab-idx">' + link.code + "</span>" +
        "  <span>" + link.label + "</span>" +
        "</a>"
      );
    }).join("");

    target.innerHTML =
      '<header class="lab-masthead">' +
      '  <a href="index.html" class="brand-lockup">' +
      CHROME_EMBLEM_SVG +
      '    <span class="brand-text">' +
      '      <span class="brand-name">MATHASILV\'S LAB</span>' +
      '      <span class="brand-sub">EXPLORATION / SCIENCE / CODE</span>' +
      "    </span>" +
      "  </a>" +
      '  <nav class="top-nav" aria-label="Navegação principal">' +
      navHtml +
      "  </nav>" +
      "</header>";
  }

  function renderFooter(target) {
    if (!target) return;
    target.innerHTML =
      '<footer class="lab-footer">' +
      "  <span>MATHASILV'S LAB // 1999–2026</span>" +
      '  <div class="footer-links">' +
      '    <a href="index.html" class="silver-btn">INDEX</a>' +
      '    <a href="projects.html" class="silver-btn">POSTS</a>' +
      '    <a href="gallery.html" class="silver-btn">GALLERY</a>' +
      '    <a href="winamp.html" class="silver-btn">WINAMP</a>' +
      '    <a href="https://github.com/mathasilv" target="_blank" rel="noopener" class="silver-btn">GITHUB ↗</a>' +
      "  </div>" +
      "</footer>";
  }

  function auto() {
    var h = document.getElementById("site-header");
    if (h) renderHeader(h);
    var f = document.getElementById("site-footer");
    if (f) renderFooter(f);
  }

  var Site = window.Site || {};
  Site.renderHeader = renderHeader;
  Site.renderFooter = renderFooter;
  Site.NAV_LINKS = LINKS;
  window.Site = Site;

  if (document.readyState !== "loading") auto();
  else document.addEventListener("DOMContentLoaded", auto);
})();
