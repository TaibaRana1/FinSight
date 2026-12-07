/* FinSight shared helpers — tiny, dependency-free, used by all pages. */
(function () {
  "use strict";

  const FS = (window.FS = window.FS || {});

  /* ---- toast -------------------------------------------------------- */
  let toastEl = null;
  let toastTimer = null;

  FS.toast = function (message, tone) {
    if (!toastEl) {
      toastEl = document.createElement("div");
      toastEl.className = "fs-toast";
      toastEl.setAttribute("role", "status");
      toastEl.setAttribute("aria-live", "polite");
      document.body.appendChild(toastEl);
    }
    toastEl.textContent = message;
    toastEl.classList.remove("fs-toast--ok", "fs-toast--error");
    if (tone === "ok" || tone === "error") toastEl.classList.add("fs-toast--" + tone);
    // force reflow so consecutive toasts re-animate
    void toastEl.offsetWidth;
    toastEl.classList.add("fs-toast--show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("fs-toast--show"), 4200);
  };

  /* ---- modal -------------------------------------------------------- */
  FS.openModal = function (title, bodyHtml) {
    let overlay = document.getElementById("fs-modal");
    if (!overlay) {
      overlay = document.createElement("div");
      overlay.id = "fs-modal";
      overlay.className = "fs-modal";
      overlay.innerHTML =
        '<div class="fs-modal__card" role="dialog" aria-modal="true">' +
        '<div class="fs-modal__head"><h3 class="fs-modal__title"></h3>' +
        '<button type="button" class="fs-modal__close" aria-label="Close">&#10005;</button></div>' +
        '<div class="fs-modal__body fs-scroll"></div></div>';
      document.body.appendChild(overlay);
      overlay.addEventListener("click", (e) => {
        if (e.target === overlay) FS.closeModal();
      });
      overlay.querySelector(".fs-modal__close").addEventListener("click", FS.closeModal);
      document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") FS.closeModal();
      });
    }
    overlay.querySelector(".fs-modal__title").textContent = title;
    overlay.querySelector(".fs-modal__body").innerHTML = bodyHtml;
    overlay.classList.add("is-open");
  };

  FS.closeModal = function () {
    const overlay = document.getElementById("fs-modal");
    if (overlay) overlay.classList.remove("is-open");
  };

  /* ---- formatters ---------------------------------------------------- */
  FS.fmtMoney = function (n) {
    const v = Number(n) || 0;
    return "$" + (Number.isInteger(v) ? v.toLocaleString("en-US") : v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
  };

  FS.fmtNum = function (n, decimals) {
    const v = Number(n) || 0;
    return v.toLocaleString("en-US", decimals == null ? {} : { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
  };

  FS.esc = function (s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  };
})();
