// Mac-style app windows between pages (cross-document View Transitions, Chrome/Edge 126+).
// Loaded as a classic script in <head> so it sees `pagereveal` before the first frame.
// Opening: the clicked icon is named "app-window" (common.js openApp) and grows into the new page's <main>.
// Closing: back on the dashboard, the page shrinks into the icon of the app it came from.
(function () {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  var APP_OF = { "/record.html": "/customers.html", "/call.html": "/customers.html" };
  window.addEventListener("pagereveal", function (e) {
    if (!e.viewTransition) return;
    var here = location.pathname;
    if (here !== "/" && here !== "/index.html") return;
    var from = "";
    try { from = new URL(document.referrer).pathname; } catch (err) { return; }
    from = APP_OF[from] || from;
    var icon = document.querySelector('[data-app="' + from.replace(/"/g, "") + '"] .app-icon');
    if (!icon) return;
    icon.style.viewTransitionName = "app-window";
    document.documentElement.dataset.vt = "close";
    e.viewTransition.finished.finally(function () {
      icon.style.viewTransitionName = "";
      delete document.documentElement.dataset.vt;
    });
  });
})();
