/* ==========================================================================
   assets/nav.js — injeta o módulo COMMAND (sidebar) no estilo Chromecore.
   Uso: <div id="site-nav"></div> + <script src="assets/nav.js"></script>
   ========================================================================== */
(function () {
  "use strict";

  var LINKS = [
    { href: "index.html",    label: "HOME",    code: "01" },
    { href: "projects.html", label: "POSTS",   code: "02" },
    { href: "gallery.html",  label: "PHOTOS",  code: "03" },
    { href: "mailto:msouza449@gmail.com", label: "CONTACT", code: "04" }
  ];

  function currentName() {
    var p = location.pathname.split("/").pop() || "index.html";
    if (p === "post.html" || p === "project-detail.html") return "projects.html";
    return p;
  }

  function navBtn(link) {
    var cur = currentName();
    var isActive = link.href === cur;
    var cls = "nav-btn" + (isActive ? " is-active" : "");
    var aria = isActive ? ' aria-current="page"' : "";
    return (
      '<a href="' + link.href + '" class="' + cls + '"' + aria + ">" +
      "  <span>" + link.label + "</span>" +
      '  <span class="nav-code">' + link.code + "</span>" +
      '  <span class="nav-led" aria-hidden="true"></span>' +
      "</a>"
    );
  }

  function renderNav(target) {
    if (!target) return;
    target.innerHTML =
      '<nav class="chrome-module" aria-label="Navegação principal">' +
      '  <div class="module-bar">' +
      '    <h3 class="module-title">COMMAND</h3>' +
      '    <span class="vent-grooves" aria-hidden="true"><span></span><span></span><span></span></span>' +
      "  </div>" +
      '  <div class="nav-stack">' +
      LINKS.map(navBtn).join("") +
      "  </div>" +
      "</nav>";
  }

  function auto() {
    var t = document.getElementById("site-nav");
    if (t) renderNav(t);
  }

  var Site = window.Site || {};
  Site.renderNav = renderNav;
  Site.NAV_LINKS = LINKS;
  window.Site = Site;

  if (document.readyState !== "loading") auto();
  else document.addEventListener("DOMContentLoaded", auto);
})();
