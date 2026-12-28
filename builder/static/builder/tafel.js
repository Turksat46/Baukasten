// Tafel (/tafel/): zeigt die freigegebenen Seiten reihum, ohne Bedienung (builder/laufzeit/tafel.py).
// Fällt das Netz aus, bleibt die letzte Anzeige stehen, darüber steht seit wann keine Verbindung besteht.
(function () {
  "use strict";

  var gettext = window.gettext || function (text) { return text; };
  var interpolate = window.interpolate || function (text, werte) { return text.replace("%s", werte[0]); };
  var root = document.getElementById("tafel");
  var cfg = root.dataset;
  var flaeche = root.querySelector("[data-flaeche]");
  var offline = root.querySelector("[data-offline]");
  var PULS = 20000, NEUER_VERSUCH = 8000, ZEITLIMIT = 20000, MAX_NACHLADEN = 40;

  var seite = null;            // Nummer der angezeigten Seite
  var ansicht = null;          // ihr Element
  var takte = [];              // Zeitgeber der angezeigten Seite
  var wechsel = null;          // Zeitgeber für den nächsten Seitenwechsel
  var laedt = false, beendet = false;
  var letzterErfolg = Date.now(), getrennt = false;
  var versatz = 0;             // Uhr des Servers minus Uhr des Bildschirms (Fernseher gehen oft falsch)

  function uhrzeit(ms) {
    return new Intl.DateTimeFormat(document.documentElement.lang || undefined,
      {hour: "2-digit", minute: "2-digit", timeZone: cfg.zeitzone}).format(new Date(ms + versatz));
  }

  // ---------- Verbindung ----------

  // true, wenn die Verbindung vorher weg war
  function verbunden() {
    letzterErfolg = Date.now();
    if (!getrennt) return false;
    getrennt = false;
    offline.hidden = true;
    anpassen();
    return true;
  }

  function fehler() {
    if (getrennt || beendet) return;
    getrennt = true;
    balkenAus();  // ohne Verbindung steht nicht fest, wann die nächste Seite kommt
    offline.textContent = interpolate(gettext("Keine Verbindung seit %s Uhr. Die Anzeige ist nicht aktuell."), [uhrzeit(letzterErfolg)]);
    offline.hidden = false;
    anpassen();
  }

  // Antwort oder null, wenn der Zugang entzogen ist; sonst Fehler
  function hole(url) {
    var abbruch = new AbortController();
    var frist = setTimeout(function () { abbruch.abort(); }, ZEITLIMIT);
    return fetch(url, {credentials: "same-origin", cache: "no-store", signal: abbruch.signal}).then(function (antwort) {
      if (antwort.status === 401) { neuLaden(); return null; }
      return antwort;
    }).finally(function () { clearTimeout(frist); });
  }

  function neuLaden() {
    if (beendet) return;
    beendet = true;
    window.location.replace(cfg.start);
  }

  // Beim Ausrollen antworten alte und neue Pods abwechselnd: höchstens einmal je Minute neu laden
  function darfNeuLaden() {
    try {
      if (Date.now() - Number(sessionStorage.getItem("tafel-neu-geladen") || 0) < 60000) return false;
      sessionStorage.setItem("tafel-neu-geladen", String(Date.now()));
    } catch (e) { /* ohne Speicher: einfach laden */ }
    return true;
  }

  function puls() {
    if (beendet) return;
    hole(cfg.puls).then(function (antwort) {
      if (!antwort) return;
      if (!antwort.ok) fehler();
      else if (verbunden()) zeige();  // sofort auf den neuesten Stand
    }).catch(fehler);
  }

  // ---------- Restzeit ----------

  // Der Balken über der Fußzeile füllt sich bis zum nächsten Seitenwechsel. Bei nur einer Seite wechselt nichts.
  var balken = root.querySelector("[data-restzeit]"), lauf = null;

  function balkenAus() {
    if (lauf) lauf.cancel();
    lauf = null;
    if (balken) balken.hidden = true;
  }

  function balkenAn(daten) {
    balkenAus();
    // Ohne Balken: Beim Ausrollen kann die Hülle noch von einem alten Pod stammen
    if (!balken || daten.anzahl < 2 || !balken.animate) return;
    balken.hidden = false;
    lauf = balken.firstElementChild.animate([{transform: "scaleX(0)"}, {transform: "scaleX(1)"}],
      {duration: daten.dauer * 1000, fill: "forwards"});
  }

  // ---------- Seiten ----------

  function plane(ms) {
    clearTimeout(wechsel);
    wechsel = setTimeout(function () { zeige(); }, ms);
  }

  function zeige() {
    if (laedt || beendet) return;
    laedt = true;
    clearTimeout(wechsel);
    hole(cfg.naechste + (seite ? "?nach=" + encodeURIComponent(seite) : "")).then(function (antwort) {
      if (!antwort) return null;
      if (!antwort.ok) throw new Error(String(antwort.status));
      return antwort.json();
    }).then(function (daten) {
      if (!daten) return null;
      versatz = daten.jetzt - Date.now();
      if (daten.version !== cfg.version && darfNeuLaden()) { neuLaden(); return null; }
      return aufbauen(daten).then(function () { laedt = false; verbunden(); plane(daten.dauer * 1000); balkenAn(daten); });
    }).catch(function () {
      laedt = false;
      fehler();
      plane(NEUER_VERSUCH);
    });
  }

  function aufbauen(daten) {
    var neu = document.createElement("div");
    neu.className = "tafel-seite tafel-wartet";
    neu.inert = true;  // nichts auf der Tafel ist bedienbar
    if (daten.html) {
      neu.innerHTML = daten.html;  // vom Server erzeugt und maskiert
    } else {
      var leer = document.createElement("p");
      leer.className = "tafel-leer";
      leer.textContent = gettext("Für diese Tafel ist keine Seite freigegeben.");
      neu.appendChild(leer);
    }
    flaeche.appendChild(neu);
    var nachladen = Array.prototype.map.call(neu.querySelectorAll("[data-lazy]"), function (el) {
      return ladeBaustein(daten.seite, el, 0);
    });
    var webseite = neu.querySelector("iframe.embed-frame");
    if (webseite) {
      // Steht sonst nichts auf der Seite, füllt die fremde Webseite den Bildschirm
      if (neu.querySelectorAll("[data-block]").length === 1 && !neu.querySelector(".notice")) neu.classList.add("tafel-webseite");
      nachladen.push(new Promise(function (fertig) { webseite.addEventListener("load", fertig, {once: true}); }));
    }
    // Erst wechseln, wenn Abfragen und Webseite da sind, höchstens aber vier Sekunden warten
    return Promise.race([Promise.all(nachladen), new Promise(function (fertig) { setTimeout(fertig, 4000); })]).then(function () {
      takte.forEach(clearInterval);
      takte = [];
      var andere = String(daten.seite) !== String(seite);
      if (ansicht) ansicht.remove();
      flaeche.querySelectorAll("[data-leer]").forEach(function (el) { el.remove(); });
      neu.classList.remove("tafel-wartet");
      if (andere) neu.classList.add("tafel-neu");
      ansicht = neu;
      seite = daten.seite;
      root.querySelector("[data-titel]").textContent = daten.titel ? daten.app + " · " + daten.titel : daten.geraet;
      root.querySelector("[data-punkte]").textContent = daten.anzahl > 1 ? daten.position + " / " + daten.anzahl : "";
      anpassen(daten.dauer);
      neu.querySelectorAll("[data-refresh]").forEach(function (el) {
        var sekunden = Math.max(parseInt(el.dataset.refresh, 10) || 0, 10);
        takte.push(setInterval(function () { ladeBaustein(daten.seite, el, 0); }, sekunden * 1000));
      });
    });
  }

  // Wie refreshBlock in runtime.js, aber mit der Adresse der Tafel und Meldung bei Ausfall
  function ladeBaustein(nummer, el, versuch) {
    if (el.dataset.loadingNow || beendet) return Promise.resolve();
    el.dataset.loadingNow = "1";
    return hole(cfg.baustein.replace("/0/", "/" + nummer + "/").replace("BLOCK", encodeURIComponent(el.dataset.block))).then(function (antwort) {
      return antwort && antwort.ok ? antwort.text() : null;
    }).then(function (html) {
      delete el.dataset.loadingNow;
      if (html === null || !el.isConnected) return null;
      el.innerHTML = html;  // vom Server erzeugt und maskiert
      if (ansicht && ansicht.contains(el)) anpassen();
      var offen = el.querySelector("[data-pending]");
      var pause = offen ? parseInt(offen.getAttribute("data-pending"), 10) || 0 : 0;
      if (!pause || versuch >= MAX_NACHLADEN) return null;
      return new Promise(function (fertig) { setTimeout(fertig, pause * 1000); }).then(function () {
        return el.isConnected ? ladeBaustein(nummer, el, versuch + 1) : null;
      });
    }).catch(function () { delete el.dataset.loadingNow; fehler(); });
  }

  // ---------- Größe ----------

  var blaettern = null;

  // So groß wie möglich, ohne dass etwas unten herausfällt. Unter der Mindestgröße (aus 3 bis 5 m nicht
  // mehr lesbar) wird nicht weiter verkleinert, sondern in Schritten geblättert.
  function anpassen(dauer) {
    if (!ansicht) return;
    if (dauer) ansicht.dataset.dauer = dauer;
    clearInterval(blaettern);
    flaeche.scrollTop = 0;
    if (ansicht.classList.contains("tafel-webseite")) return;  // füllt die Fläche von selbst, in normaler Größe
    var mass = Math.max(window.innerHeight / 1080, 0.6);
    var zoom = 2.4;
    for (; zoom > 1.5; zoom -= 0.05) {
      ansicht.style.zoom = (zoom * mass).toFixed(3);
      if (flaeche.scrollHeight <= flaeche.clientHeight + 1 && flaeche.scrollWidth <= flaeche.clientWidth + 1) return;
    }
    ansicht.style.zoom = (1.5 * mass).toFixed(3);
    var schritte = Math.ceil(flaeche.scrollHeight / flaeche.clientHeight - 0.02);
    if (schritte < 2) return;
    var takt = Math.max((parseFloat(ansicht.dataset.dauer) || 30) / schritte, 4) * 1000;
    var schritt = 0;
    blaettern = setInterval(function () {
      schritt = (schritt + 1) % schritte;
      flaeche.scrollTo({top: schritt * flaeche.clientHeight, behavior: "smooth"});
    }, takt);
  }

  // ---------- Start ----------

  var uhr = root.querySelector("[data-uhr]");
  function ticken() { uhr.textContent = uhrzeit(Date.now()); }
  ticken();
  setInterval(ticken, 1000);
  setInterval(puls, PULS);
  window.addEventListener("resize", function () { anpassen(); });
  window.addEventListener("offline", fehler);
  window.addEventListener("online", puls);
  // Ein Klick irgendwo schaltet auf Vollbild (Browser erlauben das nur nach einer Eingabe).
  document.addEventListener("click", function () {
    if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(function () { /* nicht erlaubt: Kiosk-Modus nutzen */ });
    }
  });
  // Eine fremde Webseite kann sich den Fokus per Skript holen, trotz „inert“: Tasten kämen dann bei ihr an.
  window.addEventListener("blur", function () {
    setTimeout(function () {  // erst danach steht in activeElement, wer den Fokus hat
      var aktiv = document.activeElement;
      if (aktiv && aktiv.tagName === "IFRAME") { aktiv.blur(); window.focus(); }
    }, 0);
  });
  // Bildschirm nicht einschlafen lassen, wo der Browser es anbietet
  function wach() {
    if (navigator.wakeLock && document.visibilityState === "visible") navigator.wakeLock.request("screen").catch(function () { /* egal */ });
  }
  document.addEventListener("visibilitychange", wach);
  wach();
  zeige();
})();
