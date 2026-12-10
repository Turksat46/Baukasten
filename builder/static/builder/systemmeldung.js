// Systemmeldungen (Band unter der Kopfzeile): pro Person wegklickbar, gemerkt im Browser (localStorage).
// Die Kennung enthält den Zeitpunkt der letzten Änderung: Bearbeitet jemand die Meldung, erscheint sie wieder.
// Läuft direkt nach dem Band (ohne defer), damit Weggeklicktes beim Laden nicht kurz aufblitzt.
(function () {
  "use strict";
  var box = document.currentScript && document.currentScript.previousElementSibling;
  if (!box || !box.classList.contains("sysmeldungen")) box = document.querySelector(".sysmeldungen");
  if (!box) return;
  var key = "baukasten-meldungen-weg:" + (box.dataset.user || "");

  function load() {
    try { return JSON.parse(window.localStorage.getItem(key) || "[]"); } catch (e) { return []; }
  }
  function save(list) {
    try { window.localStorage.setItem(key, JSON.stringify(list.slice(-50))); } catch (e) { /* ohne Speicher: nur für diese Seite */ }
  }

  var hidden = load();
  box.querySelectorAll("[data-sysmeldung]").forEach(function (el) {
    if (el.querySelector("[data-sysmeldung-close]") && hidden.indexOf(el.dataset.sysmeldung) !== -1) el.remove();
  });
  if (!box.querySelector("[data-sysmeldung]")) { box.hidden = true; return; }

  box.addEventListener("click", function (ev) {
    var btn = ev.target.closest("[data-sysmeldung-close]");
    if (!btn) return;
    var el = btn.closest("[data-sysmeldung]");
    var list = load();
    if (list.indexOf(el.dataset.sysmeldung) === -1) list.push(el.dataset.sysmeldung);
    save(list);
    el.remove();
    if (!box.querySelector("[data-sysmeldung]")) box.hidden = true;
  });
})();
