/* ==========================================================================
   MATHASILV's LAB — JS compartilhado (Chromecore / Y2K)
   Expõe window.Site com helpers usados pelas páginas.
   ========================================================================== */
(function () {
  "use strict";

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "\x26amp;")
      .replace(/</g, "\x26lt;")
      .replace(/>/g, "\x26gt;")
      .replace(/"/g, "\x26quot;")
      .replace(/'/g, "\x26#39;");
  }

  function initFooterDates() {
    var lm = document.getElementById("last-mod");
    if (lm) lm.textContent = document.lastModified;
    var md = document.getElementById("marquee-date");
    if (md) md.textContent = new Date().toLocaleDateString("pt-BR").toUpperCase();
  }

  function initClock() {
    var el = document.getElementById("os-clock");
    if (!el) return;
    function tick() {
      var now = new Date();
      var hh = String(now.getHours()).padStart(2, "0");
      var mm = String(now.getMinutes()).padStart(2, "0");
      var ss = String(now.getSeconds()).padStart(2, "0");
      el.textContent = hh + ":" + mm + ":" + ss;
    }
    tick();
    setInterval(tick, 1000);
  }

  function initLightbox() {
    var lb = document.getElementById("lightbox");
    if (!lb) return;
    var lbImg = lb.querySelector("#lightbox-img") || lb.querySelector("img");
    var lbInfo = lb.querySelector("#lightbox-info");
    var lbClose = lb.querySelector("#lightbox-close");
    var lbWin = lb.querySelector(".lightbox-window");

    function open(src, caption) {
      if (lbImg) {
        lbImg.src = src;
        lbImg.alt = caption || "Preview";
      }
      if (lbInfo) lbInfo.textContent = caption || "VISUAL ARCHIVE";
      lb.style.display = "flex";
    }

    function close() {
      lb.style.display = "none";
    }

    window.Site = window.Site || {};
    window.Site.openLightbox = open;
    window.Site.closeLightbox = close;

    lb.addEventListener("click", function (e) {
      if (e.target === lb) close();
    });
    if (lbWin) {
      lbWin.addEventListener("click", function (e) {
        e.stopPropagation();
      });
    }
    if (lbClose) {
      lbClose.addEventListener("click", close);
    }

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });

    document.addEventListener("click", function (e) {
      var t = e.target.closest("img[data-lightbox]");
      if (!t) return;
      e.preventDefault();
      open(t.src, t.getAttribute("data-lightbox") || t.alt || "");
    });
  }

  var Site = window.Site || {};
  Site.esc = esc;
  Site.initFooterDates = initFooterDates;
  Site.initClock = initClock;
  Site.initLightbox = initLightbox;
  Site.init = function () {
    initFooterDates();
    initClock();
    initLightbox();
  };

  window.Site = Site;
  if (document.readyState !== "loading") Site.init();
  else document.addEventListener("DOMContentLoaded", Site.init);
})();
