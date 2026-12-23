// Seiten-Designer: Bausteine per Drag-and-drop anordnen und einstellen.
// Der Zustand ist die Liste "layout"; gespeichert wird sie als JSON.
// Die Arbeitsfläche zeigt jeden Baustein so, wie der Server ihn rendert (Vorschau-Adresse).
(function () {
  "use strict";

  var cfg = JSON.parse(document.getElementById("designer-config").textContent);
  var root = document.getElementById("designer");
  var canvas = document.getElementById("canvas");
  var palette = document.getElementById("palette");
  var search = document.getElementById("palette-search");
  var propsEl = document.getElementById("props");
  var statusEl = document.getElementById("status");
  var titleEl = document.getElementById("page-title");
  var navEl = document.getElementById("page-nav");
  var publicEl = document.getElementById("page-public");
  var ownerOnlyEl = document.getElementById("page-owner-only");
  var switchEl = document.getElementById("page-switch");
  var displayEl = document.getElementById("page-display");
  var publicNote = document.getElementById("public-note");
  var conflictNote = document.getElementById("conflict-note");
  var conflictText = conflictNote ? conflictNote.querySelector("[data-conflict-text]") : null;
  var conflictReload = document.getElementById("conflict-reload");
  var updateNote = document.getElementById("update-note");

  // Symbole der Bausteine (Linienzeichnungen, 24er Raster)
  var ICONS = {
    embed: "M4 5h16v14H4zM4 9h16M8 13l3 3-3 3M13 19h3",
    heading: "M5 6v12M12 6v12M5 12h7M16 11l3-2v9",
    text: "M5 7h14M5 12h14M5 17h9",
    notice: "M12 3a9 9 0 100 18 9 9 0 000-18zM12 11v6M12 7.4v.2",
    image: "M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4M15.5 9.5h.01",
    greeting: "M12 12a4 4 0 100-8 4 4 0 000 8zM4 20c1.5-4 5-5 8-5s6.5 1 8 5",
    table: "M4 5h16v14H4zM4 10h16M4 15h16M10 5v14",
    cards: "M4 5h7v6H4zM13 5h7v6h-7zM4 13h7v6H4zM13 13h7v6h-7z",
    form: "M5 4h14v5H5zM5 12h14v5H5zM5 20h6",
    export: "M12 4v11M8 11l4 4 4-4M5 19h14",
    stat: "M9 4L7 20M17 4l-2 16M4 9h16M3 15h16",
    progress: "M3 9h18v6H3zM3 12h10",
    chart: "M4 4v16M4 7h12M4 12h8M4 17h14",
    donut: "M12 3a9 9 0 109 9h-9zM15 3.5V9h5.5A6.5 6.5 0 0015 3.5z",
    timeline: "M4 20h16M7 20v-6M12 20V7M17 20v-10",
    button: "M4 8h16v8H4zM9 12h6",
    pagelinks: "M10 14a4 4 0 005.7 0l3-3a4 4 0 00-5.7-5.7l-1 1M14 10a4 4 0 00-5.7 0l-3 3a4 4 0 005.7 5.7l1-1",
    divider: "M3 12h18",
    spacer: "M12 4v16M8 8l4-4 4 4M8 16l4 4 4-4",
    http: "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
    query: "M12 4c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3zM4 7v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
    output: "M8 9l-4 3 4 3M16 9l4 3-4 3M13.5 6l-3 12",
    assign: "M7 8a2.5 2.5 0 100-5 2.5 2.5 0 000 5zM3 13c.8-2 2.3-3 4-3s3.2 1 4 3M13 6h8v14h-8zM13 11h8M13 16h8",
    weekplan: "M4 5h16v15H4zM4 9h16M8 3v4M16 3v4M8 13h2M14 13h2M8 17h2M14 17h2",
    kanban: "M4 4h4v16H4zM10 4h4v10h-4zM16 4h4v7h-4z",
    filter: "M4 5h16l-6 7v6l-4 2v-8z",
    calendar: "M4 5h16v15H4zM4 9h16M8 3v4M16 3v4M8 13h3v3H8z",
    checklist: "M4 6l2 2 3-3M4 12l2 2 3-3M4 18l2 2 3-3M12 7h8M12 13h8M12 19h8",
    sliders: "M4 7h16M4 12h16M4 17h16M9 5v4M15 10v4M7 15v4",
    scatter: "M4 4v16h16M8 15h.01M12 11h.01M16 8h.01M18 14h.01M6 17l13-10",
    boxplot: "M4 12h3M7 8h10v8H7zM12 8v8M17 12h3",
    heatmap: "M4 4h16v16H4zM4 9h16M4 15h16M9 4v16M15 4v16",
    histogram: "M4 19h16M6 19v-6h3v6M11 19V8h3v11M16 19v-9h3v9",
    spec_chart: "M4 19h16M6 16l4-6 4 3 4-8",
    custom: "M12 3l2.6 5.6 6 .7-4.4 4.2 1.1 6-5.3-3-5.3 3 1.1-6L3.4 9.3l6-.7z",
  };
  var SVG_NS = "http://www.w3.org/2000/svg";
  var gettext = window.gettext || function (text) { return text; };

  var types = {};
  cfg.blocks.forEach(function (b) { types[b.key] = b; });
  var layout = cfg.layout || [];
  var pageVersion = cfg.version || 1;
  var selectedId = null;
  var dirty = false;
  var saving = false;
  var previews = {};   // id -> zuletzt gerendertes HTML
  var previewTimer = null;
  var previewRun = 0;

  function el(tag, attrs) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === "text") node.textContent = attrs[key];
      else if (key === "class") node.className = attrs[key];
      else node.setAttribute(key, attrs[key]);
    });
    for (var i = 2; i < arguments.length; i++) {
      if (arguments[i]) node.appendChild(arguments[i]);
    }
    return node;
  }

  // Symbole von Bausteinen aus builder/bausteine/<name>/ (register(..., svg=...))
  var BLOCK_SVGS = {};
  (cfg.blocks || []).forEach(function (b) { if (b.svg) BLOCK_SVGS[b.key] = b.svg; });

  function icon(typeKey) {
    var svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("class", "bicon");
    svg.setAttribute("aria-hidden", "true");
    var path = document.createElementNS(SVG_NS, "path");
    path.setAttribute("d", ICONS[typeKey] || BLOCK_SVGS[typeKey] || ICONS.custom);
    svg.appendChild(path);
    return svg;
  }

  function uid() { return "b" + Math.random().toString(36).slice(2, 10); }

  // Bausteine, die diese Version nicht kennt (entfernt, aus einer neueren Version, Erweiterung
  // abgeschaltet): Der Designer zeigt einen Platzhalter, der Server behält sie beim Speichern.
  function typeOf(block) {
    return types[block.type] || {
      key: block.type, unknown: true, fields: [],
      label: gettext("Unbekannter Baustein") + " (" + block.type + ")",
      hint: gettext("Diesen Baustein gibt es in dieser Version nicht. Er bleibt mit allen Einstellungen gespeichert, wird auf der Seite aber nicht angezeigt."),
    };
  }

  // ---------- Entwurf im Browser ----------
  // Ungespeicherte Änderungen überstehen Neuladen, Absturz oder ein Update mitten im Bearbeiten.
  var draftKey = "baukasten-designer-entwurf:" + window.location.pathname;

  function storeDraft() {
    try {
      window.localStorage.setItem(draftKey, JSON.stringify({
        layout: layout, title: titleEl.value, version: pageVersion, at: Date.now(),
      }));
    } catch (e) { /* privater Modus oder Speicher voll: dann eben ohne Entwurf */ }
  }

  function dropDraft() {
    try { window.localStorage.removeItem(draftKey); } catch (e) { /* egal */ }
  }

  function offerDraft() {
    var draft = null;
    try { draft = JSON.parse(window.localStorage.getItem(draftKey) || "null"); } catch (e) { draft = null; }
    if (!draft || !Array.isArray(draft.layout)) return;
    if (JSON.stringify(draft.layout) === JSON.stringify(layout) && draft.title === titleEl.value) {
      dropDraft();
      return;
    }
    var when = new Date(draft.at || Date.now()).toLocaleString();
    var text = gettext("Es gibt ungespeicherte Änderungen an dieser Seite vom %s. Wiederherstellen?").replace("%s", when);
    if (draft.version !== pageVersion) {
      text += " " + gettext("Die Seite wurde seitdem gespeichert. Wiederhergestellte Änderungen ersetzen beim Speichern diesen neueren Stand.");
    }
    var ask = window.BaukastenDialog && typeof window.BaukastenDialog.confirm === "function"
      ? window.BaukastenDialog.confirm({ title: gettext("Ungespeicherte Änderungen"), text: text,
          ok: gettext("Wiederherstellen"), cancel: gettext("Verwerfen"), tone: "warning" })
      : Promise.resolve(window.confirm(text));
    ask.then(function (restore) {
      if (!restore) { dropDraft(); return; }
      layout = draft.layout;
      if (typeof draft.title === "string" && draft.title) titleEl.value = draft.title;
      selectedId = null;
      markDirty();
      render();
    });
  }

  function defaults(type) {
    var props = {};
    types[type].fields.forEach(function (f) { props[f.key] = f.default !== undefined ? f.default : ""; });
    return props;
  }

  function find(id) { return layout.filter(function (b) { return b.id === id; })[0]; }
  function entity(slug) { return cfg.entities.filter(function (e) { return e.slug === slug; })[0]; }

  // Zu welcher Tabelle gehört eine Feld-Einstellung? Standard ist die Einstellung „entity“;
  // mit spec.of eine andere Tabellen-Einstellung oder die Zieltabelle eines Verweisfelds.
  function fieldEntity(spec, block, depth) {
    var of = spec.of || "entity";
    var parent = (typeOf(block).fields || []).filter(function (s) { return s.key === of; })[0];
    if (parent && parent.type === "field" && (depth || 0) < 3) {
      var owner = fieldEntity(parent, block, (depth || 0) + 1);
      var ref = owner && owner.fields.filter(function (f) { return f.key === block.props[of]; })[0];
      return ref && ref.reference ? entity(ref.reference) : null;
    }
    return entity(block.props[of]);
  }

  function dependsOnField(spec, block) {
    var parent = (typeOf(block).fields || []).filter(function (s) { return s.key === spec.of; })[0];
    return parent && parent.type === "field";
  }

  function markDirty() {
    dirty = true;
    statusEl.textContent = gettext("Nicht gespeichert");
    storeDraft();
    schedulePreview();
  }

  function addBlock(type, index) {
    var props = defaults(type);
    // Gibt es nur eine eigene Tabelle, ist sie die naheliegende Wahl.
    var own = cfg.entities.filter(function (e) { return !e.shared; });
    if ("entity" in props && own.length === 1) props.entity = own[0].slug;
    var block = { id: uid(), type: type, width: 12, props: props };
    layout.splice(index === undefined ? layout.length : index, 0, block);
    selectedId = block.id;
    markDirty();
    render();
    revealOnSmallScreen(block.id);
  }

  // Auf dem Handy stehen Arbeitsfläche, Einstellungen und Bausteine untereinander:
  // nach dem Hinzufügen zum neuen Baustein springen, nach dem Auswählen zu seinen Einstellungen.
  var narrow = window.matchMedia ? window.matchMedia("(max-width: 900px)") : { matches: false };
  function revealOnSmallScreen(id) {
    if (!narrow.matches) return;
    var el = document.querySelector('.dblock[data-id="' + id + '"]');
    if (el && el.scrollIntoView) el.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function addPreset(preset, index) {
    var block = { id: uid(), type: preset.type, width: preset.width || 12,
                  props: JSON.parse(JSON.stringify(preset.props || {})) };
    layout.splice(index === undefined ? layout.length : index, 0, block);
    selectedId = block.id;
    markDirty();
    render();
  }

  // ---------- Palette ----------
  function renderPalette() {
    var query = (search.value || "").trim().toLowerCase();
    palette.replaceChildren();
    var shown = 0;
    cfg.categories.forEach(function (category) {
      var items = cfg.blocks.filter(function (type) {
        return type.category === category.key &&
          (!query || (type.label + " " + type.hint).toLowerCase().indexOf(query) >= 0);
      });
      if (!items.length) return;
      palette.appendChild(el("h4", { text: category.label }));
      items.forEach(function (type) {
        shown++;
        var item = el("button", { class: "pal-item", type: "button", draggable: "true", title: type.hint || type.label },
          icon(type.key),
          el("span", { class: "pal-text" },
            el("span", { class: "pal-label", text: type.label }),
            type.hint ? el("span", { class: "pal-hint", text: type.hint }) : null));
        item.addEventListener("dragstart", function (e) {
          dragState = { kind: "new", key: type.key };
          e.dataTransfer.effectAllowed = "copy";
          e.dataTransfer.setData("text/plain", "new:" + type.key);
        });
        item.addEventListener("click", function () { addBlock(type.key); });
        palette.appendChild(item);
      });
    });
    // Vorlagen: fertig eingestellte Bausteine
    var presets = cfg.presets.filter(function (preset) {
      return !query || (preset.name + " " + preset.hint).toLowerCase().indexOf(query) >= 0;
    });
    if (presets.length) palette.appendChild(el("h4", { text: gettext("Vorlagen") }));
    presets.forEach(function (preset) {
      shown++;
      var item = el("button", { class: "pal-item", type: "button", draggable: "true", title: preset.hint || preset.name },
        icon(preset.type),
        el("span", { class: "pal-text" },
          el("span", { class: "pal-label", text: preset.name }),
          preset.hint ? el("span", { class: "pal-hint", text: preset.hint }) : null));
      item.addEventListener("dragstart", function (e) {
        dragState = { kind: "preset", id: preset.id };
        e.dataTransfer.effectAllowed = "copy";
        e.dataTransfer.setData("text/plain", "preset:" + preset.id);
      });
      item.addEventListener("click", function () { addPreset(preset); });
      palette.appendChild(item);
    });
    if (!shown) palette.appendChild(el("p", { class: "muted small", text: gettext("Kein Baustein passt zur Suche.") }));
  }
  search.addEventListener("input", renderPalette);

  // ---------- Arbeitsfläche ----------
  var dragState = null;

  function clearDropIndicators() {
    canvas.classList.remove("over");
    canvas.querySelectorAll(".drop-before, .drop-after").forEach(function (el) {
      el.classList.remove("drop-before", "drop-after");
    });
  }

  function clearDragState() {
    clearDropIndicators();
    canvas.querySelectorAll(".is-drag-source").forEach(function (el) {
      el.classList.remove("is-drag-source");
    });
    dragState = null;
  }

  function isDropAfter(e, node, block) {
    var rect = node.getBoundingClientRect();
    if (block.width < 12) return e.clientX > rect.left + rect.width / 2;
    return e.clientY > rect.top + rect.height / 2;
  }

  function autoScroll(e) {
    var margin = 72;
    if (e.clientY < margin) window.scrollBy(0, -14);
    else if (e.clientY > window.innerHeight - margin) window.scrollBy(0, 14);
  }

  function focusBlock(id) {
    var node = canvas.querySelector('.dblock[data-id="' + id + '"]');
    if (node) node.focus();
  }

  function focusBlockAt(index) {
    if (index < 0 || index >= layout.length) return;
    focusBlock(layout[index].id);
  }

  function handleDrop(e, index) {
    e.preventDefault();
    e.stopPropagation();
    var data = e.dataTransfer.getData("text/plain") || "";
    clearDragState();
    if (data.indexOf("new:") === 0 && types[data.slice(4)]) {
      addBlock(data.slice(4), index);
    } else if (data.indexOf("preset:") === 0) {
      var preset = cfg.presets.filter(function (p) { return String(p.id) === data.slice(7); })[0];
      if (preset) addPreset(preset, index);
    } else if (data.indexOf("move:") === 0) {
      var from = layout.indexOf(find(data.slice(5)));
      if (from < 0) return;
      var to = from < index ? index - 1 : index;
      if (to === from) return;
      var block = layout.splice(from, 1)[0];
      layout.splice(to, 0, block);
      markDirty();
      render();
    }
  }

  function renderCanvas() {
    canvas.replaceChildren();
    if (!layout.length) {
      canvas.appendChild(el("div", { class: "canvas-hint" },
        el("strong", { text: gettext("Diese Seite ist noch leer") }),
        el("span", { text: gettext("Ziehe links einen Baustein hierher oder klicke ihn an.") })));
    }
    layout.forEach(function (block, index) {
      var type = typeOf(block);
      var body = el("div", { class: "dblock-body" });
      body.inert = true;  // Vorschau ist nicht bedienbar: Links und Formulare bleiben ohne Wirkung
      if (previews[block.id] !== undefined) body.innerHTML = previews[block.id];
      else body.appendChild(el("span", { class: "muted small", text: gettext("Vorschau wird geladen …") }));
      var node = el("div", {
          class: "dblock col col-" + block.width + (block.id === selectedId ? " selected" : ""),
          draggable: "true", tabindex: "0", "aria-label": type.label, "data-id": block.id,
        },
        el("div", { class: "dblock-type" }, icon(block.type), el("span", { text: type.label }),
          block.name ? el("code", { class: "key", text: block.name }) : null,
          block.refresh ? el("span", { class: "dblock-refresh", text: "↻ " + block.refresh + " s" }) : null),
        body);
      node.addEventListener("dragstart", function (e) {
        dragState = { kind: "move", id: block.id };
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", "move:" + block.id);
        window.requestAnimationFrame(function () {
          if (dragState && dragState.id === block.id) node.classList.add("is-drag-source");
        });
      });
      node.addEventListener("dragover", function (e) {
        e.preventDefault();
        e.stopPropagation();
        e.dataTransfer.dropEffect = dragState && dragState.kind === "move" ? "move" : "copy";
        autoScroll(e);
        clearDropIndicators();
        if (dragState && dragState.kind === "move" && dragState.id === block.id) return;
        node.classList.add(isDropAfter(e, node, block) ? "drop-after" : "drop-before");
      });
      node.addEventListener("dragleave", function (e) {
        if (!e.relatedTarget || !node.contains(e.relatedTarget)) {
          node.classList.remove("drop-before", "drop-after");
        }
      });
      node.addEventListener("drop", function (e) {
        var targetIndex = isDropAfter(e, node, block) ? index + 1 : index;
        handleDrop(e, targetIndex);
      });
      node.addEventListener("click", function () { select(block.id); });
      node.addEventListener("keydown", function (e) {
        if (e.target !== node) return;
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          select(block.id, true);
        } else if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
          e.preventDefault();
          if (e.altKey || e.ctrlKey || e.metaKey) move(block, -1, true);
          else focusBlockAt(index - 1);
        } else if (e.key === "ArrowDown" || e.key === "ArrowRight") {
          e.preventDefault();
          if (e.altKey || e.ctrlKey || e.metaKey) move(block, 1, true);
          else focusBlockAt(index + 1);
        } else if (e.key === "Delete" || e.key === "Backspace") {
          e.preventDefault();
          removeBlock(block, true);
        } else if (e.key === "Escape" && selectedId) {
          e.preventDefault();
          selectedId = null;
          render();
          focusBlock(block.id);
        }
      });
      canvas.appendChild(node);
    });
  }

  canvas.addEventListener("dragover", function (e) {
    e.preventDefault();
    e.dataTransfer.dropEffect = dragState && dragState.kind === "move" ? "move" : "copy";
    autoScroll(e);
    clearDropIndicators();
    canvas.classList.add("over");
  });
  canvas.addEventListener("dragleave", function (e) {
    if (!e.relatedTarget || !canvas.contains(e.relatedTarget)) canvas.classList.remove("over");
  });
  canvas.addEventListener("drop", function (e) { handleDrop(e, layout.length); });
  document.addEventListener("dragend", clearDragState);

  function select(id, keepFocus) {
    selectedId = id;
    render();
    if (keepFocus) focusBlock(id);
    if (narrow.matches) {
      var panel = document.getElementById("props");
      if (panel && panel.scrollIntoView) panel.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  // ---------- Vorschau vom Server ----------
  function post(url, payload) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": root.dataset.csrf },
      body: JSON.stringify(payload),
    }).then(function (response) {
      return response.json().catch(function () { return { error: response.statusText }; }).then(function (data) {
        data.status = response.status;
        return data;
      });
    });
  }

  function loadPreview() {
    var run = ++previewRun;
    post(root.dataset.previewUrl, { layout: layout })
      .then(function (data) {
        if (!data.ok || run !== previewRun) return;  // inzwischen wurde weitergearbeitet
        previews = data.blocks;
        renderCanvas();
      })
      .catch(function () { /* Vorschau ist Komfort; Speichern funktioniert trotzdem */ });
  }

  function schedulePreview() {
    window.clearTimeout(previewTimer);
    previewTimer = window.setTimeout(loadPreview, 300);
  }

  // ---------- Einstellungen des gewählten Bausteins ----------
  function optionList(spec, block) {
    switch (spec.type) {
      case "select": return spec.options;
      case "entity":
        // Freigegebene Tabellen anderer Apps („App › Tabelle“) nur dort, wo der Baustein bloß liest.
        var tables = cfg.entities.filter(function (e) { return !(spec.own && e.shared); })
          .map(function (e) { return [e.slug, e.name]; });
        var chosen = block.props[spec.key];
        if (chosen && !tables.some(function (t) { return t[0] === chosen; })) {
          tables.push([chosen, chosen + " – " + (entity(chosen) ? gettext("hier nicht möglich, nur lesbar") : gettext("nicht verfügbar"))]);
        }
        return [["", gettext("– wählen –")]].concat(tables);
      case "field":
        var ent = fieldEntity(spec, block);
        return [["", gettext("– wählen –")]].concat((ent ? ent.fields : []).map(function (f) { return [f.key, f.label]; }));
      case "page": return [["", gettext("– wählen –")]].concat(cfg.pages.map(function (p) { return [p.slug, p.title]; }));
      case "action": return [["", gettext("– wählen –")]].concat(cfg.actions.map(function (a) { return [a.name, a.label]; }));
      case "script": return [["", gettext("– wählen –")]].concat(cfg.scripts.map(function (a) { return [a.slug, a.name]; }));
      case "query": return [["", gettext("– wählen –")]].concat(cfg.queries.map(function (a) { return [a.slug, a.name]; }));
      case "ki_model":
        var models = (cfg.ki_models || []).map(function (m) { return [m.name, m.label]; });
        var current = block.props[spec.key];
        if (current && !models.some(function (m) { return m[0] === current; })) {
          models.push([current, current + " – " + gettext("nicht eingerichtet")]);
        }
        return [["", gettext("Erstes passendes Modell")]].concat(models);
    }
    return null;
  }

  function selectInput(options, current, id) {
    var input = el("select", { id: id });
    options.forEach(function (option) {
      var node = el("option", { value: String(option[0]), text: option[1] });
      if (String(option[0]) === String(current)) node.selected = true;
      input.appendChild(node);
    });
    return input;
  }

  function propRow(block, spec) {
    // Beim Button nur die Einstellung zeigen, die zum gewählten Ziel passt.
    if (block.type === "button" && ["page", "url", "script", "action"].indexOf(spec.key) >= 0 && block.props.target !== spec.key) {
      return null;
    }
    // Das Zahlenfeld wird nur für Summe und Durchschnitt gebraucht.
    if (spec.key === "field" && "aggregate" in block.props && block.props.aggregate === "count") {
      return null;
    }
    // Feld einer verknüpften Tabelle (z. B. Priorität der Linie) erst zeigen, wenn es die Tabelle gibt.
    if (spec.type === "field" && spec.of && dependsOnField(spec, block) && !fieldEntity(spec, block)) {
      return null;
    }
    var id = "prop-" + spec.key;
    var value = block.props[spec.key];
    var options = optionList(spec, block);
    var input;
    if (spec.type === "checkbox") {
      input = el("input", { type: "checkbox", id: id });
      input.checked = !!value;
    } else if (options) {
      input = selectInput(options, value, id);
    } else if (spec.type === "textarea") {
      input = el("textarea", { id: id, rows: "5" });
      input.value = value || "";
    } else {
      input = el("input", { type: spec.type === "number" ? "number" : "text", id: id });
      input.value = value === undefined ? "" : value;
    }
    input.addEventListener(options || spec.type === "checkbox" ? "change" : "input", function () {
      block.props[spec.key] = spec.type === "checkbox" ? input.checked : input.value;
      markDirty();
      if (spec.type === "entity" || spec.type === "field" || spec.key === "target" || spec.key === "aggregate") renderProps();
    });
    if (spec.type === "checkbox") {
      var label = el("label", { for: id });
      label.appendChild(input);
      label.appendChild(document.createTextNode(spec.label));
      return el("div", { class: "prop check-prop" }, label);
    }
    var row = el("div", { class: "prop" }, el("label", { for: id, text: spec.label }), input);
    if (spec.help) row.appendChild(el("p", { class: "muted small", text: spec.help }));
    var picked = spec.type === "entity" ? entity(value) : null;
    if (picked && picked.shared) {
      row.appendChild(el("p", { class: "muted small", text: gettext("Tabelle einer anderen App: Der Baustein zeigt sie nur an. Gäste öffentlicher Seiten sehen sie nicht.") }));
    }
    if (spec.type === "entity" && !cfg.entities.length) {
      row.appendChild(el("p", { class: "muted small", text: gettext("Diese App hat noch keine Tabelle. Lege zuerst eine an.") }));
    }
    return row;
  }

  // ---------- Diagramm-Assistent (Spec-Chart) ----------
  // Klickt die Vega-Lite-Beschreibung zusammen: Diagrammart, X, Berechnung, Y, Sortierung.
  // Er ändert nur diese Teile der Beschreibung; was jemand von Hand ergänzt hat, bleibt erhalten.
  var MARKS = [
    ["bar", gettext("Balken"), "M4 4v16M4 7h12M4 12h8M4 17h14"],
    ["line", gettext("Linie"), "M4 19h16M5 15l4-5 4 3 6-7"],
    ["area", gettext("Fläche"), "M4 19h16M5 15l4-5 4 3 6-7v13H5z"],
    ["point", gettext("Punkte"), "M6 16h.01M10 10h.01M14 13h.01M18 6h.01"],
  ];
  var AGGREGATES = [
    ["count", gettext("Anzahl")], ["sum", gettext("Summe")], ["mean", gettext("Durchschnitt")],
    ["median", gettext("Median")], ["min", gettext("Minimum")], ["max", gettext("Maximum")],
  ];
  var SORTS = [
    ["ascending", gettext("Nach X aufsteigend")], ["descending", gettext("Nach X absteigend")],
    ["-y", gettext("Größter Wert zuerst")], ["y", gettext("Kleinster Wert zuerst")],
    ["none", gettext("Wie in den Daten")],
  ];
  var NUMERIC = ["number", "decimal"];
  var queryColumns = {};  // Abfrage → Spalten (oder "loading"/Fehlertext)

  function parseSpec(text) {
    try {
      var spec = JSON.parse(text || "{}");
      return spec && typeof spec === "object" && !Array.isArray(spec) ? spec : null;
    } catch (e) { return null; }
  }

  function chartColumns(block) {
    if (block.props.query) {
      var slug = block.props.query;
      var known = queryColumns[slug];
      if (known === undefined) {
        queryColumns[slug] = "loading";
        var url = root.dataset.queryColumnsUrl.replace("__slug__", encodeURIComponent(slug));
        fetch(url, { credentials: "same-origin", headers: { "Accept": "application/json" } })
          .then(function (r) { return r.json(); })
          .then(function (data) {
            if (data.ok) queryColumns[slug] = data.columns;
            else if (data.busy) { delete queryColumns[slug]; window.setTimeout(renderProps, 2000); return; }
            else queryColumns[slug] = { error: data.error || gettext("Die Spalten der Abfrage lassen sich nicht laden.") };
            if (find(selectedId) === block) renderProps();
          })
          .catch(function () {
            queryColumns[slug] = { error: gettext("Die Spalten der Abfrage lassen sich nicht laden.") };
            if (find(selectedId) === block) renderProps();
          });
        return "loading";
      }
      return known;
    }
    var ent = entity(block.props.entity);
    return ent ? ent.fields : null;
  }

  function writeSpec(block, change) {
    var spec = parseSpec(block.props.spec) || {};
    var enc = spec.encoding && typeof spec.encoding === "object" ? spec.encoding : {};
    var x = enc.x && typeof enc.x === "object" ? enc.x : {};
    var y = enc.y && typeof enc.y === "object" ? enc.y : {};
    if ("mark" in change) {
      if (spec.mark && typeof spec.mark === "object") spec.mark.type = change.mark; else spec.mark = change.mark;
    }
    if ("x" in change) x.field = change.x;
    if ("sort" in change) {
      if (change.sort === "ascending") delete x.sort;
      else x.sort = change.sort === "none" ? null : change.sort;
    }
    if ("aggregate" in change) y.aggregate = change.aggregate;
    if ("y" in change) y.field = change.y;
    if (y.aggregate === "count") delete y.field;
    enc.x = x;
    enc.y = y;
    spec.encoding = enc;
    block.props.spec = JSON.stringify(spec, null, 2);
    var textarea = document.getElementById("prop-spec");
    if (textarea) textarea.value = block.props.spec;
    markDirty();
  }

  function chartAssistant(block) {
    var box = el("fieldset", { class: "chart-assistant" }, el("legend", { text: gettext("Diagramm-Assistent") }));
    var spec = parseSpec(block.props.spec);
    if (!spec) {
      box.appendChild(el("p", { class: "muted small", text: gettext("Die Beschreibung unten ist kein gültiges JSON. Eine Auswahl hier setzt sie neu auf.") }));
      spec = {};
    }
    var enc = spec.encoding || {};
    var x = enc.x || {};
    var y = enc.y || {};
    var mark = String((spec.mark && spec.mark.type) || spec.mark || "bar");
    var aggregate = String(y.aggregate || (y.field ? "sum" : "count")).replace("average", "mean").replace("avg", "mean");
    var sort = x.sort === null ? "none" : String(x.sort || "ascending");

    // Diagrammart als Knopfleiste
    var marks = el("div", { class: "chart-marks", role: "group", "aria-label": gettext("Diagrammart") });
    MARKS.forEach(function (m) {
      var svg = document.createElementNS(SVG_NS, "svg");
      svg.setAttribute("viewBox", "0 0 24 24");
      svg.setAttribute("class", "bicon");
      svg.setAttribute("aria-hidden", "true");
      var path = document.createElementNS(SVG_NS, "path");
      path.setAttribute("d", m[2]);
      svg.appendChild(path);
      var button = el("button", { type: "button", class: "chart-mark", "aria-pressed": String(mark === m[0]), "data-mark": m[0] },
        svg, el("span", { text: m[1] }));
      button.addEventListener("click", function () { writeSpec(block, { mark: m[0] }); renderProps(); });
      marks.appendChild(button);
    });
    box.appendChild(marks);

    var columns = chartColumns(block);
    if (columns === null) {
      box.appendChild(el("p", { class: "muted small", text: gettext("Wähle oben eine Tabelle oder eine Datenbank-Abfrage.") }));
      return box;
    }
    if (columns === "loading") {
      box.appendChild(el("p", { class: "muted small", role: "status", text: gettext("Spalten der Abfrage werden geladen …") }));
      return box;
    }
    if (columns.error) {
      box.appendChild(el("p", { class: "muted small", role: "alert", text: columns.error }));
      return box;
    }
    var all = columns.map(function (c) { return [c.key, c.label]; });
    var numeric = columns.filter(function (c) { return NUMERIC.indexOf(c.type) >= 0; }).map(function (c) { return [c.key, c.label]; });

    function row(id, label, input) {
      return el("div", { class: "prop" }, el("label", { for: id, text: label }), input);
    }
    function choice(id, options, current, onChange) {
      var input = selectInput(options, current, id);
      input.addEventListener("change", function () { onChange(input.value); renderProps(); });
      return input;
    }

    box.appendChild(row("chart-x", gettext("X-Achse (Gruppen)"),
      choice("chart-x", [["", gettext("– wählen –")]].concat(all), x.field || "", function (v) { writeSpec(block, { x: v }); })));
    box.appendChild(row("chart-agg", gettext("Berechnung"),
      choice("chart-agg", AGGREGATES, aggregate, function (v) {
        var change = { aggregate: v };
        // Für Summe & Co. gleich das erste Zahlenfeld vorschlagen
        if (v !== "count" && !y.field && numeric.length) change.y = numeric[0][0];
        writeSpec(block, change);
      })));
    if (aggregate !== "count") {
      var yOptions = numeric.length ? numeric : all;
      box.appendChild(row("chart-y", gettext("Wert (Y-Achse)"),
        choice("chart-y", [["", gettext("– wählen –")]].concat(yOptions), y.field || "", function (v) { writeSpec(block, { y: v }); })));
      if (!numeric.length) box.appendChild(el("p", { class: "muted small", text: gettext("Keine Zahlenspalte erkannt; es werden alle Spalten angeboten.") }));
    }
    box.appendChild(row("chart-sort", gettext("Reihenfolge"),
      choice("chart-sort", SORTS, sort, function (v) { writeSpec(block, { sort: v }); })));
    box.appendChild(el("p", { class: "muted small", text: gettext("Höchstens 24 Gruppen. Mit „Größter Wert zuerst“ sind das die 24 größten.") }));
    return box;
  }

  function actionButton(text, handler, extraClass) {
    var button = el("button", { type: "button", class: "btn btn-secondary btn-small" + (extraClass || ""), text: text });
    button.addEventListener("click", handler);
    return button;
  }

  function move(block, delta, keepFocus) {
    var from = layout.indexOf(block);
    var to = from + delta;
    if (to < 0 || to >= layout.length) return;
    layout.splice(from, 1);
    layout.splice(to, 0, block);
    markDirty();
    render();
    if (keepFocus) focusBlock(block.id);
  }

  function removeBlock(block, keepFocus) {
    var index = layout.indexOf(block);
    if (index < 0) return;
    layout.splice(index, 1);
    if (selectedId === block.id) selectedId = null;
    markDirty();
    render();
    if (keepFocus) {
      var next = layout[index] || layout[index - 1];
      if (next) focusBlock(next.id);
    }
  }

  function renderProps() {
    propsEl.replaceChildren();
    var block = find(selectedId);
    if (!block) {
      propsEl.appendChild(el("h4", { text: gettext("Einstellungen") }));
      propsEl.appendChild(el("p", { class: "muted small", text: gettext("Wähle einen Baustein auf der Seite aus, um ihn einzustellen.") }));
      return;
    }
    var type = typeOf(block);
    propsEl.appendChild(el("div", { class: "props-head" }, icon(block.type), el("strong", { text: type.label })));
    if (type.hint) propsEl.appendChild(el("p", { class: "muted small", text: type.hint }));

    var width = selectInput(cfg.widths, block.width, "prop-width");
    width.addEventListener("change", function () {
      block.width = parseInt(width.value, 10);
      markDirty();
      renderCanvas();
    });
    propsEl.appendChild(el("div", { class: "prop" }, el("label", { for: "prop-width", text: gettext("Breite") }), width));

    // Name: damit Skripte den Baustein füllen können (ui.set("name", …)).
    var nameInput = el("input", { type: "text", id: "prop-name", maxlength: "40", placeholder: gettext("z. B. ergebnis") });
    nameInput.value = block.name || "";
    nameInput.addEventListener("input", function () {
      var cleaned = nameInput.value.toLowerCase().replace(/[^a-z0-9_]/g, "_").replace(/^[^a-z]+/, "");
      if (cleaned !== nameInput.value) nameInput.value = cleaned;
      block.name = cleaned;
      markDirty();
    });
    propsEl.appendChild(el("div", { class: "prop" },
      el("label", { for: "prop-name", text: gettext("Name für Skripte") }), nameInput,
      el("span", { class: "muted small prop-help", text: gettext("Optional. Skripte füllen den Baustein über diesen Namen.") })));

    var refresh = selectInput(cfg.refresh, block.refresh || 0, "prop-refresh");
    refresh.addEventListener("change", function () {
      block.refresh = parseInt(refresh.value, 10) || 0;
      markDirty();
    });
    propsEl.appendChild(el("div", { class: "prop" },
      el("label", { for: "prop-refresh", text: gettext("Automatisch aktualisieren") }), refresh));

    type.fields.forEach(function (spec) {
      var row = propRow(block, spec);
      if (!row) return;
      if (block.type === "spec_chart" && spec.key === "spec") {
        propsEl.appendChild(chartAssistant(block));
        // Die Beschreibung bleibt für Fortgeschrittene erreichbar; nach dem Tippen zeigt der
        // Assistent den neuen Stand (beim Verlassen des Felds, damit der Cursor nicht springt).
        var manual = el("details", { class: "chart-manual" }, el("summary", { text: gettext("Beschreibung von Hand bearbeiten (Vega-Lite)") }), row);
        if (!parseSpec(block.props.spec)) manual.open = true;
        row.querySelector("textarea").addEventListener("change", renderProps);
        propsEl.appendChild(manual);
        return;
      }
      propsEl.appendChild(row);
    });

    propsEl.appendChild(el("div", { class: "prop-actions" },
      actionButton(gettext("Nach vorn"), function () { move(block, -1); }),
      actionButton(gettext("Nach hinten"), function () { move(block, 1); }),
      type.unknown ? null : actionButton(gettext("Duplizieren"), function () {
        var copy = JSON.parse(JSON.stringify(block));
        copy.id = uid();
        layout.splice(layout.indexOf(block) + 1, 0, copy);
        selectedId = copy.id;
        markDirty();
        render();
      }),
      actionButton(gettext("Entfernen"), function () { removeBlock(block, false); }, " danger")));

    if (type.unknown) return;  // ohne bekannte Einstellungen weder Kopie noch Vorlage

    // Als Vorlage speichern: der Baustein mit seinen jetzigen Einstellungen wird wiederverwendbar.
    var nameInput = el("input", { type: "text", id: "preset-name", maxlength: "80", placeholder: gettext("Name der Vorlage") });
    var note = el("p", { class: "muted small", role: "status" });
    var saveButton = actionButton(gettext("Als Vorlage speichern"), function () {
      post(root.dataset.presetUrl, { name: nameInput.value, block: block }).then(function (data) {
        if (!data.ok) { note.textContent = data.error || gettext("Speichern fehlgeschlagen. Bitte erneut versuchen."); return; }
        cfg.presets.push(data.preset);
        nameInput.value = "";
        note.textContent = gettext("Vorlage gespeichert. Sie steht links unter „Vorlagen“.");
        renderPalette();
      }).catch(function () { note.textContent = gettext("Speichern fehlgeschlagen. Bitte erneut versuchen."); });
    });
    propsEl.appendChild(el("div", { class: "preset-box" },
      el("label", { for: "preset-name", text: gettext("Wiederverwenden") }), nameInput, saveButton, note));
  }

  function render() {
    renderCanvas();
    renderProps();
  }

  // ---------- Speichern ----------
  // Liefert ein Promise: true, wenn gespeichert wurde (Seitenwechsel wartet darauf).
  function save() {
    if (saving) return Promise.resolve(false);
    saving = true;
    statusEl.textContent = gettext("Speichere …");
    var payload = {
      title: titleEl.value,
      show_in_nav: navEl.checked,
      public: publicEl ? publicEl.checked : false,
      display: displayEl ? displayEl.value : "standard",
      groups: pageGroups().map(function (el) { return el.value; }),
      layout: layout,
      version: pageVersion,
      baukasten_version: cfg.baukasten_version,
    };
    // „Nur Eigentümer“ schicken nur Eigentümer und Verwalter (für alle anderen ist der Haken gesperrt).
    if (ownerOnlyEl && !ownerOnlyEl.disabled) payload.owner_only = ownerOnlyEl.checked;
    return post(window.location.href, payload)
      .then(function (data) {
        saving = false;
        if (data.status >= 200 && data.status < 300 && data.ok) {
          layout = data.layout;
          if (typeof data.version === "number") pageVersion = data.version;
          dirty = false;
          dropDraft();
          if (conflictNote) conflictNote.hidden = true;
          statusEl.textContent = gettext("Gespeichert");
          // Inzwischen wurde ein Update eingespielt: Gespeichert ist alles, aber neue Bausteine und
          // Einstellungen kennt dieser Tab erst nach dem Neuladen.
          if (updateNote && data.baukasten_version && cfg.baukasten_version && data.baukasten_version !== cfg.baukasten_version) {
            var versionEl = updateNote.querySelector("[data-update-version]");
            if (versionEl) versionEl.textContent = data.baukasten_version;
            updateNote.hidden = false;
          }
          render();
          return true;
        }
        if (data.status === 409 || data.conflict) {
          var message = data.error || gettext("Diese Seite wurde inzwischen von jemand anderem gespeichert. Bitte lade die Seite neu, um keine Änderungen zu überschreiben.");
          statusEl.textContent = gettext("Konflikt – nicht gespeichert");
          if (conflictText) conflictText.textContent = message;
          if (conflictNote) conflictNote.hidden = false;
          if (window.BaukastenDialog && typeof window.BaukastenDialog.confirm === "function") {
            window.BaukastenDialog.confirm({
              title: gettext("Speichern nicht möglich – Konflikt"),
              text: message,
              ok: gettext("Seite neu laden"),
              cancel: gettext("Auf der Seite bleiben"),
              tone: "warning",
            }).then(function (reloadNow) {
              if (reloadNow) {
                dirty = false;
                window.location.reload();
              }
            });
          }
          return false;
        }
        statusEl.textContent = data.error || gettext("Speichern fehlgeschlagen. Bitte erneut versuchen.");
        return false;
      })
      .catch(function () {
        saving = false;
        statusEl.textContent = gettext("Speichern fehlgeschlagen. Bitte erneut versuchen.");
        return false;
      });
  }

  document.getElementById("save").addEventListener("click", function () { save(); });

  // „Seite wechseln“: direkt zu einer anderen Seite der App. Mit ungespeicherten Änderungen fragt
  // der Designer erst: speichern und wechseln, verwerfen und wechseln oder hierbleiben.
  if (switchEl) {
    var currentTarget = switchEl.value;
    switchEl.addEventListener("change", function () {
      var target = switchEl.value;
      if (!/^[0-9]+$/.test(target) || target === currentTarget) return;
      // Adresse aus der Vorlage des Servers, nur die Nummer der Seite kommt aus der Auswahl.
      var url = new URL(switchEl.getAttribute("data-url").replace(/\/0\/$/, "/" + Number(target) + "/"), window.location.origin);
      if (url.origin !== window.location.origin) return;
      var go = function () { dirty = false; window.location.assign(url.pathname); };
      var stay = function () { switchEl.value = currentTarget; };
      if (!dirty) { go(); return; }
      var ask = window.BaukastenDialog && typeof window.BaukastenDialog.confirm === "function"
        ? window.BaukastenDialog.confirm({
            title: gettext("Ungespeicherte Änderungen"),
            text: gettext("Diese Seite hat ungespeicherte Änderungen. Vor dem Wechsel speichern?"),
            ok: gettext("Speichern und wechseln"), alt: gettext("Verwerfen"), cancel: gettext("Hierbleiben"),
            tone: "warning",
          })
        : Promise.resolve(window.confirm(gettext("Diese Seite hat ungespeicherte Änderungen. Vor dem Wechsel speichern?")));
      ask.then(function (answer) {
        if (answer === "alt") { dropDraft(); go(); return; }
        if (!answer) { stay(); return; }
        save().then(function (saved) { if (saved) go(); else stay(); });
      });
    });
  }

  // „Vorschau“: ganze Seite mit dem Stand der Arbeitsfläche in einem neuen Tab, ohne zu speichern.
  var draftForm = document.getElementById("draft-preview");
  if (draftForm) {
    draftForm.addEventListener("submit", function () {
      draftForm.elements.layout.value = JSON.stringify(layout);
      draftForm.elements.title.value = titleEl.value;
    });
  }
  if (conflictReload) {
    conflictReload.addEventListener("click", function () {
      dirty = false;
      window.location.reload();
    });
  }
  document.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key && e.key.toLowerCase() === "s") {
      e.preventDefault();
      save();
    }
  });
  titleEl.addEventListener("input", function () { dirty = true; statusEl.textContent = gettext("Nicht gespeichert"); storeDraft(); });
  navEl.addEventListener("change", function () { dirty = true; statusEl.textContent = gettext("Nicht gespeichert"); });
  // Sichtbar für: Gruppen, die die Seite sehen dürfen (leer = alle mit Zugriff auf die App),
  // oder „Nur Eigentümer“ (dann gelten die Gruppen nicht und die Seite ist nie öffentlich).
  function pageGroups() {
    return Array.prototype.slice.call(document.querySelectorAll("input[name='page-group']:checked"));
  }
  var accessLabel = document.querySelector("[data-access-label]");
  function showAccess() {
    if (!accessLabel) return;
    if (ownerOnlyEl && ownerOnlyEl.checked) {
      accessLabel.textContent = accessLabel.getAttribute("data-owner");
      return;
    }
    var names = pageGroups().map(function (el) { return el.getAttribute("data-name"); });
    accessLabel.textContent = names.length ? names.join(", ") : accessLabel.getAttribute("data-all");
  }
  if (ownerOnlyEl && !ownerOnlyEl.disabled) {
    ownerOnlyEl.addEventListener("change", function () {
      var on = ownerOnlyEl.checked;
      Array.prototype.forEach.call(document.querySelectorAll("input[name='page-group']"), function (el) { el.disabled = on; });
      if (publicEl) {
        if (on) publicEl.checked = false;
        publicEl.disabled = on;
        if (publicNote) publicNote.hidden = !publicEl.checked;
      }
      dirty = true;
      statusEl.textContent = gettext("Nicht gespeichert");
      showAccess();
    });
  }
  showAccess();
  var accessMenu = document.getElementById("page-access");
  if (accessMenu) {
    document.addEventListener("click", function (e) {
      if (accessMenu.open && !accessMenu.contains(e.target)) accessMenu.open = false;
    });
  }
  Array.prototype.forEach.call(document.querySelectorAll("input[name='page-group']"), function (el) {
    el.addEventListener("change", function () {
      dirty = true;
      statusEl.textContent = gettext("Nicht gespeichert");
      showAccess();
    });
  });
  if (publicEl) {
    publicEl.addEventListener("change", function () {
      dirty = true;
      statusEl.textContent = gettext("Nicht gespeichert");
      if (publicNote) publicNote.hidden = !publicEl.checked;
    });
  }
  if (displayEl) {
    displayEl.addEventListener("change", function () {
      dirty = true;
      statusEl.textContent = gettext("Nicht gespeichert");
    });
  }
  window.addEventListener("beforeunload", function (e) {
    if (dirty) { e.preventDefault(); e.returnValue = ""; }
  });

  var updateReload = document.getElementById("update-reload");
  if (updateReload) updateReload.addEventListener("click", function () { window.location.reload(); });

  renderPalette();
  render();
  loadPreview();
  offerDraft();
})();
