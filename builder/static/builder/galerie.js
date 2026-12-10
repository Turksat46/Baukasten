// Baustein-Galerie: Suchfeld blendet Bausteine aus, die nicht passen (Name, Schlüssel, Hinweis).
// Ohne JavaScript bleibt einfach alles sichtbar.
(function () {
  "use strict";
  var input = document.querySelector("[data-gallery-filter]");
  if (!input) return;
  var empty = document.querySelector("[data-gallery-empty]");
  input.addEventListener("input", function () {
    var q = input.value.trim().toLowerCase();
    var any = false;
    document.querySelectorAll("[data-gallery-group]").forEach(function (group) {
      var shown = 0;
      group.querySelectorAll("[data-gallery-text]").forEach(function (item) {
        var hit = !q || item.getAttribute("data-gallery-text").indexOf(q) !== -1;
        item.hidden = !hit;
        if (hit) shown++;
      });
      group.hidden = shown === 0;
      if (shown) any = true;
    });
    if (empty) {
      empty.hidden = any;
      // Treffer sollen oben sichtbar sein, auch wenn man vorher weit unten war
      var top = empty.getBoundingClientRect().top + window.scrollY - input.closest(".gallery-bar").offsetHeight - 70;
      if (window.scrollY > top) window.scrollTo(0, Math.max(0, top));
    }
  });
})();
