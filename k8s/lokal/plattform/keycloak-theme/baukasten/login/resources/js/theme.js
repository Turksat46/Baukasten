// Erscheinungsbild umschalten: automatisch -> hell -> dunkel (wie im Baukasten, gespeichert unter "theme").
(function () {
  var order = ["auto", "light", "dark"];
  function current() { try { return localStorage.getItem("theme") || "auto"; } catch (e) { return "auto"; } }
  function apply(mode) {
    var root = document.documentElement;
    if (mode === "auto") root.removeAttribute("data-theme"); else root.setAttribute("data-theme", mode);
    var btn = document.querySelector("[data-theme-toggle]");
    if (btn) { btn.dataset.mode = mode; btn.setAttribute("aria-label", btn.dataset["label" + mode[0].toUpperCase() + mode.slice(1)] || ""); btn.title = btn.getAttribute("aria-label"); }
  }
  document.addEventListener("DOMContentLoaded", function () {
    apply(current());
    var btn = document.querySelector("[data-theme-toggle]");
    if (!btn) return;
    btn.addEventListener("click", function () {
      var next = order[(order.indexOf(current()) + 1) % order.length];
      try { if (next === "auto") localStorage.removeItem("theme"); else localStorage.setItem("theme", next); } catch (e) {}
      document.documentElement.classList.add("bk-switching");
      apply(next);
      setTimeout(function () { document.documentElement.classList.remove("bk-switching"); }, 350);
    });
  });
})();
