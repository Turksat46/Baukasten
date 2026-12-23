/* Hell/Dunkel. Wird im <head> geladen, damit die Seite nicht erst hell aufblitzt.
   Die Wahl liegt im Browser unter "theme" ("auto", "light" oder "dark") – derselbe
   Schlüssel, den die Django-Verwaltung unter /admin/ benutzt. So gilt eine Wahl überall. */
(function () {
  "use strict";
  var KEY = "theme";
  var MODES = ["auto", "light", "dark"];
  var root = document.documentElement;
  var media = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  var ruhig = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  var lauf = 0;

  function stored() {
    // Tafeln haben niemanden, der umschaltet: Dort gibt das Gerät das Erscheinungsbild vor (tafel.html).
    if (MODES.indexOf(root.dataset.themeFest) >= 0) return root.dataset.themeFest;
    try { var m = localStorage.getItem(KEY); return MODES.indexOf(m) >= 0 ? m : "auto"; }
    catch (e) { return "auto"; }
  }
  function isDark(mode) { return mode === "dark" || (mode === "auto" && !!media && media.matches); }

  function apply(mode) {
    root.dataset.theme = mode;
    root.dataset.dark = isDark(mode) ? "1" : "0";
    document.querySelectorAll("[data-theme-choice]").forEach(function (b) {
      var on = b.getAttribute("data-theme-choice") === mode;
      b.classList.toggle("current", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    document.querySelectorAll("[data-theme-toggle]").forEach(function (b) {
      var label = b.getAttribute("data-label-" + mode) || "";
      b.title = label; b.setAttribute("aria-label", label);
    });
  }
  // Sanfter Wechsel, nur wenn jemand aktiv umschaltet (beim Laden springt nichts, und andere
  // Tabs ziehen ohne Animation nach). Mit View Transitions breitet sich das neue Erscheinungsbild
  // als Kreis vom geklickten Knopf aus, sonst blenden die Farben kurz über. Wer im System
  // "Bewegung reduzieren" gewählt hat, bekommt den Wechsel sofort.
  function wechseln(mode, punkt) {
    var vorher = root.dataset.dark === "1";
    if (isDark(mode) === vorher || (ruhig && ruhig.matches) || document.visibilityState === "hidden") {
      apply(mode);
      return;
    }
    var nr = ++lauf;
    var ende = function () { if (nr === lauf) root.classList.remove("theme-wechsel", "theme-blende"); };

    if (document.startViewTransition) {
      root.classList.remove("theme-blende");
      root.classList.add("theme-wechsel");
      var vt;
      try { vt = document.startViewTransition(function () { apply(mode); }); }
      catch (e) { root.classList.remove("theme-wechsel"); apply(mode); return; }
      vt.ready.then(function () {
        var w = window.innerWidth, h = window.innerHeight;
        var x = punkt ? punkt.x : w / 2, y = punkt ? punkt.y : h / 2;
        var r = Math.hypot(Math.max(x, w - x), Math.max(y, h - y));
        root.animate(
          { clipPath: ["circle(0px at " + x + "px " + y + "px)", "circle(" + r + "px at " + x + "px " + y + "px)"] },
          { duration: 480, easing: "cubic-bezier(.4, 0, .2, 1)", pseudoElement: "::view-transition-new(root)" }
        );
      }).catch(function () { /* übersprungen, z. B. Tab im Hintergrund */ });
      vt.finished.then(ende, ende);
      return;
    }
    // Ohne View Transitions: Farben per CSS-Übergang (theme.css, .theme-blende).
    root.classList.remove("theme-wechsel");
    root.classList.add("theme-blende");
    apply(mode);
    setTimeout(ende, 400);
  }

  // Mittelpunkt des Knopfs, damit der Kreis auch bei Bedienung per Tastatur dort beginnt.
  function mitte(el) {
    var b = el && el.getBoundingClientRect && el.getBoundingClientRect();
    return b && (b.width || b.height) ? { x: b.left + b.width / 2, y: b.top + b.height / 2 } : null;
  }

  function set(mode, punkt) {
    try { localStorage.setItem(KEY, mode); } catch (e) { /* privater Modus */ }
    wechseln(mode, punkt);
  }

  apply(stored());
  if (media && media.addEventListener) media.addEventListener("change", function () { apply(stored()); });
  // Andere Tabs und eingebettete Seiten (Swagger) ziehen mit.
  window.addEventListener("storage", function (e) { if (e.key === KEY) apply(stored()); });

  document.addEventListener("click", function (e) {
    var toggle = e.target.closest && e.target.closest("[data-theme-toggle]");
    if (toggle) {
      // Reihenfolge wie in /admin/: Automatisch → Hell → Dunkel → Automatisch
      set(MODES[(MODES.indexOf(stored()) + 1) % MODES.length], mitte(toggle));
      return;
    }
    var choice = e.target.closest && e.target.closest("[data-theme-choice]");
    if (choice) set(choice.getAttribute("data-theme-choice"), mitte(choice));
  });
  document.addEventListener("DOMContentLoaded", function () { apply(stored()); });
  window.BaukastenTheme = { set: function (mode) { set(mode); }, get: stored };
})();
