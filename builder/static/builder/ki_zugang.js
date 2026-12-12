// KI-Modelle einer App (designer/_ki.html): Anbieter wählen, Modelle beim Anbieter laden und als
// Häkchen anbieten, gespeicherte Modelle vorbelegen. Der API-Schlüssel geht nur beim Laden der
// Liste an den Server (designer/<app>/ki/modelle.json) und kommt nie zurück.
(function () {
  "use strict";

  var form = document.querySelector(".ki-form");
  var dataEl = document.getElementById("ki-daten");
  if (!form || !dataEl) return;
  var daten = JSON.parse(dataEl.textContent);
  var select = form.querySelector("#ki-anbieter");
  var keyInput = form.querySelector("#ki-key");
  var keyHint = form.querySelector("#ki-key-hint");
  var urlInput = form.querySelector("#ki-url");
  var liste = form.querySelector("#ki-liste");
  var filter = form.querySelector("#ki-filter");
  var frei = form.querySelector("#ki-frei");
  var vorschlaege = form.querySelector("#ki-vorschlaege");
  var status = form.querySelector("#ki-status");
  var loadBtn = form.querySelector("#ki-load");
  var gettext = window.gettext || function (s) { return s; };

  function gewaehlt() {
    return Array.prototype.map.call(liste.querySelectorAll("input:checked"), function (i) { return i.value; });
  }

  function render(namen, haken) {
    liste.textContent = "";
    namen.forEach(function (name) {
      var label = document.createElement("label");
      label.className = "check-line";
      var box = document.createElement("input");
      box.type = "checkbox";
      box.name = "modell";
      box.value = name;
      box.checked = haken.indexOf(name) >= 0;
      var code = document.createElement("code");
      code.textContent = name;
      label.appendChild(box);
      label.appendChild(code);
      liste.appendChild(label);
    });
    vorschlaege.textContent = "";
    namen.forEach(function (name) {
      var o = document.createElement("option");
      o.value = name;
      vorschlaege.appendChild(o);
    });
    filter.hidden = namen.length < 10;
    filter.value = "";
  }

  function anbieterWechseln() {
    var key = select.value;
    var d = daten[key] || { modelle: [], hinterlegt: false, base_url: "" };
    form.querySelectorAll("[data-ki-info]").forEach(function (p) { p.hidden = p.dataset.kiInfo !== key; });
    keyInput.value = "";
    keyHint.hidden = !d.hinterlegt;
    keyInput.placeholder = d.hinterlegt ? "••••••••" : "sk-…";
    urlInput.value = d.base_url || "";
    if (d.base_url) urlInput.closest("details").open = true;
    frei.value = "";
    status.textContent = "";
    render(d.modelle, d.modelle);
  }

  function laden() {
    status.textContent = gettext("Lade Modelle …");
    loadBtn.disabled = true;
    fetch(form.dataset.kiModelsUrl, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": form.dataset.csrf },
      body: JSON.stringify({ anbieter: select.value, api_key: keyInput.value, base_url: urlInput.value })
    })
      .then(function (r) { return r.json().then(function (body) { return { ok: r.ok, body: body }; }); })
      .then(function (res) {
        if (!res.ok) { status.textContent = res.body.error || gettext("Laden fehlgeschlagen."); return; }
        var haken = gewaehlt();
        var namen = res.body.models.slice();
        haken.forEach(function (n) { if (namen.indexOf(n) < 0) namen.unshift(n); });
        render(namen, haken);
        status.textContent = res.body.models.length
          ? interpolate(gettext("%s Modelle gefunden. Bitte die gewünschten anhaken."), [res.body.models.length])
          : gettext("Der Anbieter hat keine Modelle genannt. Bitte eintippen.");
      })
      .catch(function () { status.textContent = gettext("Laden fehlgeschlagen."); })
      .then(function () { loadBtn.disabled = false; });
  }

  function interpolate(text, args) {
    return window.interpolate ? window.interpolate(text, args) : text.replace("%s", args[0]);
  }

  filter.addEventListener("input", function () {
    var q = filter.value.trim().toLowerCase();
    liste.querySelectorAll(".check-line").forEach(function (l) {
      l.hidden = q && l.textContent.toLowerCase().indexOf(q) < 0 && !l.querySelector("input").checked;
    });
  });
  select.addEventListener("change", anbieterWechseln);
  loadBtn.addEventListener("click", laden);
  document.querySelectorAll("[data-ki-edit]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      select.value = btn.dataset.kiEdit;
      anbieterWechseln();
      form.scrollIntoView({ behavior: "smooth", block: "start" });
      keyInput.focus({ preventScroll: true });
    });
  });
  // Ohne gespeicherte Modelle zuerst einen eingerichteten Anbieter zeigen
  anbieterWechseln();
})();
