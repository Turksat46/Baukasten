"""Shopfloor-Welle 3: Rückverfolgbarkeit, Werkzeug-Standzeiten, Störungswissen, Schichtbericht.

Eigener Zufall (R), damit sich die Daten der anderen Apps nicht verschieben. Die Skripte stehen als Text in
dieser Datei; geteilte Teile (Zählerstand fortschreiben, Bericht bauen) nutzen Zeitplan und Button gemeinsam.
"""
import json
import random

from helfer import APPS, LINIEN, SCHICHTEN, app, b, f, freigeben, page, script, t
from stammdaten import STATION_NAMEN, STOERCODES

R = random.Random(3033)
STUNDEN = "gmd-stammdaten:maschinenstunden"


def nur_lesen(tabelle):
    """Tabelle, die eine Quelle oder ein Skript füllt: in der Oberfläche nicht anlegen, ändern, löschen."""
    return {**tabelle, "allow_create": False, "allow_edit": False, "allow_delete": False}


def daten(slug, tabelle):
    return next(a for a in APPS if a["slug"] == slug)["beispieldaten"][tabelle]


# ================================================================ 1 Rückverfolgbarkeit (Q-Prüfer, Meister)
freigeben("gmd-fehlerteile", "fehlerteile", "gmd-rueckverfolgung", "gmd-schichtbericht")
freigeben("gmd-fehlerteile", "fehlerarten", "gmd-rueckverfolgung", "gmd-schichtbericht")
freigeben("gmd-fehlerteile", "sperrungen", "gmd-rueckverfolgung", "gmd-schichtbericht")

# Teil: (Sachnummer, Linie, Prozessschritte (Schritt, Merkmal, Einheit, unten, oben, Station der Linie oder (Linie, Station)),
#        Komponenten (Name, Kürzel, Lieferant))
_SCHRAUBEN = [("Verschraubung", "Drehmoment", "Nm", 23, 27), ("Verschraubung", "Drehwinkel", "°", 40, 90)]
BAUPLAN = {
    "Zahnstange": ("4711.110", 0, [("Fertigen", "Durchmesser Lagersitz", "mm", 23.95, 24.05, 0), ("Härten", "Oberflächenhärte", "HRC", 58, 62, (4, 1)),
                                   ("Endprüfung", "Rissprüfung (Signal)", "%", 0, 30, (3, 0))],
                   [("Stangenmaterial", "ST", "Stahlwerk Nord"), ("Härtelos", "HL", "Härterei intern")]),
    "Ritzel": ("4711.120", 0, [("Fertigen", "Zahnweite", "mm", 11.95, 12.05, 0), ("Endprüfung", "Rundlauf", "µm", 0, 25, (3, 0))],
               [("Schmiederohling", "SR", "Schmiede Tal"), ("Härtelos", "HL", "Härterei intern")]),
    "Lenkgetriebe": ("4712.200", 1, [("Fügen", "Einpresskraft Ritzel", "kN", 8, 12, 1), ("Fügen", "Einpressweg", "mm", 14.8, 15.2, 1),
                                     *[(*s, 2) for s in _SCHRAUBEN], ("Endprüfung", "Lenkmoment", "Nm", 1.2, 1.8, (3, 0))],
                     [("Gehäuse", "GH", "Gießerei Ost"), ("Schraubensatz", "SC", "Schrauben Weber"), ("Dichtring", "DR", "Dichtungen Süd")]),
    "Servoeinheit": ("4713.300", 2, [("Fügen", "Einpresskraft Motor", "kN", 4, 7, 0), *[(*s, 1) for s in _SCHRAUBEN],
                                     ("Endprüfung", "Geräusch", "dB(A)", 0, 52, (3, 1))],
                     [("Motor", "MO", "Antriebe West"), ("Steuergerät", "SG", "Elektronik Alb"), ("Schraubensatz", "SC", "Schrauben Weber")]),
    "Spurstange": ("4714.400", 5, [*[(*s, 0) for s in _SCHRAUBEN], ("Endprüfung", "Spaltmaß", "mm", 0.1, 0.3, (3, 0))],
                   [("Kugelzapfen", "KZ", "Umformtechnik Rems"), ("Faltenbalg", "FB", "Dichtungen Süd"), ("Schraubensatz", "SC", "Schrauben Weber")]),
}
# Chargen je Komponente; gesperrte Lose aus „Fehlerteile & Sperrung“ stecken wirklich in Teilen
_chargen, _lose = {}, {}
for _s in daten("gmd-fehlerteile", "sperrungen"):
    if _s["los"] not in _lose.setdefault(_s["teil"], []):
        _lose[_s["teil"]].append(_s["los"])
for _teil, (_nr, _linie, _schritte, _komp) in BAUPLAN.items():
    for _i, (_name, _kurz, _lieferant) in enumerate(_komp):
        _eigene = [f"{_kurz}-26{R.randint(40, 51)}{R.randint(100, 999)}" for _n in range(3)]
        _chargen.setdefault((_teil, _name) if _i == 0 else _name, (_name, _lieferant, []))[2].extend(
            _eigene + (_lose.get(_teil, []) * 2 if _i == 0 else []))  # doppelt: Zu einer Sperrung gehören mehrere Teile

teile, schritte, komponenten = [], [], []


def _baue(dmc, teil, alter, fehler=""):
    nummer, linie, plan, komp = BAUPLAN[teil]
    minuten = R.randint(6 * 60, 21 * 60)
    ergebnis = "i. O."
    for nr, (schritt, merkmal, einheit, unten, oben, station) in enumerate(plan, 1):
        mitte, breite = (unten + oben) / 2, (oben - unten) / 2
        wert = mitte + breite * R.uniform(-0.75, 0.75)
        if (fehler == "Drehmoment Verschraubung NOK" and merkmal == "Drehmoment") or (
                fehler == "Endprüfung Lenkmoment NOK" and merkmal == "Lenkmoment") or (
                fehler == "Riss Verzahnung" and schritt == "Endprüfung") or (
                fehler == "Durchmesser außer Toleranz" and merkmal.startswith("Durchmesser")):
            wert = unten - breite * R.uniform(0.3, 0.9) if merkmal == "Drehmoment" else oben + breite * R.uniform(0.3, 0.9)
        ok = "i. O." if unten <= wert <= oben else "n. i. O."
        ergebnis = ok if ok != "i. O." else ergebnis
        minuten += R.randint(2, 9)
        ort, platz = station if isinstance(station, tuple) else (linie, station)
        schritte.append({"dmc": dmc, "nr": nr, "schritt": schritt, "merkmal": merkmal, "wert": round(wert, 3 if breite < 0.1 else 2),
                         "einheit": einheit, "unten": unten, "oben": oben, "ergebnis": ok, "station": STATION_NAMEN[ort][platz],
                         "datum": f"@{alter}", "uhrzeit": f"{minuten // 60:02d}:{minuten % 60:02d}"})
    standort = "Sperrlager" if fehler else ("In Fertigung" if alter > -2 else R.choices(
        ["Versandlager", "Ausgeliefert"], [3, 1] if alter > -6 else [1, 4])[0])
    teile.append({"dmc": dmc, "teil": teil, "sachnummer": nummer, "linie": LINIEN[linie], "gefertigt": f"@{alter}",
                  "ergebnis": ergebnis, "standort": standort})
    for i, (name, _kurz, lieferant) in enumerate(komp):
        komponenten.append({"dmc": dmc, "komponente": name, "charge": R.choice(_chargen[(teil, name) if i == 0 else name][2]),
                            "lieferant": lieferant, "teil": teil, "linie": LINIEN[linie], "verbaut": f"@{alter}", "standort": standort})


_arten = [a["name"] for a in daten("gmd-fehlerteile", "fehlerarten")]
for _i, _ft in enumerate(daten("gmd-fehlerteile", "fehlerteile")):
    if _i % 8 != 7 and _ft["teil"] in BAUPLAN:  # jedes achte Fehlerteil fehlt im Spiegel: So sieht man auch den Hinweis dazu
        _alter = int(_ft["gefunden"][1:]) - 1 if str(_ft["gefunden"]).startswith("@") else -1
        _baue(_ft["dmc"], _ft["teil"], _alter, _arten[int(_ft["fehlerart"][1:]) - 1])
for _i in range(90):
    _teil = R.choice(list(BAUPLAN))
    _baue(f"{_teil[:2].upper()}26{R.randint(100000, 999999)}", _teil, -R.randint(1, 14))
chargen = [{"charge": c, "komponente": name, "lieferant": lieferant, "eingang": f"@-{R.randint(16, 45)}"}
           for name, lieferant, liste in _chargen.values() for c in dict.fromkeys(liste)]

MES = "Aus dem MES gespiegelt, hier nur lesen."
LEBENSLAUF_CODE = """
def in_ordnung(zeile):
    return (zeile["ergebnis"] or "").replace(" ", "").lower() in ("i.o.", "io")


code = (params.get("code") or "").strip()
teil = None
if code:
    # Der Scan findet auch klein geschriebene Codes; die Nummer des Treffers steht dann in der Adresse.
    if str(params.get("id") or "").isdigit():
        treffer = app.table("teile").get(int(params["id"]))
        teil = treffer if treffer and treffer["dmc"].lower() == code.lower() else None
    teil = teil or app.table("teile").first(dmc=code) or app.table("teile").first(dmc=code.upper())
dmc = teil["dmc"] if teil else code

warnungen, ungeprueft = [], []
if code:
    try:
        teile_offen = [r for r in app.table("gmd-fehlerteile:fehlerteile").filter(dmc=dmc)
                       if r["status"] not in ("Sonderfreigabe", "Freigegeben")]  # auch ein leerer Status zählt als offen
        if teile_offen:
            warnungen.append("Als Fehlerteil gemeldet, Status: " + ", ".join(sorted({r["status"] or "ohne Status" for r in teile_offen})) + ".")
    except ScriptError as fehler:
        print(fehler)
        ungeprueft.append("Fehlerteile")
    chargen = {k["charge"]: k["komponente"] for k in app.table("komponenten").filter(dmc=dmc)}
    try:
        for s in app.table("gmd-fehlerteile:sperrungen").all(limit=10000):
            if s["los"] in chargen and s["status"] not in ("Freigegeben", "Verschrottet"):
                warnungen.append(f"{chargen[s['los']]} aus gesperrter Charge {s['los']} ({s['nummer']}: {s['grund']}).")
    except ScriptError as fehler:
        print(fehler)
        ungeprueft.append("Sperrungen")
    if teil:
        # Nur ein klares „i. O.“ zählt. Jede andere Schreibweise aus der Quelle, auch leer, gilt als nicht in Ordnung.
        prozess = app.table("prozessschritte").filter(limit=10000, dmc=dmc)
        nok = [f"{p['schritt']} {p['merkmal'] or ''}".strip() for p in prozess if not in_ordnung(p)]
        if nok or not in_ordnung(teil):
            warnungen.append("Prozess nicht in Ordnung: " + (", ".join(nok) or f"Ergebnis des Teils „{teil['ergebnis'] or 'leer'}“") + ".")
        if not prozess:
            ungeprueft.append("Prozessschritte (keine vorhanden)")

if not code:
    ui.set("urteil", tone="info", title="Kein Teil gewählt", text="Teil auf der Seite „Scannen“ scannen.")
    for name in ("kopf", "schritte", "komponenten", "fehlerteile"):
        ui.hide(name)
elif warnungen:
    ui.set("urteil", tone="danger", title=f"{dmc}: nicht weiterverwenden", text="\\n".join(warnungen))
elif not teil:
    ui.set("urteil", tone="warning", title=f"{code}: im MES-Spiegel nicht gefunden",
           text="Code richtig gescannt? Sonst ist das Teil noch nicht gespiegelt oder nicht aus diesem Werk. "
                "Eine Sperrung ist zu diesem Code nicht bekannt; das heißt nicht, dass das Teil in Ordnung ist.")
elif ungeprueft:
    ui.set("urteil", tone="warning", title=f"{dmc}: nicht vollständig geprüft",
           text="Es fehlt: " + ", ".join(ungeprueft) + ". Bitte in „Fehlerteile & Sperrung“ und im MES nachsehen.")
else:
    ui.set("urteil", tone="success", title=f"{dmc}: in Ordnung", text="Alle Prozessschritte i. O., keine Sperrung und kein Fehlerteil bekannt.")
if code and not teil:
    for name in ("kopf", "schritte", "komponenten"):
        ui.hide(name)
"""
CHARGE_CODE = """
code = (params.get("code") or "").strip()
if not code:
    for name in ("urteil", "anzahl", "draussen", "werk", "teile", "sperrungen"):
        ui.hide(name)
else:
    zeilen = [z for z in app.table("komponenten").filter(limit=10000, charge=code)] or app.table("komponenten").filter(limit=10000, charge=code.upper())
    orte = {}
    for z in zeilen:
        orte[z["standort"] or "unbekannt"] = orte.get(z["standort"] or "unbekannt", 0) + 1
    verteilung = ", ".join(f"{n} {ort}" for ort, n in sorted(orte.items(), key=lambda o: -o[1]))
    try:
        sperren = [s for s in app.table("gmd-fehlerteile:sperrungen").all(limit=10000)
                   if (s["los"] or "").lower() == code.lower() and s["status"] not in ("Freigegeben", "Verschrottet")]
        stand = f"Gesperrt: {sperren[0]['nummer']}, {sperren[0]['grund']}." if sperren else "Diese Charge ist nicht gesperrt."
    except ScriptError as fehler:
        print(fehler)
        sperren, stand = [], "Ob die Charge gesperrt ist, ließ sich nicht prüfen (kein Zugriff auf die Sperrungen)."
    if not zeilen:
        ui.set("urteil", tone="warning", title=f"Charge {code}: kein Teil gefunden", text=stand + " Schreibweise prüfen, oder die Charge ist noch nicht verbaut.")
    else:
        ui.set("urteil", tone="danger" if sperren else "info", title=f"Charge {code}: {len(zeilen)} {'Teil' if len(zeilen) == 1 else 'Teile'} betroffen", text=f"{stand}\\n{verteilung}")
"""
app("gmd-rueckverfolgung", "Rückverfolgbarkeit", "🔎", "Q-Prüfer · Meister", "mittel",
    "Teil scannen und Lebenslauf sehen: Prozessdaten, Chargen, Sperrungen; Charge suchen und betroffene Teile finden",
    [nur_lesen(t("Teile", "teile",
                 f("Teile-ID (DMC)", "dmc", required=True), f("Teil", "teil"), f("Sachnummer", "sachnummer"), f("Linie", "linie"),
                 f("Gefertigt am", "gefertigt", "date"), f("Ergebnis", "ergebnis", "choice", ["i. O.", "n. i. O."]),
                 f("Standort", "standort"))),
     nur_lesen(t("Prozessschritte", "prozessschritte",
                 f("Teile-ID (DMC)", "dmc", required=True, liste=False), f("Nr.", "nr", "number"), f("Schritt", "schritt"),
                 f("Merkmal", "merkmal"), f("Wert", "wert", "decimal"), f("Einheit", "einheit"), f("Von", "unten", "decimal"),
                 f("Bis", "oben", "decimal"), f("Ergebnis", "ergebnis", "choice", ["i. O.", "n. i. O."]), f("Station", "station"),
                 f("Datum", "datum", "date"), f("Uhrzeit", "uhrzeit"))),
     nur_lesen(t("Komponenten", "komponenten",
                 f("Teile-ID (DMC)", "dmc", required=True), f("Komponente", "komponente"), f("Charge", "charge"), f("Lieferant", "lieferant"),
                 f("Teil", "teil"), f("Linie", "linie", liste=False), f("Verbaut am", "verbaut", "date"), f("Standort", "standort"))),
     nur_lesen(t("Chargen", "chargen",
                 f("Charge", "charge", required=True), f("Komponente", "komponente"), f("Lieferant", "lieferant"),
                 f("Wareneingang", "eingang", "date")))],
    [page("Scannen", "scannen",
          b("heading", text="Teil prüfen", subtitle="Code am Teil scannen: Prozessdaten, Chargen und Sperrungen", level="1"),
          b("scan", title="Teil scannen", entity="teile", field="dmc", target_page="lebenslauf", open_unknown=True, placeholder="DMC scannen"),
          b("scan", title="Charge scannen", entity="chargen", field="charge", target_page="charge", open_unknown=True,
            placeholder="Charge auf dem Behälter-Etikett"),
          b("table", title="Zuletzt gemeldete Fehlerteile", entity="gmd-fehlerteile:fehlerteile", where="Gefunden am >= heute-2",
            columns="dmc, teil, linie, fehlerart, fehlerort, gefunden, status", page_size=6, searchable=False, target_page="lebenslauf"),
          shopfloor=True),
     page("Lebenslauf", "lebenslauf",
          b("notice", name="urteil", title="Lebenslauf", text="Teil auf der Seite „Scannen“ scannen.", tone="info"),
          b("scan", title="Nächstes Teil", entity="teile", field="dmc", target_page="lebenslauf", open_unknown=True, placeholder="DMC scannen"),
          b("table", name="kopf", title="Teil", entity="teile", where="Teile-ID (DMC) = {code}", searchable=False),
          b("table", name="schritte", title="Prozessschritte", entity="prozessschritte", where="Teile-ID (DMC) = {code}",
            sort="nr", sort_dir="asc", searchable=False),
          b("table", name="komponenten", title="Verbaute Komponenten", entity="komponenten", where="Teile-ID (DMC) = {code}",
            columns="komponente, charge, lieferant, verbaut", searchable=False),
          b("table", name="fehlerteile", title="Fehlermeldungen zu diesem Teil", entity="gmd-fehlerteile:fehlerteile",
            where="Teile-ID (DMC) = {code}", columns="fehlerart, fehlerort, gefunden, status", 
            searchable=False),
          b("text", text=MES), nav=False, shopfloor=True),
     page("Chargensuche", "charge",
          b("heading", text="Chargensuche", subtitle="In welchen Teilen steckt diese Charge, und wo sind sie?", level="1"),
          b("scan", title="Charge scannen", entity="chargen", field="charge", target_page="charge", open_unknown=True, placeholder="Charge"),
          b("notice", name="urteil", title="Charge", text="Charge scannen oder unten auswählen.", tone="info"),
          b("stat", width=4, name="anzahl", label="Betroffene Teile", entity="komponenten", where="Charge = {code}"),
          b("stat", width=4, name="werk", label="Noch im Werk", entity="komponenten", where="Charge = {code}\nStandort != Ausgeliefert"),
          b("stat", width=4, name="draussen", label="Ausgeliefert", entity="komponenten", where="Charge = {code}\nStandort = Ausgeliefert",
            alarm_at="1"),
          b("table", name="teile", title="Betroffene Teile", entity="komponenten", where="Charge = {code}", sort="standort", sort_dir="asc",
            columns="dmc, teil, komponente, verbaut, standort", page_size=50, searchable=False, target_page="lebenslauf"),
          b("table", name="sperrungen", title="Sperrungen zu dieser Charge", entity="gmd-fehlerteile:sperrungen", where="Los / Charge = {code}",
            columns="nummer, teil, menge, lagerort, grund, gesperrt_am, status", searchable=False),
          b("button", label="Charge sperren (Fehlerteile & Sperrung)", target="url", url="/a/gmd-fehlerteile/p/sperrlager/", style="secondary"),
          b("table", title="Alle Chargen", entity="chargen", sort="eingang", page_size=10, target_page="charge"),
          b("text", text=MES)),
     page("Quelle", "quelle",
          b("heading", text="Woher kommen die Daten?", level="2"),
          b("notice", tone="warning", title="Beispieldaten, noch keine Verbindung zum MES",
            text="Teile, Prozessschritte, Komponenten und Chargen sind erfundene Daten in der Form, in der sie ein MES liefern würde. "
                 "Darum lassen sie sich hier nur lesen. Fehlerteile und Sperrungen sind echt verbunden: Sie kommen aus der App "
                 "„Fehlerteile & Sperrung“."),
          b("details", title="Weg 1: spiegeln (empfohlen)",
            text="Der Betrieb richtet das MES als Datenquelle mit Lese-Zugang ein. Danach je Tabelle eine Abfrage anlegen und in eine "
                 "Tabelle dieser App spiegeln, zum Beispiel alle 5 Minuten die Teile der letzten Wochen. Alle Seiten funktionieren wie "
                 "jetzt, auch wenn das MES gerade steht."),
          b("details", title="Weg 2: live abfragen",
            text="Ein Skript auf einer eigenen Seite fragt das MES mit dem gescannten Code. Gut für Einzelheiten, die niemand kopieren will. "
                 "Steht das MES, gibt es dort keine Auskunft."),
          b("text", text="Schritt für Schritt steht beides in docs/anleitungen/rueckverfolgbarkeit.md."),
          b("stat", width=4, label="Teile", entity="teile"), b("stat", width=4, label="Messwerte", entity="prozessschritte"),
          b("stat", width=4, label="Chargen", entity="chargen"),
          b("table", title="Teile", entity="teile", target_page="lebenslauf", sort="gefertigt"))],
    {"teile": teile, "prozessschritte": schritte, "komponenten": komponenten, "chargen": chargen},
    [script("Urteil zum Teil", LEBENSLAUF_CODE, page="lebenslauf"), script("Urteil zur Charge", CHARGE_CODE, page="charge")])


# ================================================================ 2 Werkzeug-Standzeiten (Einrichter, Werkzeugausgabe)
freigeben("gmd-stammdaten", "anlagen", "gmd-werkzeuge", "gmd-stoerwissen")
freigeben("gmd-stammdaten", "maschinenstunden", "gmd-werkzeuge", "gmd-stoerwissen", "gmd-schichtbericht")

AMPEL = ["🔴 Fällig", "🟡 Bald fällig", "🟢 Im Soll", "⚪ Kein Zähler"]
GRUENDE = ["Standmenge erreicht", "Verschleiß", "Bruch", "Umrüsten"]
# Typ: (Standmenge, Anlagen, Gewichte der Gründe)
WERKZEUGTYPEN = {"Räumnadel": (12000, ["ZS-RAEUM-1"], [6, 3, 1, 0]), "Wendeplatte": (1500, ["ZS-DREH-1"], [5, 3, 3, 1]),
                 "Schraubernuss": (60000, ["LG-SCHRAUB-1", "EPS-SCHRAUB-1"], [6, 3, 1, 0]), "Einpressstempel": (80000, ["LG-PRESS-1", "EPS-FUEGE-1"], [7, 2, 0, 1]),
                 "Prüfadapter": (40000, ["PR-PRUEF-1", "PR-PRUEF-2"], [3, 6, 1, 0]), "Induktor": (25000, ["HT-OFEN-1"], [4, 4, 2, 0]),
                 "Montagedorn": (30000, ["VM-MONT-1"], [6, 2, 1, 1])}
_letzte = {}
for _z in daten("gmd-stammdaten", "maschinenstunden"):
    if _z["datum"] != "stundentag:-0":
        _letzte[_z["anlage"]] = _z  # Stand vor einer Stunde; den Rest übernimmt das Skript
_auslastung = [1.09, 0.93, 0.61, 0.97, 0.34, 1.02, 0.55, 0.84, 0.12, 0.71, 0.88, 0.27, 0.45, 0.66, 0.05, 0.79]
werkzeuge, wechsel = [], []
for _typ, (_soll, _anlagen, _gewichte) in WERKZEUGTYPEN.items():
    for _anlage in _anlagen:
        for _platz in (1, 2) if len(_anlagen) == 1 else (1,):
            _stand, _stueck = _letzte[_anlage], int(_soll * _auslastung[len(werkzeuge) % len(_auslastung)])
            werkzeuge.append({"nummer": f"WZ-{len(werkzeuge) + 101}", "bezeichnung": f"{_typ} Platz {_platz}", "typ": _typ, "anlage": f"={_anlage}",
                              "standmenge": _soll, "stueck_vor": 0, "zaehler_einbau": _stand["zaehler"] - _stueck, "zaehler_aktuell": _stand["zaehler"],
                              "stand_datum": _stand["datum"], "stand_stunde": _stand["stunde"], "anlage_gezaehlt": _anlage,
                              "lagerort": f"Schrank {R.choice('ABC')}{R.randint(1, 9)}"})
            for _n in range(R.randint(2, 5)):
                _grund = R.choices(GRUENDE, _gewichte)[0]
                _ist = int(_soll * {"Standmenge erreicht": R.uniform(0.97, 1.12), "Verschleiß": R.uniform(0.6, 0.92),
                                    "Bruch": R.uniform(0.15, 0.7), "Umrüsten": R.uniform(0.3, 0.9)}[_grund])
                wechsel.append({"werkzeug": f"#{len(werkzeuge)}", "datum": f"@-{R.randint(1, 75)}", "schicht": R.choice(SCHICHTEN), "grund": _grund,
                                "typ": _typ, "soll": _soll, "stueck": _ist})

ZAEHLER_FUNKTIONEN = f"""
import datetime
MASCHINENSTUNDEN = "{STUNDEN}"
AMPEL = {json.dumps(AMPEL, ensure_ascii=False)}


def ampel(standmenge, stueck):
    if stueck is None or not standmenge:
        return AMPEL[3]
    return AMPEL[0] if stueck >= standmenge else (AMPEL[1] if stueck >= 0.8 * standmenge else AMPEL[2])


def stunden_seit(tag):
    \"\"\"Maschinenstunden ab diesem Tag (höchstens 31 Tage zurück) je Anlage, älteste zuerst.\"\"\"
    heute = datetime.date.today()
    ab = max(datetime.date.fromisoformat(tag) if tag else heute - datetime.timedelta(days=7), heute - datetime.timedelta(days=31))
    je_anlage = {{}}
    while ab <= heute + datetime.timedelta(days=1):  # einen Tag Luft: Die Uhr des Skripts kann in UTC gehen
        for z in app.table(MASCHINENSTUNDEN).filter(limit=10000, datum=ab.isoformat()):
            if z["zaehler"] is not None and z["stunde"]:
                je_anlage.setdefault(z["anlage"], []).append(z)
        ab += datetime.timedelta(days=1)
    for zeilen in je_anlage.values():
        zeilen.sort(key=lambda z: (z["datum"], z["stunde"], z["id"]))
    return je_anlage


def fortschreiben(w, zeilen):
    \"\"\"Zählerstand eines Werkzeugs nachziehen. Springt der Zähler zurück (Steuerung getauscht, genullt), bleibt das
    bisher Gezählte in „stueck_vor“ erhalten, und es zählt neu, was die Anlage in dieser Stunde gefertigt hat.\"\"\"
    vor, einbau, aktuell = w["stueck_vor"] or 0, w["zaehler_einbau"], w["zaehler_aktuell"]
    stand = (w["stand_datum"] or "", w["stand_stunde"] or "")
    for z in zeilen:
        zeit = (z["datum"], z["stunde"])
        if zeit < stand:
            continue
        if einbau is None:
            einbau = z["zaehler"]
        elif aktuell is not None and z["zaehler"] < aktuell:
            gefertigt = (z["gutteile"] or 0) + (z["schlechtteile"] or 0)
            neu = min(z["zaehler"], gefertigt) if zeit == stand and gefertigt else (gefertigt or z["zaehler"])
            vor, einbau = vor + max(aktuell - einbau, 0), z["zaehler"] - neu
        aktuell, stand = z["zaehler"], zeit
    return {{"stueck_vor": vor, "zaehler_einbau": einbau, "zaehler_aktuell": aktuell, "stand_datum": stand[0] or None, "stand_stunde": stand[1] or None}}


def stueck(w):
    if w["zaehler_aktuell"] is None or w["zaehler_einbau"] is None:
        return None
    return (w["stueck_vor"] or 0) + w["zaehler_aktuell"] - w["zaehler_einbau"]
"""
ZAEHLER_CODE = ZAEHLER_FUNKTIONEN + """

tabelle = app.table("werkzeuge")
alle = [w for w in tabelle.all(limit=10000) if w["anlage"]]
namen = {a["id"]: a["kurzname"] for a in app.table("gmd-stammdaten:anlagen").all(limit=10000)}
staende = [w["stand_datum"] or "" for w in alle]
stunden = stunden_seit("" if "" in staende else min(staende)) if alle else {}
geaendert = 0
for w in alle:
    neu = fortschreiben(w, stunden.get(namen.get(w["anlage"]), []))
    neu["ampel"] = ampel(w["standmenge"], stueck({**w, **neu}))
    if all(w[k] == v for k, v in neu.items()):
        continue
    jetzt = tabelle.get(w["id"])
    if jetzt and (jetzt["zaehler_einbau"], jetzt["stueck_vor"], jetzt["anlage"]) == (w["zaehler_einbau"], w["stueck_vor"], w["anlage"]):
        tabelle.update(w["id"], neu)  # sonst wurde gerade gewechselt; der nächste Lauf zählt von dort weiter
        geaendert += 1
message(f"Zählerstände übernommen: {geaendert} von {len(alle)} Werkzeugen geändert.")
"""
WERKZEUG_CODE = ZAEHLER_FUNKTIONEN + """

# Neues Werkzeug oder andere Anlage: ab dem jetzigen Zählerstand dieser Anlage zählen.
anlage = app.table("gmd-stammdaten:anlagen").get(int(record["anlage"])) if record.get("anlage") else None
kurz = anlage["kurzname"] if anlage else None
if kurz != record.get("anlage_gezaehlt"):
    bisher = stueck(record) or 0
    record.update({"stueck_vor": bisher, "zaehler_einbau": None, "zaehler_aktuell": None, "stand_datum": None, "stand_stunde": None})
    zeilen = stunden_seit("").get(kurz, []) if kurz else []
    if zeilen:
        record.update(fortschreiben(record, zeilen[-1:]))
    record["anlage_gezaehlt"] = kurz
record["ampel"] = ampel(record.get("standmenge"), stueck(record))
"""
WECHSEL_CODE = ZAEHLER_FUNKTIONEN + """

tabelle = app.table("werkzeuge")
if event["created"] and record.get("stueck") is None and record.get("werkzeug"):
    w = tabelle.get(int(record["werkzeug"]))
    kurz = w["anlage_gezaehlt"]
    try:
        w.update(fortschreiben(w, stunden_seit(w["stand_datum"]).get(kurz, [])))
    except ScriptError as fehler:
        print(fehler)  # ohne Maschinenstunden gilt der zuletzt übernommene Stand
    gezaehlt = stueck(w)
    record.update({"typ": w["typ"], "soll": w["standmenge"], "stueck": gezaehlt or 0, "gebucht_fuer": w["id"]})
    tabelle.update(w["id"], stueck_vor=0, zaehler_einbau=w["zaehler_aktuell"], zaehler_aktuell=w["zaehler_aktuell"],
                   stand_datum=w["stand_datum"], stand_stunde=w["stand_stunde"], ampel=ampel(w["standmenge"], None if gezaehlt is None else 0))
    message(f"{w['nummer']} gewechselt nach {gezaehlt or 0:,} von {w['standmenge'] or 0:,} Stück. Der Zähler beginnt bei 0.".replace(",", "."))
elif not event["created"] and record.get("gebucht_fuer"):
    # Bearbeiten bucht nie noch einmal. Rückgängig geht nur über „Storniert“, und nur beim letzten Wechsel des Werkzeugs.
    if record["werkzeug"] != record["gebucht_fuer"]:
        record["werkzeug"] = record["gebucht_fuer"]
        message("Das Werkzeug eines gebuchten Wechsels bleibt. Falsches Werkzeug? „Storniert“ ankreuzen und neu buchen.")
    if record.get("storniert") and not record.get("storno_gebucht"):
        spaeter = [r for r in app.table("wechsel").filter(limit=10000, werkzeug=record["gebucht_fuer"])
                   if r["id"] > record["id"] and r["gebucht_fuer"] and not r["storniert"]]
        if spaeter:
            record["storniert"] = False
            message("Nicht storniert: Das Werkzeug wurde danach schon wieder gewechselt.")
        else:
            w = tabelle.get(record["gebucht_fuer"])
            seit = max((stueck(w) or 0), 0)
            tabelle.update(w["id"], stueck_vor=record["stueck"] + seit, zaehler_einbau=w["zaehler_aktuell"],
                           ampel=ampel(w["standmenge"], record["stueck"] + seit))
            record["storno_gebucht"] = True
            message(f"Storniert. {w['nummer']} zählt weiter, als wäre nicht gewechselt worden.")
    elif record.get("storno_gebucht"):
        record["storniert"] = True  # ein Storno lässt sich nicht zurücknehmen; dann neu buchen
"""
STANDZEIT_CODE = """
gruppen = {}
for r in app.table("wechsel").all(limit=10000):
    if r["soll"] and r["stueck"] is not None and not r["storniert"]:
        gruppen.setdefault(r["typ"] or "ohne Typ", []).append(r)
zeilen = []
for typ, liste in gruppen.items():
    ist = sum(r["stueck"] for r in liste) / len(liste)
    soll = sum(r["soll"] for r in liste) / len(liste)
    gruende = {}
    for r in liste:
        gruende[r["grund"]] = gruende.get(r["grund"], 0) + 1
    haupt = max(gruende.items(), key=lambda g: g[1])
    zeilen.append((ist / soll, {"Werkzeugtyp": typ, "Wechsel": len(liste), "Ø Ist-Standmenge": f"{ist:,.0f}".replace(",", "."),
                                "Soll": f"{soll:,.0f}".replace(",", "."), "Erreicht": f"{100 * ist / soll:.0f} %",
                                "Häufigster Grund": f"{haupt[0]} ({haupt[1]}×)"}))
zeilen.sort(key=lambda z: z[0])
if zeilen:
    ui.set("typen", rows=[z[1] for z in zeilen])
else:
    ui.set("typen", text="Noch keine Wechsel gebucht.")
"""
app("gmd-werkzeuge", "Werkzeug-Standzeiten", "🛠️", "Einrichter · Werkzeugausgabe", "mittel",
    "Werkzeugwechsel nach Stückzahl: fällige Werkzeuge, Wechsel per Scan buchen, Standmenge Ist gegen Soll",
    [t("Werkzeuge", "werkzeuge",
       f("Nummer", "nummer", required=True), f("Bezeichnung", "bezeichnung", required=True), f("Ampel", "ampel", "choice", AMPEL, formular=False),
       f("Auslastung (%)", "auslastung", "decimal", formula="round((stueck_vor + zaehler_aktuell - zaehler_einbau) / standmenge * 100, 1)", formular=False),
       f("Reststandmenge", "rest", "number", formula="standmenge - (stueck_vor + zaehler_aktuell - zaehler_einbau)", formular=False),
       f("Anlage", "anlage", "reference", ref="gmd-stammdaten:anlagen", required=True), f("Typ", "typ", "choice", list(WERKZEUGTYPEN), required=True),
       f("Standmenge (Stück)", "standmenge", "number", required=True), f("Lagerort Ersatz", "lagerort"),
       f("Stück seit Einbau", "stueck", "number", formula="stueck_vor + zaehler_aktuell - zaehler_einbau", formular=False, liste=False),
       f("Zähler beim Einbau", "zaehler_einbau", "number", formular=False, liste=False),
       f("Zähler jetzt", "zaehler_aktuell", "number", formular=False, liste=False),
       f("Stück vor Zählerwechsel", "stueck_vor", "number", formular=False, liste=False),
       f("Stand vom", "stand_datum", "date", formular=False, liste=False), f("Stand Stunde", "stand_stunde", formular=False, liste=False),
       f("Gezählt an", "anlage_gezaehlt", formular=False, liste=False)),
     {**t("Wechsel", "wechsel",
          f("Werkzeug", "werkzeug", "reference", ref="werkzeuge", required=True), f("Datum", "datum", "date", required=True, vor="heute"),
          f("Schicht", "schicht", "choice", SCHICHTEN, vor="aktuelle-schicht"), f("Grund", "grund", "choice", GRUENDE, required=True),
          f("Gefertigt (Stück)", "stueck", "number", formular=False), f("Standmenge (Soll)", "soll", "number", formular=False),
          f("Erreicht (%)", "erreicht", "decimal", formula="round(stueck / soll * 100, 1)", formular=False),
          f("Bemerkung", "bemerkung", liste=False), f("Storniert (falsch gebucht)", "storniert", "bool"),
          f("Typ", "typ", "choice", list(WERKZEUGTYPEN), formular=False, liste=False),
          f("Gebucht für", "gebucht_fuer", "number", formular=False, liste=False),
          f("Storno gebucht", "storno_gebucht", "bool", formular=False, liste=False)), "allow_delete": False}],
    [page("Fällige Wechsel", "faellig",
          b("heading", text="Fällige Wechsel", subtitle="Nach gefertigter Stückzahl, nicht nach Kalender", level="1"),
          b("scan", width=6, title="Gewechselt? Werkzeug scannen", entity="wechsel", field="werkzeug", mode="new",
            prefill="datum=heute; schicht=aktuelle-schicht", placeholder="z. B. WZ-101"),
          b("stat", width=3, label="Fällig (ab 100 %)", entity="werkzeuge", where="Auslastung (%) >= 100", alarm_at="1"),
          b("stat", width=3, label="Bald fällig (ab 80 %)", entity="werkzeuge", where="Auslastung (%) >= 80\nAuslastung (%) < 100", warn_at="1"),
          b("table", title="Wechseln und vorbereiten", entity="werkzeuge", where="Auslastung (%) >= 80", sort="auslastung", searchable=False,
            columns="nummer, bezeichnung, ampel, auslastung, rest, anlage, lagerort", target_page="werkzeug"),
          b("button", label="Zählerstände jetzt übernehmen", target="script", script="zahlerstande-jetzt-ubernehmen", style="secondary"),
          shopfloor=True),
     page("Wechsel buchen", "wechsel",
          b("heading", text="Wechsel buchen", subtitle="Setzt den Zähler des Werkzeugs auf 0", level="1"),
          b("scan", title="Werkzeug scannen", entity="wechsel", field="werkzeug", mode="new", prefill="datum=heute; schicht=aktuelle-schicht",
            placeholder="z. B. WZ-101"),
          b("form", width=6, entity="wechsel", submit_label="Wechsel buchen"),
          b("notice", width=6, title="Falsch gebucht?", tone="info",
            text="In der Liste „Bearbeiten“ und „Storniert“ ankreuzen. Das Werkzeug zählt dann weiter, als wäre nicht gewechselt worden. "
                 "Andere Änderungen an einem Wechsel lassen den Zähler in Ruhe."),
          b("table", title="Letzte Wechsel", entity="wechsel", sort="datum", page_size=10), shopfloor=True),
     page("Auswertung", "auswertung",
          b("heading", text="Standzeit je Werkzeugtyp", subtitle="Wo hält das Werkzeug nicht, was die Standmenge verspricht?", level="2"),
          b("output", name="typen", label="Ist gegen Soll, schlechteste zuerst"),
          b("chart", width=6, label="Ø erreichte Standmenge je Typ (%)", entity="wechsel", field="typ", agg="avg", value_field="erreicht",
            where="Storniert = nein"),
          b("chart", width=6, label="Gründe für den Wechsel", entity="wechsel", field="grund", where="Storniert = nein"),
          b("pivot", width=6, title="Typ × Grund", entity="wechsel", row_field="typ", col_field="grund", where="Storniert = nein"),
          b("table", width=6, title="Zu früh gewechselt (unter 80 %)", entity="wechsel", where="Erreicht (%) < 80\nStorniert = nein",
            columns="werkzeug, datum, grund, stueck, erreicht", sort="erreicht", sort_dir="asc", page_size=8, searchable=False)),
     page("Werkzeuge", "werkzeuge",
          b("table", title="Alle Werkzeuge", entity="werkzeuge", sort="auslastung", target_page="werkzeug"),
          b("form", width=6, entity="werkzeuge", submit_label="Werkzeug anlegen"),
          b("notice", width=6, title="So wird gezählt", tone="info",
            text="Ein Skript übernimmt alle 15 Minuten den Zählerstand der Anlage aus „Stammdaten Shopfloor“ (Maschinenstunden). "
                 "Ein neues Werkzeug beginnt beim jetzigen Stand. Wird der Zähler der Anlage genullt, zählt das Werkzeug weiter. "
                 "„⚪ Kein Zähler“: Die Anlage liefert keinen Zählerstand.")),
     page("Werkzeug", "werkzeug",
          b("detail", entity="werkzeuge", title="Werkzeug"),
          b("related_list", entity="wechsel", ref_field="werkzeug", title="Bisherige Wechsel", show_add=False), nav=False, shopfloor=True)],
    {"werkzeuge": werkzeuge, "wechsel": wechsel},
    [script("Zählerstände übernehmen", ZAEHLER_CODE, trigger="schedule", interval=15),
     script("Zählerstände jetzt übernehmen", ZAEHLER_CODE, trigger="button"),
     script("Werkzeug: Zähler zuordnen", WERKZEUG_CODE, trigger="save", entity="werkzeuge"),
     script("Wechsel buchen", WECHSEL_CODE, trigger="save", entity="wechsel"),
     script("Standzeit je Typ", STANDZEIT_CODE, page="auswertung")])


# ================================================================ 3 Störungswissen (Instandhalter)
freigeben("gmd-andon", "stoerungen", "gmd-stoerwissen", "gmd-schichtbericht")

GEFAHREN = ["Absperren und sichern (LOTO)", "Anlage anhalten, Schutzbereich beachten", "Keine besondere Gefahr"]
# (Code, Störungsbild wie im Andon, Titel, Anlage, Gefahr, Hinweis, Schritte, Minuten, Ersatzteil, ja, nein, Foto)
_L = [
    ("E205", "Schrauber NOK", "Schraubernuss verschlissen: Nuss tauschen", "LG-SCHRAUB-1", 1, "Spindel kann nachlaufen, bis zum Stillstand warten.",
     ["Letzte fünf Kurven ansehen: Drehmoment fällt, Winkel steigt?", "Nuss abziehen und Sechskant gegen eine neue halten", "Nuss tauschen, Sicherungsring prüfen",
      "Wechsel in „Werkzeug-Standzeiten“ buchen", "Drei Teile verschrauben und Kurve prüfen"], 12, "Schraubernuss SW 13, Schrank A3", 14, 1, "schraubernuss.jpg"),
    ("E205", "Schrauber NOK", "Schraube schräg angesetzt: Zuführung reinigen", "LG-SCHRAUB-1", 1, "Zuführung drucklos machen.",
     ["Zuführschlauch abziehen", "Späne und Klebereste ausblasen", "Mundstück auf Grat prüfen"], 20, "", 6, 4, ""),
    ("E205", "Schrauber NOK", "Drehmomentaufnehmer driftet: Nullabgleich", "EPS-SCHRAUB-1", 2, "",
     ["Schraubprogramm anhalten", "Nullabgleich am Bediengerät starten", "Mit Referenzaufnehmer gegenprüfen", "Abweichung über 2 %: Aufnehmer tauschen"], 25,
     "Drehmomentaufnehmer 50 Nm", 5, 0, ""),
    ("E101", "Ritzel fehlen am Band", "Vereinzeler klemmt: Schieber lösen", "LG-PRESS-1", 1, "Quetschstelle am Schieber.",
     ["Automatik aus", "Teil von Hand aus der Führung nehmen", "Schieber auf Leichtgang prüfen und reinigen", "Leerfahrt, dann Automatik"], 8, "", 11, 2, ""),
    ("E101", "Ritzel fehlen am Band", "Anwesenheitssensor verstellt", "ZS-DREH-1", 2, "",
     ["Sensor-LED beobachten: Teil da, LED aus?", "Abstand auf 2 mm einstellen", "Halter mit Schraubensicherung festziehen"], 10, "Näherungsschalter M12", 7, 1, ""),
    ("E310", "Lichtschranke verschmutzt", "Lichtgitter reinigen und ausrichten", "EPS-FUEGE-1", 1, "Lichtgitter nie überbrücken.",
     ["Sender und Empfänger mit weichem Tuch reinigen", "Ausrichtanzeige: alle Segmente grün", "Halter auf Schlagspuren prüfen", "Schutzfunktion mit Prüfstab testen"],
     6, "", 19, 1, "lichtgitter.jpg"),
    ("E310", "Lichtschranke verschmutzt", "Kabelbruch am Empfänger", "VM-MONT-1", 0, "Schaltschrank nur durch Elektrofachkraft.",
     ["Hauptschalter aus, abschließen, Schild anbringen", "Spannungsfreiheit prüfen", "Leitung durchmessen, besonders an der Schleppkette", "Leitung tauschen, Schutzfunktion testen"],
     45, "Anschlussleitung M12, 8-polig, 10 m", 4, 1, ""),
    ("E412", "Roboter Kollision", "Räumnadel gebrochen: Nadel tauschen", "ZS-RAEUM-1", 0, "Hydraulik drucklos machen, scharfe Bruchkanten.",
     ["Hauptschalter aus, abschließen, Schild anbringen", "Hydraulikspeicher entspannen, Manometer auf 0", "Bruchstücke mit Zange entfernen, nichts mit der Hand",
      "Nadel tauschen, Halter auf Risse prüfen", "Erstes Teil messen lassen"], 55, "Räumnadel, Schrank B2", 8, 0, ""),
    ("E412", "Roboter Kollision", "Wendeplatte ausgebrochen: Platte und Unterlage tauschen", "ZS-DREH-1", 1, "Werkstück und Futter sind heiß.",
     ["Spindel anhalten, Tür öffnen", "Platte und Unterlage tauschen", "Werkzeugkorrektur zurücksetzen", "Durchmesser am ersten Teil messen"], 15, "Wendeplatte, Schrank C1", 12, 2, ""),
    ("E520", "Hydraulikdruck niedrig", "Kupplung undicht: Leckage suchen", "PR-PRUEF-2", 0, "Schläuche können peitschen: vor dem Trennen drucklos machen.",
     ["Wartungseinheit absperren und entlüften", "Mit Lecksuchspray an Kupplungen und Verteiler suchen", "O-Ring oder Kupplung tauschen", "Druck 10 Minuten beobachten"],
     30, "O-Ring-Satz Kupplung NW 7", 9, 2, ""),
    ("E520", "Hydraulikdruck niedrig", "Filter der Wartungseinheit zu", "VM-MONT-1", 0, "Vor dem Öffnen entlüften.",
     ["Druckdifferenz am Filter ablesen: über 0,5 bar tauschen", "Absperren, entlüften", "Filterelement tauschen, Kondensat ablassen"], 15, "Filterelement 5 µm", 5, 1, ""),
    ("", "Greifer klemmt", "Greiferbacken reinigen und fetten", "LG-PRESS-1", 1, "Roboter in Wartungsstellung fahren.",
     ["Backen von Hand bewegen: ruckfrei?", "Führung reinigen, dünn fetten", "Endlagen prüfen"], 12, "", 6, 1, ""),
    ("", "Prüfstand Fehlercode 217", "Prüfadapter tauschen und Nullpunkt setzen", "PR-PRUEF-2", 2, "",
     ["Gutteil zweimal prüfen: Streuung über 0,1 Nm?", "Adapter tauschen", "Nullpunkt mit Kalibrierteil setzen", "Referenzteil gut und schlecht prüfen"], 18, "Prüfadapter, Schrank A7", 10, 2, ""),
    ("", "SPS-Kommunikation gestört", "Feldbus-Stecker an der Schleppkette prüfen", "HT-OFEN-1", 0, "Ofen heiß und unter Spannung.",
     ["Busdiagnose öffnen: ab welchem Teilnehmer?", "Hauptschalter aus, abschließen", "Stecker auf Bruch prüfen, Schirm auflegen", "Bus neu starten"], 40, "Busstecker", 3, 2, ""),
    ("E205", "Schrauber NOK", "Schraubencharge prüfen lassen", "", 2, "", ["Charge am Behälter mit „Rückverfolgbarkeit“ suchen", "Häufen sich Fehler in einer Charge: Q-Prüfer rufen"], 10, "", 1, 0, ""),
]
CODES = [("E101", "Teil fehlt"), ("E205", "Drehmoment nicht erreicht"), ("E310", "Lichtgitter unterbrochen"), ("E412", "Werkzeugbruch"), ("E520", "Druckluft niedrig")]
assert [" ".join(c) for c in CODES] == STOERCODES  # dieselben Codes wie in den Maschinenstunden
loesungen, belege = [], []
for _i, (_code, _bild, _titel, _anlage, _gefahr, _hinweis, _schritte, _min, _ersatz, _ja, _nein, _foto) in enumerate(_L, 1):
    _e = {"titel": _titel, "stoerungsbild": _bild, "gefahr": GEFAHREN[_gefahr], "gefahr_hinweis": _hinweis,
          "schritte": "\n".join(f"{n}. {s}" for n, s in enumerate(_schritte, 1)), "dauer": _min, "ersatzteil": _ersatz, "geholfen": _ja, "nicht_geholfen": _nein}
    if _code:
        _e["stoercode"] = f"={_code}"
    if _anlage:
        _e["anlage"] = f"={_anlage}"
    if _foto:
        _e["foto"] = "bild:" + _foto
    loesungen.append(_e)
    for _erg in ["Ja"] * _ja + ["Nein"] * _nein:
        belege.append({"loesung": f"#{_i}", "ergebnis": _erg, "datum": f"@-{R.randint(1, 120)}", "schicht": R.choice(SCHICHTEN)})
R.shuffle(belege)


def beleg_code(ergebnis):
    return f"""
import time
nummer = str(params.get("id") or "")
loesung = app.table("loesungen").get(int(nummer)) if nummer.isdigit() else None
if not loesung:
    raise ScriptError("Bitte zuerst eine Lösung öffnen.")
zuletzt = session.get("beleg") or {{}}
if zuletzt.get("loesung") == loesung["id"] and time.time() - zuletzt.get("zeit", 0) < 300:
    message("An diesem Gerät schon gezählt. Eine weitere Rückmeldung geht in 5 Minuten.")
else:
    belege = app.table("belege")
    belege.create(loesung=loesung["id"], ergebnis="{ergebnis}", datum=(schicht or vorige_schicht or {{}}).get("datum"),
                  schicht=(schicht or {{}}).get("name"))
    app.table("loesungen").update(loesung["id"], geholfen=belege.count(loesung=loesung["id"], ergebnis="Ja"),
                                  nicht_geholfen=belege.count(loesung=loesung["id"], ergebnis="Nein"))
    session["beleg"] = {{"loesung": loesung["id"], "zeit": time.time()}}
    message("Danke! Die Rückmeldung zählt für die Rangliste.")
"""


LOESUNG_CODE = """
nummer = str(params.get("id") or "")
w = app.table("loesungen").get(int(nummer)) if nummer.isdigit() else None
if not w:
    ui.set("gefahr", tone="info", title="Keine Lösung gewählt", text="Über „Suche“ eine Lösung öffnen.")
    for name in ("ja", "nein"):
        ui.hide(name)
else:
    hinweis = w["gefahr_hinweis"] or ""
    if (w["gefahr"] or "").startswith("Absperren"):
        ui.set("gefahr", tone="danger", title="Zuerst: absperren und sichern", text="Hauptschalter aus, abschließen, Schild anbringen, Energiefreiheit prüfen.\\n" + hinweis)
    elif (w["gefahr"] or "").startswith("Anlage anhalten"):
        ui.set("gefahr", tone="warning", title="Zuerst: Anlage anhalten", text=hinweis or "Schutzbereich beachten.")
    else:
        ui.set("gefahr", tone="success", title="Keine besondere Gefahr bekannt", text=hinweis or "Trotzdem hinsehen, bevor du anfängst.")
"""
TREFFER_CODE = """
code = (params.get("code") or "").strip()
anlage = (params.get("anlage") or "").strip()
if not anlage:
    ui.hide("genau")
if not code:
    ui.set("urteil", tone="info", title="Kein Störcode gewählt", text="Auf der Seite „Suche“ einen Störcode scannen.")
    ui.hide("alle")
else:
    treffer = [c for c in app.table("stoercodes").all() if c["code"].lower() == code.lower()]
    anzahl = app.table("loesungen").count(stoercode=treffer[0]["id"]) if treffer else 0
    name = f"{treffer[0]['code']} {treffer[0]['bedeutung'] or ''}" if treffer else code
    if anzahl:
        ui.set("urteil", tone="info", title=name, text=f"{anzahl} Lösungen, bewährteste zuerst." if anzahl > 1 else "Eine Lösung bekannt.")
    else:
        ui.set("urteil", tone="warning", title=f"{name}: noch keine Lösung", text="Störung behoben? Dann bitte die Lösung erfassen, damit die nächste Schicht sie findet.")
"""
STOERUNG_CODE = """
nummer = str(params.get("id") or "")
s = app.table("gmd-andon:stoerungen").get(int(nummer)) if nummer.isdigit() else None
if not s:
    ui.set("urteil", tone="info", title="Keine Störung gewählt", text="Auf der Seite „Offene Störungen“ eine Störung öffnen.")
    ui.hide("gleich")
else:
    gleich = [w for w in app.table("loesungen").all() if (w["stoerungsbild"] or "").lower() == (s["titel"] or "").lower()]
    text = f"{s['linie']} · {s['kategorie'] or 'ohne Kategorie'} · {s['status']}"
    if gleich:
        ui.set("urteil", tone="info", title=s["titel"], text=text)
    else:
        ui.set("urteil", tone="warning", title=f"{s['titel']}: noch keine Lösung", text=text + "\\nNach dem Beheben bitte die Lösung erfassen. Unter „Suche“ lässt sich auch nach dem Störcode suchen.")
"""
LUECKEN_CODE = f"""
import datetime
bekannt = {{c["id"]: c["code"] for c in app.table("stoercodes").all()}}
anlagen = {{a["id"]: a["kurzname"] for a in app.table("gmd-stammdaten:anlagen").all()}}
gedeckt = {{(anlagen.get(w["anlage"]), bekannt.get(w["stoercode"])) for w in app.table("loesungen").all()}}
minuten = {{}}
for tag in range(8):
    datum = (datetime.date.today() - datetime.timedelta(days=tag)).isoformat()
    for z in app.table("{STUNDEN}").filter(limit=10000, datum=datum):
        if z["stoercode"] and z["stillstand_min"]:
            minuten[(z["anlage"], z["stoercode"])] = minuten.get((z["anlage"], z["stoercode"]), 0) + z["stillstand_min"]
luecken = [(m, a, c) for (a, c), m in minuten.items() if (a, c.split(" ")[0]) not in gedeckt]
luecken.sort(reverse=True)
if luecken:
    ui.set("luecken", rows=[{{"Anlage": a, "Störcode": c, "Stillstand": f"{{m:.0f}} min"}} for m, a, c in luecken[:8]])
elif minuten:
    ui.set("luecken", text="Zu jedem Störcode mit Stillstand gibt es an dieser Anlage eine Lösung.")
else:
    ui.set("luecken", text="Kein Stillstand mit Störcode in den letzten 8 Tagen.")
"""
_ANLAGE = dict(entity="gmd-stammdaten:anlagen", field="kurzname", target_page="anlage", open_unknown=True)
_RANG = dict(entity="loesungen", sort="bewaehrung", target_page="loesung", searchable=False,
             columns="titel, gefahr, anlage, stoercode, dauer, ersatzteil, geholfen, bewaehrung")
app("gmd-stoerwissen", "Störungswissen", "🧠", "Instandhalter", "mittel",
    "Bewährte Lösungen je Anlage und Störcode, Rangliste nach „hat geholfen“, Sicherheit zuerst. "
    "KI-Vorschläge wären über MCP möglich, sind aber nicht eingeschaltet",
    [t("Störcodes", "stoercodes", f("Code", "code", required=True), f("Bedeutung", "bedeutung", required=True)),
     t("Lösungen", "loesungen",
       f("Lösung", "titel", required=True), f("Gefahr", "gefahr", "choice", GEFAHREN, required=True), f("Worauf achten?", "gefahr_hinweis", liste=False),
       f("Anlage", "anlage", "reference", ref="gmd-stammdaten:anlagen"), f("Störcode", "stoercode", "reference", ref="stoercodes"),
       f("Störungsbild", "stoerungsbild"), f("Schritte", "schritte", "longtext", required=True, liste=False), f("Dauer (min)", "dauer", "number"),
       f("Ersatzteil", "ersatzteil"), f("Foto", "foto", "photo", liste=False), f("Hat geholfen", "geholfen", "number", formular=False),
       f("Hat nicht geholfen", "nicht_geholfen", "number", formular=False),
       f("Bewährung (%)", "bewaehrung", "number", formula="(geholfen + 1) / (geholfen + nicht_geholfen + 2) * 100", formular=False)),
     nur_lesen(t("Belege", "belege",  # entstehen nur über die beiden Buttons, darum stimmen die Zähler der Lösung
                 f("Lösung", "loesung", "reference", ref="loesungen", required=True),
                 f("Hat geholfen", "ergebnis", "choice", ["Ja", "Nein"], required=True), f("Datum", "datum", "date"),
                 f("Schicht", "schicht", "choice", SCHICHTEN)))],
    [page("Suche", "suche",
          b("heading", text="Was hat hier schon geholfen?", subtitle="Störcode oder Anlage scannen, bewährteste Lösung zuerst", level="1"),
          b("scan", width=6, title="Störcode", entity="stoercodes", field="code", target_page="treffer", open_unknown=True, placeholder="z. B. E205"),
          b("scan", width=6, title="Anlage", placeholder="z. B. LG-SCHRAUB-1", **_ANLAGE),
          b("table", title="Alle Lösungen, bewährteste zuerst", page_size=10, **{**_RANG, "searchable": True}), shopfloor=True),
     page("Offene Störungen", "offen",
          b("heading", text="Offene Störungen", subtitle="Aus dem Andon. Öffnen zeigt, was bei diesem Störungsbild geholfen hat", level="2"),
          b("table", title="Offen", entity="gmd-andon:stoerungen", where="Status != Behoben", sort="gemeldet", target_page="stoerung",
            columns="titel, linie, kategorie, prioritaet, status, gemeldet, dauer_min")),
     page("Lösung erfassen", "erfassen",
          b("heading", text="Lösung erfassen", subtitle="Kurz und so, dass die nächste Schicht es nachmachen kann", level="1"),
          b("form", entity="loesungen", submit_label="Lösung speichern"), shopfloor=True),
     page("Bad Actors", "bad-actors",
          b("heading", text="Bad Actors", subtitle="Welche Anlagen und Störcodes kosten am meisten Zeit? Letzte 7 Tage", level="2"),
          b("chart", width=6, label="Stillstand je Anlage (min)", entity=STUNDEN, field="anlage", agg="sum", value_field="stillstand_min",
            where="Datum >= heute-7", pareto=True),
          b("chart", width=6, label="Stillstand je Störcode (min)", entity=STUNDEN, field="stoercode", agg="sum", value_field="stillstand_min",
            where="Datum >= heute-7\nStörcode ist nicht leer", pareto=True),
          b("output", width=6, name="luecken", label="Wissenslücken: Stillstand ohne passende Lösung"),
          b("chart", width=6, label="Andon: Stillstand je Störung (min, 30 Tage)", entity="gmd-andon:stoerungen", field="titel", agg="sum",
            value_field="dauer_min", where="Gemeldet am >= heute-30", pareto=True),
          b("pivot", title="Anlage × Störcode (min)", entity=STUNDEN, row_field="anlage", col_field="stoercode", agg="sum",
            value_field="stillstand_min", where="Datum >= heute-7\nStörcode ist nicht leer")),
     page("So funktioniert es", "info",
          b("notice", title="Rangliste statt Urteil", tone="info",
            text="Niemand gibt Lösungen frei oder verwirft sie. Wer eine Lösung ausprobiert hat, drückt „Hat geholfen“ oder „Hat nicht geholfen“. "
                 "Danach richtet sich die Reihenfolge. Wenige Rückmeldungen zählen vorsichtig: 1 von 1 ergibt 67 %, 14 von 15 ergibt 88 %."),
          b("notice", title="Sicherheit zuerst", tone="warning",
            text="Jede Lösung nennt oben, ob abgesperrt werden muss. Die Angabe ersetzt weder Betriebsanweisung noch Gefährdungsbeurteilung."),
          b("table", width=6, title="Störcodes", entity="stoercodes", searchable=False),
          b("table", width=6, title="Letzte Rückmeldungen", entity="belege", sort="datum", page_size=8, searchable=False),
          b("form", width=6, entity="stoercodes", submit_label="Störcode anlegen")),
     page("Lösung", "loesung",
          b("notice", name="gefahr", title="Vor dem Eingriff", text="Feld „Gefahr“ unten beachten.", tone="warning"),
          b("detail", entity="loesungen", title="Lösung"),
          b("button", width=6, name="ja", label="👍 Hat geholfen", target="script", script="hat-geholfen"),
          b("button", width=6, name="nein", label="Hat nicht geholfen", target="script", script="hat-nicht-geholfen", style="secondary"), nav=False, shopfloor=True),
     page("Lösungen zum Störcode", "treffer",
          b("notice", name="urteil", title="Störcode", text="Auf der Seite „Suche“ einen Störcode scannen.", tone="info"),
          b("table", name="genau", title="An dieser Anlage", where="Störcode = {code}\nAnlage = {anlage}", **_RANG),
          b("table", name="alle", title="Zu diesem Störcode", where="Störcode = {code}", **_RANG),
          b("button", label="Lösung erfassen", target="page", page="erfassen", style="secondary"), nav=False, shopfloor=True),
     page("Lösungen zur Anlage", "anlage",
          b("heading", text="Lösungen zur Anlage", level="1"),
          b("table", title="Anlage", entity="gmd-stammdaten:anlagen", where="Kurzname = {code}", searchable=False,
            columns="kurzname, bezeichnung, art"),
          b("table", title="Bewährteste zuerst", where="Anlage = {code}", **_RANG),
          b("scan", title="Andere Anlage", placeholder="z. B. LG-SCHRAUB-1", **_ANLAGE),
          b("button", label="Lösung erfassen", target="page", page="erfassen", style="secondary"), nav=False, shopfloor=True),
     page("Lösungen zur Störung", "stoerung",
          b("notice", name="urteil", title="Störung", text="Auf der Seite „Offene Störungen“ eine Störung öffnen.", tone="info"),
          b("table", name="gleich", title="Hat bei diesem Störungsbild geholfen", where="Störungsbild = {code}", **_RANG),
          b("button", label="Lösung erfassen", target="page", page="erfassen", style="secondary"), nav=False, shopfloor=True)],
    {"stoercodes": [{"code": c, "bedeutung": bed} for c, bed in CODES], "loesungen": loesungen, "belege": belege},
    [script("Gefahr zuerst", LOESUNG_CODE, page="loesung"), script("Treffer zum Störcode", TREFFER_CODE, page="treffer"),
     script("Treffer zur Störung", STOERUNG_CODE, page="stoerung"), script("Wissenslücken", LUECKEN_CODE, page="bad-actors"),
     script("Hat geholfen", beleg_code("Ja"), trigger="button"), script("Hat nicht geholfen", beleg_code("Nein"), trigger="button"),
     script("Neue Lösung vorbereiten", """
for feld in ("geholfen", "nicht_geholfen"):
    if record.get(feld) is None:
        record[feld] = 0
""", trigger="save", entity="loesungen")])


# ================================================================ 4 Automatischer Schichtbericht (Meister, Werksleitung)
freigeben("gmd-stundentafel", "stundenwerte", "gmd-schichtbericht")
freigeben("gmd-schichtbuch", "uebergabe", "gmd-schichtbericht")

LAGE = ["🔴 Handeln", "🟡 Beobachten", "🟢 Im Plan", "⚪ Keine Daten"]
BERICHT_FUNKTIONEN = f"""
import datetime
LAGE = {json.dumps(LAGE, ensure_ascii=False)}
MASCHINENSTUNDEN = "{STUNDEN}"
""" + """
TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def esc(text):
    return str(text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def zahl(wert, stellen=0):
    return f"{wert or 0:,.{stellen}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def anzahl_von(n, eins, viele):
    return f"{zahl(n)} {eins if n == 1 else viele}"


def tabelle(kopf, zeilen):
    rumpf = "".join("<tr>" + "".join(f"<td>{z}</td>" for z in zeile) + "</tr>" for zeile in zeilen)
    return "<table><thead><tr>" + "".join(f"<th>{k}</th>" for k in kopf) + f"</tr></thead><tbody>{rumpf}</tbody></table>"


def titel(s):
    tag = datetime.date.fromisoformat(s["datum"])
    return f"{s['name']} · {TAGE[tag.weekday()]}, {tag.strftime('%d.%m.%Y')}"


def bericht(s):
    \"\"\"Alle Werte eines Berichts zur Schicht s. Keine Namen: Felder mit Personen werden gar nicht erst gelesen.\"\"\"
    beginn, ende = datetime.datetime.fromisoformat(s["beginn"]), datetime.datetime.fromisoformat(s["ende"])
    tage = sorted({s["datum"], (ende - datetime.timedelta(seconds=1)).date().isoformat()})
    stunden, zeit = [], beginn.replace(minute=0)
    while zeit < ende:
        stunden.append((zeit.date().isoformat(), f"{zeit.hour:02d}:00"))
        zeit += datetime.timedelta(hours=1)
    fehlen, rot, gelb, teile = [], [], [], []

    def lesen(ref, name, **wo):
        # Fehlt eine Freigabe, entsteht der Bericht trotzdem und sagt, was nicht darin steht.
        try:
            return app.table(ref).filter(limit=10000, **wo)
        except ScriptError as fehler:
            print(f"{name}: {fehler}")
            if name not in fehlen:
                fehlen.append(name)
            return []

    # Stückzahl gegen Soll je Linie
    linien = {}
    for z in lesen("gmd-stundentafel:stundenwerte", "Stunden-Tafel", datum=s["datum"], schicht=s["name"]):
        li = linien.setdefault(z["linie"], {"soll": 0, "ist": 0, "stunden": set(), "gruende": {}})
        li["soll"] = li["soll"] + (z["soll"] or 0)
        li["ist"] = li["ist"] + (z["ist"] or 0)
        li["stunden"].add(z["stunde"])
        verlust = (z["soll"] or 0) - (z["ist"] or 0)
        if verlust > 0 and z["grund"]:
            li["gruende"][z["grund"]] = li["gruende"].get(z["grund"], 0) + verlust
    soll, ist = sum(li["soll"] for li in linien.values()), sum(li["ist"] for li in linien.values())
    zeilen = []
    for name, li in linien.items():
        quote = 100 * li["ist"] / li["soll"] if li["soll"] else None
        grund = max(li["gruende"].items(), key=lambda g: g[1])[0] if li["gruende"] else ""
        if quote is not None and quote < 95:
            (rot if quote < 85 else gelb).append((quote - 100, f"<strong>{esc(name)}</strong>: {zahl(quote, 1)} % vom Soll, {zahl(li['soll'] - li['ist'])} Stück fehlen"
                                                  + (f" (vor allem {esc(grund)})" if grund else "")))
        if len(li["stunden"]) < len(stunden):
            gelb.append((0, f"<strong>{esc(name)}</strong>: nur {len(li['stunden'])} von {len(stunden)} Stunden eingetragen"))
        zeilen.append((quote if quote is not None else 999, [esc(name), zahl(li["soll"]), zahl(li["ist"]), zahl(quote, 1) + " %" if quote is not None else "–", esc(grund) or "–"]))
    if zeilen:
        zeilen.sort(key=lambda z: z[0])
        teile.append("<h4>Stückzahl</h4>" + tabelle(["Linie", "Soll", "Ist", "Erfüllung", "Hauptgrund"], [z[1] for z in zeilen]))

    # Stillstand aus den Maschinenstunden, genau die Stunden dieser Schicht
    anlagen, codes, gemessen = {}, {}, False
    for tag in tage:
        for z in lesen(MASCHINENSTUNDEN, "Maschinenstunden", datum=tag):
            if (z["datum"], z["stunde"]) in stunden:
                gemessen = True
                minuten = z["stillstand_min"] or 0
                anlagen[z["anlage"]] = anlagen.get(z["anlage"], 0) + minuten
                if minuten and z["stoercode"]:
                    codes[(z["anlage"], z["stoercode"])] = codes.get((z["anlage"], z["stoercode"]), 0) + minuten
    stillstand = sum(anlagen.values())
    steher = sorted([(m, a) for a, m in anlagen.items() if m >= 1], reverse=True)[:3]
    zeilen = []
    for minuten, anlage in steher:
        ursachen = sorted([(m, c) for (a, c), m in codes.items() if a == anlage], reverse=True)
        zeilen.append([esc(anlage), zahl(minuten) + " min", esc(ursachen[0][1]) if ursachen else "–"])
        if minuten >= 60:
            rot.append((-minuten / 10, f"<strong>{esc(anlage)}</strong>: {zahl(minuten)} min Stillstand" + (f" (vor allem {esc(ursachen[0][1])})" if ursachen else "")))
    if zeilen:
        teile.append("<h4>Stillstand</h4>" + tabelle(["Anlage", "Stillstand", "Häufigste Ursache"], zeilen))

    # Andon kennt nur den Tag, nicht die Schicht
    stoerungen = lesen("gmd-andon:stoerungen", "Andon", gemeldet=s["datum"])
    stoerungen.sort(key=lambda r: -(r["dauer_min"] or 0))
    hoch = [r for r in stoerungen if r["prioritaet"] == "Hoch" and r["status"] != "Behoben"]
    if hoch:
        rot.append((-5, f"{len(hoch)} Störung{'en' if len(hoch) > 1 else ''} mit Priorität hoch noch offen: " + esc(", ".join(f"{r['titel']} ({r['linie'].split(' ')[0]})" for r in hoch[:3]))))
    if stoerungen:
        teile.append("<h4>Größte Störungen des Tages (Andon)</h4>" + tabelle(["Störung", "Linie", "Stillstand", "Status"],
                     [[esc(r["titel"]), esc(r["linie"]), zahl(r["dauer_min"]) + " min", esc(r["status"])] for r in stoerungen[:3]]))

    # Fehlerteile dieser Schicht. Nach Mitternacht gefundene tragen schon das nächste Datum; der Zeitpunkt der
    # Eingabe trennt sie von der Nacht davor und danach.
    arten = {a["id"]: a["name"] for a in lesen("gmd-fehlerteile:fehlerarten", "Fehlerteile")}
    fehler, menge = {}, 0
    for tag in tage:
        for r in lesen("gmd-fehlerteile:fehlerteile", "Fehlerteile", gefunden=tag, schicht=s["name"]):
            erfasst = datetime.datetime.fromisoformat(r["created_at"])
            if len(tage) > 1 and (erfasst < beginn or (tag != s["datum"] and erfasst > ende)):
                continue
            anzahl = r["menge"] or 1
            menge += anzahl
            fehler[arten.get(r["fehlerart"], "ohne Fehlerart")] = fehler.get(arten.get(r["fehlerart"], "ohne Fehlerart"), 0) + anzahl
    sperrungen = [r for r in lesen("gmd-fehlerteile:sperrungen", "Sperrungen") if r["status"] not in ("Freigegeben", "Verschrottet")]
    punkte = []
    if menge:
        punkte.append(anzahl_von(menge, "Fehlerteil", "Fehlerteile") + ": " + esc(", ".join(f"{a} ({n})" for a, n in sorted(fehler.items(), key=lambda x: -x[1])[:3])))
    if sperrungen:
        tageszahlen = [(datetime.date.fromisoformat(s["datum"]) - datetime.date.fromisoformat(r["gesperrt_am"])).days for r in sperrungen if r["gesperrt_am"]]
        alter = max(tageszahlen + [0])
        punkte.append(f"{anzahl_von(len(sperrungen), 'offene Sperrung', 'offene Sperrungen')} mit {zahl(sum(r['menge'] or 0 for r in sperrungen))} Teilen" + (f", älteste seit {anzahl_von(alter, 'Tag', 'Tagen')}" if alter else ""))
        if alter > 7:
            gelb.append((-1, f"Älteste Sperrung ist {alter} Tage offen"))
    if punkte:
        teile.append("<h4>Qualität</h4><ul>" + "".join(f"<li>{p}</li>" for p in punkte) + "</ul>")

    offen = [r for r in lesen("gmd-schichtbuch:uebergabe", "Schichtbuch") if not r["erledigt"]]
    if offen:
        mehr = f"<li>und {len(offen) - 3} weitere</li>" if len(offen) > 3 else ""
        teile.append("<h4>Offen aus der Übergabe</h4><ul>" + "".join(f"<li>{esc(r['punkt'])} ({esc((r['linie'] or 'alle').split(' ')[0])})</li>" for r in offen[:3]) + mehr + "</ul>")

    leer = not linien and not gemessen
    if not leer and not linien and "Stunden-Tafel" not in fehlen:
        gelb.append((-2, "Für diese Schicht sind keine Stundenwerte eingetragen"))
    kopf = []
    if linien:
        kopf.append(f"{zahl(ist)} von {zahl(soll)} Stück" + (f" ({zahl(100 * ist / soll, 1)} %)" if soll else ""))
    if gemessen:
        kopf.append(f"{zahl(stillstand)} min Stillstand")
    kopf += [anzahl_von(menge, "Fehlerteil", "Fehlerteile"), anzahl_von(len(sperrungen), "offene Sperrung", "offene Sperrungen")]
    html = f"<p><strong>{' · '.join(kopf)}</strong></p>"
    if leer:
        html += "<p>Für diese Schicht liegen weder Stundenwerte noch Maschinenstunden vor. Lief die Produktion, fehlen Eingaben.</p>"
    elif rot or gelb:
        rot.sort(key=lambda x: x[0])
        gelb.sort(key=lambda x: x[0])
        html += "<ul>" + "".join(f"<li>🔴 {x[1]}</li>" for x in rot) + "".join(f"<li>🟡 {x[1]}</li>" for x in gelb) + "</ul>"
    else:
        html += "<p>🟢 Keine Auffälligkeiten.</p>"
    if fehlen:
        html += "<p>⚠️ Nicht enthalten, weil die Tabelle für diese App nicht lesbar ist: " + esc(", ".join(fehlen)) + ".</p>"
    lage = LAGE[3] if leer else (LAGE[0] if rot else (LAGE[1] if gelb or fehlen else LAGE[2]))
    return {"titel": titel(s), "lage": lage, "datum": s["datum"], "schicht": s["name"], "ist": ist if linien else None, "soll": soll if linien else None,
            "stillstand": round(stillstand, 1) if gemessen else None, "fehlerteile": menge, "inhalt": html + "".join(teile),
            "schluessel": f"{s['datum']}|{s['name']}", "ende": s["ende"]}


def ablegen(s, erneuern=False):
    \"\"\"Genau ein Bericht je Schicht und Tag. Gibt „neu“, „erneuert“ oder „“ (gab es schon) zurück.\"\"\"
    berichte, schluessel = app.table("berichte"), f"{s['datum']}|{s['name']}"
    da = berichte.first(schluessel=schluessel)
    if da and not erneuern:
        return ""
    if da:
        berichte.update(da["id"], bericht(s))
    else:
        berichte.create(bericht(s))
    # Liefen Zeitplan und Button gleichzeitig, bleibt der älteste.
    for doppelt in berichte.filter(schluessel=schluessel)[1:]:
        berichte.delete(doppelt["id"])
    return "erneuert" if da else "neu"
"""
PLAN_CODE = BERICHT_FUNKTIONEN + """

# Die vorige Schicht und alles, was seit dem letzten Lauf fehlt (letzte_schichten: bis zu 6, neueste zuerst).
# 15 Minuten warten: Die letzte Stunde wird oft erst nach Schichtende eingetragen.
jetzt = datetime.datetime.now(datetime.timezone.utc)
for s in reversed(letzte_schichten or [vorige_schicht]):
    if s and datetime.datetime.fromisoformat(s["ende"]) + datetime.timedelta(minutes=15) <= jetzt and ablegen(s):
        print("Bericht geschrieben:", titel(s))
"""
JETZT_CODE = BERICHT_FUNKTIONEN + """

if not vorige_schicht:
    message("Es gibt noch keine beendete Schicht.")
elif ablegen(vorige_schicht, erneuern=True) == "neu":
    message(f"Bericht {titel(vorige_schicht)} erstellt.")
else:
    message(f"Bericht {titel(vorige_schicht)} mit den jetzigen Zahlen erneuert.")
"""
app("gmd-schichtbericht", "Automatischer Schichtbericht", "📰", "Meister · Werksleitung", "komplex",
    "Nach jeder Schicht ein kurzer Bericht aus Stunden-Tafel, Andon, Fehlerteilen, Maschinen und Übergabe, Auffälliges zuerst",
    [nur_lesen(t("Berichte", "berichte",
                 f("Titel", "titel", required=True), f("Lage", "lage", "choice", LAGE), f("Datum", "datum", "date", required=True),
                 f("Schicht", "schicht", required=True), f("Ist (Stück)", "ist", "number"), f("Soll (Stück)", "soll", "number"),
                 f("Erfüllung (%)", "erfuellung", "decimal", formula="round(ist / soll * 100, 1)", formular=False),
                 f("Stillstand (min)", "stillstand", "decimal"), f("Fehlerteile", "fehlerteile", "number"), f("Bericht", "inhalt", "html", liste=False),
                 f("Schlüssel", "schluessel", required=True, liste=False), f("Schichtende", "ende", liste=False)))],
    [page("Schichtberichte", "berichte",
          b("heading", text="Schichtberichte", subtitle="Je Schicht einer, eine Viertelstunde nach Schichtende. Auffälliges steht oben", level="1"),
          b("button", width=6, label="Bericht jetzt erstellen", target="script", script="bericht-jetzt-erstellen"),
          b("notice", width=6, tone="info", text="Erneuert den Bericht der letzten beendeten Schicht mit den jetzigen Zahlen, zum Beispiel nach einem Nachtrag."),
          b("report_feed", title="Berichte", entity="berichte", field="inhalt", title_field="titel", source_field="lage", page_size=2)),

     page("Verlauf", "verlauf",
          b("filter", entity="berichte", field="schicht", field2="lage", field3="datum"),
          b("line", width=6, label="Ø Erfüllung je Tag (%)", entity="berichte", date_field="datum", aggregate="avg", field="erfuellung", period="day", count=14,
            unit="%", threshold="95"),
          b("line", width=6, label="Stillstand je Tag (min)", entity="berichte", date_field="datum", aggregate="sum", field="stillstand", period="day", count=14, unit="min"),
          b("table", title="Alle Berichte", entity="berichte", page_size=21, target_page="bericht")),
     page("So entsteht der Bericht", "info",
          b("text", text="Ein Skript läuft alle 15 Minuten im Hintergrund. Fehlt zu einer der letzten Schichten der Bericht, schreibt es ihn; gibt es ihn schon, "
                         "passiert nichts. Stand der Hintergrunddienst still, holt es bis zu 6 Schichten nach."),
          b("details", title="Was drinsteht und woher es kommt",
            text="Stückzahl: Stunden-Tafel, Tag und Schicht\nStillstand: Maschinenstunden, genau die Stunden der Schicht\nStörungen: Andon, ganzer Tag (Andon kennt keine Schicht)\n"
                 "Fehlerteile und offene Sperrungen: Fehlerteile & Sperrung\nOffene Punkte: Schichtbuch, Übergabepunkte\n"
                 "Sperrungen, offene Störungen und Übergabepunkte zeigen den Stand beim Erstellen."),
          b("details", title="Wann etwas auffällt",
            text="🔴 Linie unter 85 % vom Soll, Anlage ab 60 Minuten Stillstand, offene Störung mit Priorität hoch\n"
                 "🟡 Linie unter 95 %, Stunden nicht eingetragen, Sperrung älter als 7 Tage\nDie Grenzen stehen im Skript „Schichtbericht schreiben“."),
          b("notice", tone="info", title="Keine Personen", text="Der Bericht nennt Linien und Anlagen, nie Namen. Freitexte wie Übergabepunkte übernimmt er wörtlich: Dort bitte keine Namen eintragen.")),
     page("Bericht", "bericht", b("report_feed", title="Bericht", entity="berichte", where="Titel = {code}", field="inhalt", title_field="titel", source_field="lage"),
          b("button", label="Zum Verlauf", target="page", page="verlauf", style="secondary"), nav=False)],
    {"berichte": []},
    [script("Schichtbericht schreiben", PLAN_CODE, trigger="schedule", interval=15), script("Bericht jetzt erstellen", JETZT_CODE, trigger="button")])
APPS[-1]["zeitstempel"] = {"berichte": "ende"}  # Vorführung: Berichte entstehen beim Laden, gelten aber ab ihrem Schichtende
