// Diagramm-Tooltips: zeigen Beschriftung und Wert des Diagrammteils unter Maus, Finger oder Fokus.
//
// Markup (aus den Diagramm-Bausteinen):
//   data-tip="Beschriftung" data-tip-value="Wert mit Einheit" data-tip-note="Zusatz, z. B. Anteil"
//   data-tip-group (mit tabindex="0") auf dem Diagramm: Pfeiltasten wandern durch die Teile.
//
// - Maus/Stift: beim Überfahren, der Tooltip folgt dem Zeiger.
// - Touch: Tippen zeigt den Wert, Tippen daneben schließt. Liegt der Teil in einem Link
//   (Streudiagramm), folgt erst das zweite Tippen dem Link.
// - Tastatur: Fokus zeigt den Wert, Pfeiltasten/Pos1/Ende wechseln, Esc schließt.
//   Bildschirmleser hören den Wert über eine Live-Region.
// Ein vorhandenes title (natives Browser-Tooltip, Rückfall ohne JavaScript) wird beim ersten
// Anzeigen entfernt, damit nicht zwei Tooltips erscheinen. Alles läuft über Delegation am
// Dokument, also auch für Bausteine, die später nachgeladen werden.
(function () {
  "use strict";

  var tip = null;
  var live = null;
  var current = null;     // Element, dessen Wert gerade angezeigt wird
  var described = null;   // Element mit aria-describedby auf den Tooltip
  var pointerType = "mouse";
  var lastDown = 0;        // Zeitpunkt des letzten Drückens: Fokus durch Klick ist kein Tastaturfokus

  function setup() {
    if (tip) return;
    tip = document.createElement("div");
    tip.className = "chart-tip";
    tip.id = "chart-tip";
    tip.setAttribute("role", "tooltip");
    tip.hidden = true;
    live = document.createElement("div");
    live.className = "visually-hidden";
    live.setAttribute("aria-live", "polite");
    document.body.appendChild(tip);
    document.body.appendChild(live);
  }

  function itemOf(node) {
    return node && node.closest ? node.closest("[data-tip]") : null;
  }

  function text(el) {
    return ["data-tip", "data-tip-value", "data-tip-note"]
      .map(function (name) { return el.getAttribute(name) || ""; })
      .filter(Boolean).join(", ");
  }

  function stripNative(el) {
    if (el.hasAttribute("title")) el.removeAttribute("title");
    for (var i = 0; i < el.children.length; i++) {
      if (el.children[i].tagName.toLowerCase() === "title") { el.children[i].remove(); break; }
    }
  }

  function fill(el) {
    tip.textContent = "";
    [["data-tip", "chart-tip-label", "span"], ["data-tip-value", "chart-tip-value", "strong"],
     ["data-tip-note", "chart-tip-note", "span"]].forEach(function (part) {
      var value = el.getAttribute(part[0]);
      if (!value) return;
      var node = document.createElement(part[2]);
      node.className = part[1];
      node.textContent = value;
      tip.appendChild(node);
    });
  }

  // x/y: Ankerpunkt im Fenster (Zeiger oder Oberkante des Elements). Tooltip darüber, sonst darunter.
  function place(x, y) {
    var box = tip.getBoundingClientRect();
    var gap = 12;
    var left = Math.max(8, Math.min(x - box.width / 2, window.innerWidth - box.width - 8));
    var top = y - box.height - gap;
    if (top < 8) top = y + gap + 8;
    tip.style.transform = "translate(" + Math.round(left) + "px, " + Math.round(top) + "px)";
  }

  function anchorOf(el) {
    var r = el.getBoundingClientRect();
    return [r.left + r.width / 2, r.top];
  }

  function show(el, x, y) {
    setup();
    stripNative(el);
    if (current && current !== el) current.classList.remove("is-tip-active");
    current = el;
    el.classList.add("is-tip-active");
    fill(el);
    tip.hidden = false;
    if (x == null) { var a = anchorOf(el); x = a[0]; y = a[1]; }
    place(x, y);
  }

  function hide() {
    if (current) current.classList.remove("is-tip-active");
    current = null;
    if (described) { described.removeAttribute("aria-describedby"); described = null; }
    if (tip) tip.hidden = true;
  }

  function describe(el) {
    if (described && described !== el) described.removeAttribute("aria-describedby");
    described = el;
    el.setAttribute("aria-describedby", "chart-tip");
  }

  function groupItems(group) {
    return group.querySelectorAll("[data-tip]");
  }

  function showInGroup(group, index) {
    var items = groupItems(group);
    if (!items.length) return;
    index = Math.max(0, Math.min(items.length - 1, index));
    group.dataset.tipIndex = index;
    show(items[index]);
    describe(group);
    live.textContent = text(items[index]);
  }

  document.addEventListener("pointerdown", function (e) {
    pointerType = e.pointerType || "mouse";
    lastDown = Date.now();
  }, true);

  document.addEventListener("pointerover", function (e) {
    if (e.pointerType === "touch") return;
    var el = itemOf(e.target);
    if (el) show(el, e.clientX, e.clientY);
  });

  document.addEventListener("pointermove", function (e) {
    if (e.pointerType === "touch" || !current) return;
    if (itemOf(e.target) === current) place(e.clientX, e.clientY);
  });

  document.addEventListener("pointerout", function (e) {
    if (e.pointerType === "touch" || !current) return;
    if (itemOf(e.target) !== current || itemOf(e.relatedTarget) === current) return;
    if (current.contains(document.activeElement) || (described && described === document.activeElement)) return;
    hide();
  });

  // Tippen (Touch): Wert zeigen bzw. umschalten
  document.addEventListener("click", function (e) {
    if (pointerType !== "touch") return;
    var el = itemOf(e.target);
    if (!el) { hide(); return; }
    var link = el.closest("a");
    if (el !== current) {
      show(el, e.clientX, e.clientY);
      if (link) e.preventDefault();   // erstes Tippen zeigt den Wert, zweites folgt dem Link
    } else if (!link) {
      hide();
    }
  });

  document.addEventListener("focusin", function (e) {
    var target = e.target;
    if (Date.now() - lastDown < 400) return;   // Klick oder Tippen: das zeigt schon Zeiger bzw. Tippen
    if (target.hasAttribute && target.hasAttribute("data-tip-group")) {
      showInGroup(target, parseInt(target.dataset.tipIndex || "0", 10));
      return;
    }
    var el = itemOf(target);
    if (el) { show(el); describe(target); }
  });

  document.addEventListener("focusout", function (e) {
    if (described === e.target || itemOf(e.target) === current) hide();
  });

  document.addEventListener("keydown", function (e) {
    pointerType = "keyboard";
    if (e.key === "Escape" && current) { hide(); return; }
    var group = e.target.hasAttribute && e.target.hasAttribute("data-tip-group") ? e.target : null;
    if (!group) return;
    var index = parseInt(group.dataset.tipIndex || "0", 10);
    var last = groupItems(group).length - 1;
    var next = {ArrowRight: index + 1, ArrowDown: index + 1, ArrowLeft: index - 1, ArrowUp: index - 1,
                Home: 0, End: last}[e.key];
    if (next === undefined) return;
    e.preventDefault();
    showInGroup(group, next);
  });

  // Beim Scrollen oder Ändern der Fenstergröße stimmt die Position nicht mehr.
  window.addEventListener("scroll", function () { if (current) hide(); }, {capture: true, passive: true});
  window.addEventListener("resize", hide);
})();
