/* ==========================================================================
   assets/site.js — Helpers compartilhados + Lightbox com navegação Prev/Next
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

  function initLightbox() {
    var lb = document.getElementById("lightbox");
    if (!lb) return;
    var lbImg = lb.querySelector("#lightbox-img") || lb.querySelector("img");
    var lbInfo = lb.querySelector("#lightbox-info");
    var lbClose = lb.querySelector("#lightbox-close");
    var lbPrev = lb.querySelector("#lightbox-prev");
    var lbNext = lb.querySelector("#lightbox-next");
    var lbWin = lb.querySelector(".lightbox-window");

    var galleryNodes = [];
    var currentIdx = -1;

    function showItem(idx) {
      if (!galleryNodes.length) return;
      currentIdx = (idx + galleryNodes.length) % galleryNodes.length;
      var node = galleryNodes[currentIdx];
      var src = node.src;
      var cap = node.getAttribute("data-lightbox") || node.alt || "";
      if (lbImg) {
        lbImg.src = src;
        lbImg.alt = cap;
      }
      if (lbInfo) {
        var counter = galleryNodes.length > 1 ? " [" + (currentIdx + 1) + "/" + galleryNodes.length + "]" : "";
        lbInfo.textContent = (cap || "VISUAL ARCHIVE") + counter;
      }
      if (lbPrev) lbPrev.style.display = galleryNodes.length > 1 ? "inline-block" : "none";
      if (lbNext) lbNext.style.display = galleryNodes.length > 1 ? "inline-block" : "none";
    }

    function open(src, caption, clickedEl) {
      galleryNodes = Array.prototype.slice.call(document.querySelectorAll("img[data-lightbox]"));
      var idx = clickedEl ? galleryNodes.indexOf(clickedEl) : -1;
      if (idx >= 0) {
        showItem(idx);
      } else {
        if (lbImg) {
          lbImg.src = src;
          lbImg.alt = caption || "";
        }
        if (lbInfo) lbInfo.textContent = caption || "VISUAL ARCHIVE";
        if (lbPrev) lbPrev.style.display = "none";
        if (lbNext) lbNext.style.display = "none";
      }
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
    if (lbClose) lbClose.addEventListener("click", close);
    if (lbPrev) lbPrev.addEventListener("click", function () { showItem(currentIdx - 1); });
    if (lbNext) lbNext.addEventListener("click", function () { showItem(currentIdx + 1); });

    document.addEventListener("keydown", function (e) {
      if (lb.style.display !== "flex") return;
      if (e.key === "Escape") close();
      else if (e.key === "ArrowLeft" && galleryNodes.length > 1) showItem(currentIdx - 1);
      else if (e.key === "ArrowRight" && galleryNodes.length > 1) showItem(currentIdx + 1);
    });

    document.addEventListener("click", function (e) {
      var t = e.target.closest("img[data-lightbox]");
      if (!t) return;
      e.preventDefault();
      open(t.src, t.getAttribute("data-lightbox") || t.alt || "", t);
    });
  }

  var Site = window.Site || {};
  Site.esc = esc;
  Site.initLightbox = initLightbox;
  Site.init = function () {
    initLightbox();
  };

  window.Site = Site;
  if (document.readyState !== "loading") Site.init();
  else document.addEventListener("DOMContentLoaded", Site.init);
})();
