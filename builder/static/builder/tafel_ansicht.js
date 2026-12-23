// „Tafel-Modus“ auf einer normalen Seite: blendet Kopf- und Fußzeile aus und schaltet auf Vollbild.
// Die Adresse bekommt ?ansicht=tafel, damit sich die Ansicht als Lesezeichen speichern lässt.
(function () {
  "use strict";
  var an = document.querySelector("[data-tafel-an]"), aus = document.querySelector("[data-tafel-aus]");
  if (!an || !aus) return;

  function setze(ein) {
    document.body.classList.toggle("tafel-ansicht", ein);
    var url = new URL(window.location.href);
    if (ein) url.searchParams.set("ansicht", "tafel"); else url.searchParams.delete("ansicht");
    window.history.replaceState(window.history.state, "", url);
  }
  an.addEventListener("click", function (e) {
    e.preventDefault();
    setze(true);
    var root = document.documentElement;
    if (root.requestFullscreen) root.requestFullscreen().catch(function () { /* ohne Vollbild weiter */ });
  });
  aus.addEventListener("click", function (e) {
    e.preventDefault();
    setze(false);
    if (document.fullscreenElement) document.exitFullscreen();
  });
  // Esc beendet das Vollbild: dann auch den Tafel-Modus
  document.addEventListener("fullscreenchange", function () { if (!document.fullscreenElement) setze(false); });
})();
