// Startseite: Suche über Apps und Seiten, Favoriten-Stern und angepinnte Widgets asynchron nachladen.
(function () {
  var gettext = window.gettext || function (text) { return text; };
  // Suche über Apps und Seiten: filtert die Kacheln und zeigt Treffer als Liste (Pfeiltasten, Enter).
  // Strg+K oder „/“ springt ins Feld, von anderen Seiten aus über /?suche (menu.js).
  var input = document.getElementById("app-search");
  if (input) {
    var tiles = document.querySelectorAll(".tiles .tile-wrap");
    var empty = document.getElementById("app-search-empty");
    var list = document.getElementById("home-search-results");
    var indexEl = document.getElementById("home-search-index");
    var index = [];
    try { index = JSON.parse(indexEl ? indexEl.textContent : "[]"); } catch (e) { index = []; }
    var hits = [], active = -1;

    function norm(text) { return (text || "").toLowerCase(); }
    // Nur Pfade dieser Anwendung als Ziel (nie javascript: o. Ä.); der Index kommt vom Server
    function safeUrl(url) {
      url = String(url || "");
      return /^\/(?![\/\\])/.test(url) ? new URL(url, window.location.origin).pathname : "/";
    }
    function words() { return norm(input.value).trim().split(/\s+/).filter(Boolean); }

    function filterTiles(ws) {
      var shown = 0;
      tiles.forEach(function (tile) {
        var text = tile.getAttribute("data-search") || "";
        var match = ws.every(function (w) { return text.indexOf(w) !== -1; });
        tile.hidden = !match;
        if (match) shown++;
      });
      if (empty) empty.hidden = shown > 0;
    }

    function markText(el, text, ws) {
      // Treffer hervorheben, ohne HTML aus den Daten zu übernehmen
      var lower = norm(text), pos = 0, ranges = [];
      ws.forEach(function (w) { var i = lower.indexOf(w); if (i !== -1) ranges.push([i, i + w.length]); });
      ranges.sort(function (a, b) { return a[0] - b[0]; });
      ranges.forEach(function (r) {
        if (r[0] < pos) return;
        el.appendChild(document.createTextNode(text.slice(pos, r[0])));
        var m = document.createElement("mark"); m.textContent = text.slice(r[0], r[1]); el.appendChild(m);
        pos = r[1];
      });
      el.appendChild(document.createTextNode(text.slice(pos)));
    }

    function close() { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); active = -1; }

    function highlight(i) {
      var opts = list.querySelectorAll("[role=option]");
      opts.forEach(function (el, n) { el.setAttribute("aria-selected", n === i ? "true" : "false"); });
      active = i;
      if (opts[i]) { input.setAttribute("aria-activedescendant", opts[i].id); opts[i].scrollIntoView({block: "nearest"}); }
    }

    function render(ws) {
      list.replaceChildren();
      if (!ws.length) { close(); return; }
      hits = index.filter(function (item) {
        var hay = norm(item.t + " " + (item.a || "") + " " + (item.d || ""));
        return ws.every(function (w) { return hay.indexOf(w) !== -1; });
      }).sort(function (a, b) {  // Titel-Treffer und Apps zuerst
        var at = ws.every(function (w) { return norm(a.t).indexOf(w) !== -1; }) ? 0 : 1;
        var bt = ws.every(function (w) { return norm(b.t).indexOf(w) !== -1; }) ? 0 : 1;
        return at - bt || (a.k === "app" ? 0 : 1) - (b.k === "app" ? 0 : 1);
      }).slice(0, 12);
      if (!hits.length) {
        var li = document.createElement("li");
        li.className = "home-search-empty muted small";
        li.textContent = gettext("Nichts gefunden.");
        list.appendChild(li);
      }
      hits.forEach(function (item, n) {
        var li = document.createElement("li");
        li.id = "home-hit-" + n; li.setAttribute("role", "option"); li.setAttribute("aria-selected", "false");
        var a = document.createElement("a"); a.href = safeUrl(item.u); a.tabIndex = -1;
        var icon = document.createElement("span"); icon.className = "hit-icon"; icon.setAttribute("aria-hidden", "true"); icon.textContent = item.i || "";
        var text = document.createElement("span"); text.className = "hit-text";
        var title = document.createElement("strong"); markText(title, item.t, ws); text.appendChild(title);
        var sub = item.k === "seite" ? item.a : item.d;
        if (sub) { var s = document.createElement("span"); s.className = "muted small"; s.textContent = sub; text.appendChild(s); }
        var kind = document.createElement("span"); kind.className = "hit-kind badge";
        kind.textContent = item.k === "app" ? gettext("App") : gettext("Seite");
        a.append(icon, text, kind); li.appendChild(a); list.appendChild(li);
      });
      list.hidden = false; input.setAttribute("aria-expanded", "true");
      highlight(hits.length ? 0 : -1);
    }

    input.addEventListener("input", function () { var ws = words(); filterTiles(ws); render(ws); });
    input.addEventListener("focus", function () { if (input.value) render(words()); });
    input.addEventListener("keydown", function (ev) {
      if (ev.key === "ArrowDown" && hits.length) { ev.preventDefault(); highlight((active + 1) % hits.length); }
      else if (ev.key === "ArrowUp" && hits.length) { ev.preventDefault(); highlight((active - 1 + hits.length) % hits.length); }
      else if (ev.key === "Enter" && active >= 0 && hits[active]) { ev.preventDefault(); window.location.assign(safeUrl(hits[active].u)); }
      else if (ev.key === "Escape") { if (!list.hidden) { ev.preventDefault(); close(); } else { input.value = ""; filterTiles([]); } }
    });
    document.addEventListener("click", function (ev) { if (!ev.target.closest("[data-home-search]")) close(); });
    document.addEventListener("keydown", function (ev) {
      var typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement && document.activeElement.tagName || "")
        || (document.activeElement && document.activeElement.isContentEditable);
      if (document.querySelector("dialog[open]")) return;  // offenes Fenster: Suche liegt dahinter
      if (((ev.ctrlKey || ev.metaKey) && norm(ev.key) === "k") || (ev.key === "/" && !typing)) {
        ev.preventDefault(); input.focus(); input.select();
      }
    });
    if (/[?&]suche\b/.test(window.location.search)) input.focus();
  }

  // Badge „Neu“ beim Öffnen gleich wegnehmen. Bei „Zurück“ zeigt der Browser die alte Seite aus seinem
  // Speicher, dort stünde es sonst noch; deshalb merkt sich der Tab die geöffneten Apps.
  var opened = [];
  try { opened = JSON.parse(sessionStorage.getItem("baukasten-neu-geoeffnet") || "[]"); } catch (e) { opened = []; }
  var nav = window.performance && performance.getEntriesByType && performance.getEntriesByType("navigation")[0];
  var isBack = !!nav && nav.type === "back_forward";
  document.querySelectorAll(".tile [data-new]").forEach(function (badge) {
    var tile = badge.closest(".tile"), url = tile.getAttribute("href");
    if (isBack && opened.indexOf(url) !== -1) { badge.remove(); return; }
    tile.addEventListener("click", function () {
      badge.remove();
      opened.push(url);
      try { sessionStorage.setItem("baukasten-neu-geoeffnet", JSON.stringify(opened)); } catch (e) { /* ohne Speicher: bis zum Neuladen */ }
    });
  });

  // Stern auf der Kachel: ohne Neuladen umschalten (ohne JavaScript schickt das Formular ab)
  document.querySelectorAll(".tile-fav-form").forEach(function (form) {
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var btn = form.querySelector("[data-fav]");
      fetch(form.action, {method: "POST", body: new FormData(form), credentials: "same-origin",
                          headers: {"Accept": "application/json"}})
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (data) {
          btn.classList.toggle("is-fav", data.favorite);
          btn.setAttribute("aria-pressed", data.favorite ? "true" : "false");
          btn.title = data.favorite ? gettext("Aus den Favoriten nehmen") : gettext("Zu den Favoriten");
        })
        .catch(function () { form.submit(); });
    });
  });

  function load(box, url, attempt) {
    fetch(url, {credentials: "same-origin"})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (html) {
        if (html.trim()) box.innerHTML = html;  // vom Server erzeugt und maskiert
        else note(box, gettext("Keine Vorschau"));
        // Läuft die Abfrage des Bausteins noch, meldet der Server „wird geladen“ (data-pending):
        // nach ein paar Sekunden erneut fragen, höchstens 20-mal.
        var pending = box.querySelector("[data-pending]");
        var wait = pending ? parseInt(pending.getAttribute("data-pending"), 10) || 2 : 0;
        if (wait && (attempt || 0) < 20) setTimeout(function () { load(box, url, (attempt || 0) + 1); }, wait * 1000);
      })
      .catch(function () { note(box, gettext("Konnte nicht geladen werden.")); });
  }

  function note(box, text) {
    var span = document.createElement("span");
    span.className = "muted small";
    span.textContent = text;
    box.replaceChildren(span);
  }

  document.querySelectorAll("[data-widget-url]").forEach(function (box) {
    load(box, box.dataset.widgetUrl);
  });

  // Widget-Auswahl als Sheet (wie unter Android): je App aufklappbar, Vorschau erst beim Aufklappen.
  var sheet = document.getElementById("widget-sheet");
  if (!sheet) return;
  var opener = document.querySelector("[data-widget-sheet-open]");
  var search = sheet.querySelector(".widget-sheet-search");
  var groups = sheet.querySelectorAll("[data-widget-app]");
  var emptyNote = sheet.querySelector("[data-widget-sheet-empty]");

  function loadPreviews(group) {
    group.querySelectorAll("[data-preview-url]").forEach(function (box) {
      if (box.dataset.loaded) return;
      box.dataset.loaded = "1";
      load(box, box.dataset.previewUrl);
    });
  }

  groups.forEach(function (group) {
    group.addEventListener("toggle", function () { if (group.open) loadPreviews(group); });
  });

  if (opener) {
    opener.addEventListener("click", function () {
      if (groups.length === 1) { groups[0].open = true; loadPreviews(groups[0]); }
      if (typeof sheet.showModal === "function") sheet.showModal(); else sheet.setAttribute("open", "");
      document.documentElement.classList.add("sheet-open");  // Seite dahinter scrollt nicht mit
      sheet.scrollTop = 0;
      // Mit Maus direkt ins Suchfeld; am Handy nicht, sonst klappt sofort die Tastatur auf.
      if (search && window.matchMedia("(hover: hover)").matches) search.focus({preventScroll: true});
    });
  }
  sheet.addEventListener("close", function () {
    document.documentElement.classList.remove("sheet-open");
    if (opener) opener.focus();
  });
  sheet.querySelectorAll("[data-widget-sheet-close]").forEach(function (b) {
    b.addEventListener("click", function () { sheet.close(); });
  });
  // Klick auf den abgedunkelten Hintergrund schließt das Sheet.
  sheet.addEventListener("click", function (e) { if (e.target === sheet) sheet.close(); });

  if (search) {
    search.addEventListener("input", function () {
      var words = search.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
      var total = 0;
      groups.forEach(function (group) {
        var shown = 0;
        group.querySelectorAll(".widget-option").forEach(function (opt) {
          var text = opt.getAttribute("data-search") || "";
          var match = words.every(function (w) { return text.indexOf(w) !== -1; });
          opt.hidden = !match;
          if (match) shown++;
        });
        group.hidden = shown === 0;
        if (words.length && shown) { group.open = true; loadPreviews(group); }
        total += shown;
      });
      if (emptyNote) emptyNote.hidden = total > 0;
    });
  }
})();

// Widgets anordnen: Reihenfolge (Ziehen mit der Maus oder Pfeil-Buttons) und Breite ändern.
// Gespeichert wird erst mit „Fertig“; „Abbrechen“ stellt den Zustand von vorher wieder her.
(function () {
  var gettext = window.gettext || function (text) { return text; };
  var grid = document.querySelector("[data-widget-grid]");
  var toggle = document.querySelector("[data-widget-arrange]");
  var bar = document.querySelector("[data-widget-arrange-bar]");
  if (!grid || !toggle || !bar) return;
  var status = bar.querySelector("[data-widget-status]");
  var hint = status ? status.textContent : "";
  var WIDTHS = ["4", "6", "8", "12"];
  var before = [];
  var dragged = null;

  function cards() { return Array.prototype.slice.call(grid.querySelectorAll("[data-widget-id]")); }

  function setWidth(card, width) {
    WIDTHS.forEach(function (w) { card.classList.remove("col-" + w); });
    card.classList.add("col-" + width);
    card.dataset.width = String(width);
    card.querySelectorAll("[data-size]").forEach(function (b) {
      b.setAttribute("aria-pressed", b.dataset.size === String(width) ? "true" : "false");
    });
  }

  function say(text) { if (status) status.textContent = text; }

  function setArranging(on) {
    grid.classList.toggle("is-arranging", on);
    toggle.hidden = on;
    bar.hidden = !on;
    cards().forEach(function (card) {
      card.draggable = on;
      var tools = card.querySelector(".home-widget-tools");
      if (tools) tools.hidden = !on;
    });
    if (on) {
      before = cards().map(function (card) { return {card: card, width: card.dataset.width}; });
      say(hint);
      var first = grid.querySelector("[data-move]");
      if (first) first.focus();
    } else {
      toggle.focus();
    }
  }

  function csrf() {
    var input = document.querySelector("input[name=csrfmiddlewaretoken]");
    return input ? input.value : "";
  }

  toggle.addEventListener("click", function () { setArranging(true); });

  bar.querySelector("[data-widget-cancel]").addEventListener("click", function () {
    before.forEach(function (s) { grid.appendChild(s.card); setWidth(s.card, s.width); });
    setArranging(false);
  });

  bar.querySelector("[data-widget-save]").addEventListener("click", function () {
    var button = this;
    var widgets = cards().map(function (card) {
      return {id: parseInt(card.dataset.widgetId, 10), width: parseInt(card.dataset.width, 10)};
    });
    button.disabled = true;
    fetch(grid.dataset.saveUrl, {
      method: "POST", credentials: "same-origin",
      headers: {"Content-Type": "application/json", "X-CSRFToken": csrf()},
      body: JSON.stringify({widgets: widgets})
    })
      .then(function (r) { if (!r.ok) throw new Error(r.status); setArranging(false); })
      .catch(function () { say(gettext("Konnte nicht gespeichert werden. Bitte noch einmal versuchen.")); })
      .then(function () { button.disabled = false; });
  });

  grid.addEventListener("click", function (e) {
    if (!grid.classList.contains("is-arranging")) return;
    var button = e.target.closest("[data-move], [data-size]");
    if (!button) return;
    var card = button.closest("[data-widget-id]");
    if (button.dataset.size) {
      setWidth(card, button.dataset.size);
      say(button.getAttribute("aria-label"));
      return;
    }
    var list = cards();
    var target = list[list.indexOf(card) + parseInt(button.dataset.move, 10)];
    if (!target) return;
    grid.insertBefore(card, button.dataset.move === "-1" ? target : target.nextSibling);
    button.focus();
    say(gettext("Position %(n)s von %(total)s")
      .replace("%(n)s", cards().indexOf(card) + 1).replace("%(total)s", list.length));
  });

  // Ziehen mit der Maus: Das Widget rutscht vor oder hinter die Karte unter dem Mauszeiger.
  grid.addEventListener("dragstart", function (e) {
    var card = e.target.closest && e.target.closest("[data-widget-id]");
    if (!card || !grid.classList.contains("is-arranging")) return;
    dragged = card;
    card.classList.add("is-dragged");
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", card.dataset.widgetId);
  });
  grid.addEventListener("dragover", function (e) {
    if (!dragged) return;
    e.preventDefault();
    var over = e.target.closest("[data-widget-id]");
    if (!over || over === dragged) return;
    var rect = over.getBoundingClientRect();
    grid.insertBefore(dragged, e.clientX > rect.left + rect.width / 2 ? over.nextSibling : over);
  });
  grid.addEventListener("drop", function (e) { if (dragged) e.preventDefault(); });
  grid.addEventListener("dragend", function () {
    if (dragged) dragged.classList.remove("is-dragged");
    dragged = null;
  });
})();

// „Neue App bauen“: Anlege-Fenster direkt auf der Startseite. Ohne JavaScript bleibt es beim Link
// in den Designer. Das Formular schickt an die Designer-Übersicht; die leitet in die neue App weiter
// und zeigt bei Fehlern das Formular dort mit Hinweisen.
(function () {
  var gettext = window.gettext || function (text) { return text; };
  var sheet = document.getElementById("new-app-sheet");
  var opener = document.querySelector("[data-new-app-open]");
  if (!sheet || !opener || typeof sheet.showModal !== "function") return;
  var nameInput = sheet.querySelector("input[name='name']");

  opener.addEventListener("click", function (e) {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.button === 1) return;  // neuer Tab: Link wie gehabt
    e.preventDefault();
    sheet.showModal();
    document.documentElement.classList.add("sheet-open");
    if (nameInput) { nameInput.focus(); nameInput.select(); }
  });
  sheet.addEventListener("close", function () {
    document.documentElement.classList.remove("sheet-open");
    var f = sheet.querySelector("form");
    if (f) f.reset();  // beim nächsten Öffnen wieder leer (bzw. mit der Vorbelegung der Einführung)
    opener.focus();
  });
  sheet.querySelectorAll("[data-new-app-close]").forEach(function (b) {
    b.addEventListener("click", function () { sheet.close(); });
  });
  // Klick auf den Hintergrund schließt nur, solange noch nichts eingetippt ist.
  sheet.addEventListener("click", function (e) {
    if (e.target === sheet && (!nameInput || nameInput.value === nameInput.defaultValue)) sheet.close();
  });
  // Doppelklick auf „App anlegen“ legt nicht zwei Apps an.
  var form = sheet.querySelector("form");
  if (form) {
    form.addEventListener("submit", function () {
      var button = form.querySelector("button:not([type='button'])");
      if (button) setTimeout(function () { button.disabled = true; button.textContent = gettext("Wird angelegt …"); }, 0);
    });
    // Mit „Zurück“ aus dem Browser-Cache: Knopf wieder benutzbar machen.
    var submitButton = form.querySelector("button:not([type='button'])");
    var submitLabel = submitButton ? submitButton.textContent : "";
    window.addEventListener("pageshow", function (ev) {
      if (ev.persisted && submitButton) { submitButton.disabled = false; submitButton.textContent = submitLabel; }
    });
  }
})();
