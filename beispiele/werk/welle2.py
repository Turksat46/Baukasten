"""Shopfloor-Welle 2: Schichtstart & Arbeitsplatzfreigabe, Prozessabweichungen, Linien-TV.

Alle drei lesen Linien und Stationen aus „Stammdaten Shopfloor“ (freigeben, ADR 0018). Der Linien-TV hat keine
eigenen Tabellen: Er zeigt, was die anderen Apps erfassen, und richtet sich nach der Linie des Bildschirms.
"""
import random

from helfer import APPS, LINIEN, SCHICHTEN, app, b, f, freigeben, gap, page, regel, script, t
from stammdaten import STATION_NAMEN

R = random.Random(2612)

DIESE_SCHICHT = "Datum >= schichtbeginn\nSchicht = aktuelle-schicht"
MEINE_SCHICHT = f"Linie = meine-linie\n{DIESE_SCHICHT}"
for _tabelle in ("linien", "stationen"):
    freigeben("gmd-stammdaten", _tabelle, "gmd-schichtstart", "gmd-abweichung", "gmd-linien-tv")


def linie_zu(station):
    """„LG-2 St. 10 Vormontage“ → „LG-2 Lenkgetriebe“."""
    return next(li for li in LINIEN if li.split()[0] == station.split()[0])


# ---------------------------------------------------------------- Schichtstart & Arbeitsplatzfreigabe
# Je Station: (Poka-Yoke mit Grenzmuster, Erstteil mit Sollmaß, Nennwert, Streuung)
STATION_PUNKTE = {
    "ZS-1 St. 10 Drehen": ("Grenzmuster „Ø zu groß“ wird aussortiert", "Lagersitz Ø 24,00 ±0,01 mm", 24.0, 0.006),
    "ZS-1 St. 20 Räumen": ("Grenzmuster „Teil verdreht“ wird nicht gespannt", "Zahndicke 3,14 ±0,02 mm", 3.14, 0.012),
    "ZS-1 St. 30 Messen": ("Grenzmuster n. i. O. landet im roten Behälter", "Einstellmeister Ø 24,00 mm bestätigt", 24.0, 0.002),
    "LG-2 St. 10 Vormontage": ("Grenzmuster „Lager fehlt“ stoppt die Station", "Einbautiefe Lager 12,5 ±0,1 mm", 12.5, 0.06),
    "LG-2 St. 20 Einpressen": ("Grenzmuster „Presskraft zu niedrig“ wird erkannt", "Presskraft 18,0 ±1,5 kN", 18.0, 0.9),
    "LG-2 St. 30 Verschrauben": ("Schrauber meldet „Schraube fehlt“ als n. i. O.", "Drehmoment 25 ±2 Nm", 25.0, 1.1),
    "LG-2 St. 40 Fetten": ("Grenzmuster „ohne Fett“ wird erkannt", "Fettmenge 8,0 ±0,5 g", 8.0, 0.3),
    "EPS-3 St. 10 Motor fügen": ("Grenzmuster „Dichtring fehlt“ stoppt die Station", "Fügekraft 6,0 ±0,5 kN", 6.0, 0.3),
    "EPS-3 St. 20 Verschrauben": ("Schrauber meldet „falscher Drehwinkel“ als n. i. O.", "Drehmoment 9,5 ±0,8 Nm", 9.5, 0.4),
    "EPS-3 St. 30 Stecker und Kabel": ("Grenzmuster „Stecker nicht verriegelt“ wird erkannt", "Haltekraft Stecker mind. 40 N",
                                       46.0, 2.0),
    "PR-4 St. 10 Funktionsprüfung": ("Grenzmuster „Lenkmoment zu hoch“ wird n. i. O.", "Lenkmoment 1,2 bis 1,8 Nm", 1.5, 0.15),
    "PR-4 St. 20 Akustikprüfung": ("Grenzmuster „Geräusch“ wird n. i. O.", "Schallpegel höchstens 48 dB(A)", 44.0, 1.5),
    "PR-4 St. 30 Verpacken": ("Falsches Etikett wird vom Scanner abgelehnt", "Lage vollständig, 12 Teile", 12.0, 0.0),
    "HT-5 St. 10 Beladen": ("Grenzmuster „falsche Länge“ passt nicht in die Aufnahme", "Länge 742 ±1 mm", 742.0, 0.5),
    "HT-5 St. 20 Härten": ("Anlage stoppt bei zu wenig Kühlwasser", "Oberflächenhärte 58 ±2 HRC", 58.0, 1.0),
    "HT-5 St. 30 Richten": ("Grenzmuster „krumm“ wird aussortiert", "Rundlauf höchstens 0,08 mm", 0.05, 0.015),
    "VM-6 St. 10 Hülse montieren": ("Grenzmuster „Hülse fehlt“ stoppt die Station", "Einpresstiefe 6,2 ±0,1 mm", 6.2, 0.05),
    "VM-6 St. 20 Dichtheit prüfen": ("Leckmuster wird als undicht erkannt", "Leckrate höchstens 2,0 ml/min", 1.1, 0.3),
}
ALLGEMEIN = [("Werkzeuge und Vorrichtungen unbeschädigt, Standzeit frei", "Werkzeug"),
             ("Prüfmittel: Plakette gültig, Nullpunkt geprüft", "Prüfmittel"),
             ("Not-Halt und Schutztür geprüft", "Sicherheit")]
if set(STATION_PUNKTE) != {n for namen in STATION_NAMEN.values() for n in namen}:
    raise ValueError("STATION_PUNKTE passt nicht zu den Stationen in stammdaten.py")

pruefpunkte = []
for _name, (_poka, _erst, _soll, _streu) in STATION_PUNKTE.items():
    pruefpunkte += [{"punkt": f"Poka-Yoke: {_poka}", "station": f"={_name}", "art": "Poka-Yoke"},
                    {"punkt": f"Erstteil: {_erst}", "station": f"={_name}", "art": "Erstteil"}]
pruefpunkte += [{"punkt": p, "art": art} for p, art in ALLGEMEIN]

# Stand der laufenden Schicht: Was hier fehlt, hat keinen Eintrag und muss auf der Tafel trotzdem rot sein.
STAND_JETZT = {"ZS-1 St. 10 Drehen": "Freigegeben", "ZS-1 St. 20 Räumen": "Freigegeben", "ZS-1 St. 30 Messen": "Freigegeben",
               "LG-2 St. 10 Vormontage": "Freigegeben", "LG-2 St. 20 Einpressen": "Zur Freigabe",
               "LG-2 St. 30 Verschrauben": "Freigegeben",
               "EPS-3 St. 10 Motor fügen": "Freigegeben", "EPS-3 St. 20 Verschrauben": "Gesperrt",
               "PR-4 St. 10 Funktionsprüfung": "Freigegeben", "PR-4 St. 20 Akustikprüfung": "Freigegeben",
               "PR-4 St. 30 Verpacken": "Freigegeben", "HT-5 St. 20 Härten": "Zur Freigabe", "HT-5 St. 30 Richten": "Offen",
               "VM-6 St. 10 Hülse montieren": "Freigegeben", "VM-6 St. 20 Dichtheit prüfen": "Freigegeben"}


def _freigabe(name, zurueck, status):
    poka, erst, soll, streu = STATION_PUNKTE[name]
    nio = status == "Gesperrt"
    antworten = [(f"Poka-Yoke: {poka}", "nio" if nio else "io", "Muster lief durch, Instandhaltung gerufen" if nio else ""),
                 (f"Erstteil: {erst}", None if status == "Offen" else "io", "")]
    antworten += [(p, "io", "") for p, _art in ALLGEMEIN]
    zeile = {"arbeitsplatz": name, "station": f"={name}", "linie": f"={linie_zu(name)}", "datum": f"schichttag:{zurueck}", "schicht": f"schicht:{zurueck}",
             "pruefung": [{"punkt": p, "ergebnis": e, "bemerkung": n} for p, e, n in antworten],
             "status": status, "_von": 1, "_fertig": True}
    if status != "Offen":
        zeile.update(dmc=f"{name[:2]}26{R.randint(100000, 999999)}", messwert=round(R.uniform(soll - streu, soll + streu), 3))
    if status in ("Freigegeben", "Gesperrt"):
        zeile["_frei_von"] = 2
    return zeile


schichtfreigaben = [_freigabe(n, -z, "Freigegeben") for z in (3, 2, 1) for n in STATION_PUNKTE if R.random() < 0.95]
schichtfreigaben += [_freigabe(n, 0, status) for n, status in STAND_JETZT.items()]

# Für Übersicht und Linien-TV gleich: je Station der letzte Eintrag dieser Schicht. __QUELLE__ ist der Name der Tabelle.
STAND_CODE = """
stationen = app.table("gmd-stammdaten:stationen").all()
letzter = {}
if schicht:
    for r in app.table("__QUELLE__").filter(datum=schicht["datum"], schicht=schicht["name"]):
        letzter[r["station"]] = r  # nach Nummer sortiert: Der jüngste Eintrag zählt

def stand(station):
    # (frei?, Text) einer Station. Ohne Freigabe heißt immer: nicht frei.
    r = letzter.get(station["id"])
    if r is None:
        return False, "Kein Schichtstart"
    if r["status"] == "Freigegeben":
        return True, "Frei, Auflage beachten" if checkliste_status(r["pruefung"]) == "nio" else "Frei"
    return False, {"Zur Freigabe": "Wartet auf Freigabe", "Gesperrt": "Gesperrt"}.get(r["status"], "Prüfung offen")

def kurz(station):
    return station["name"].split(" ", 1)[-1]  # „LG-2 St. 10 Vormontage“ -> „St. 10 Vormontage“
"""
MAX_LINIEN = 9
UEBERSICHT_CODE = STAND_CODE.replace("__QUELLE__", "freigaben") + f"""
linien = [li for li in app.table("gmd-stammdaten:linien").all() if li["aktiv"]]
frei_gesamt = gesamt = 0
for i in range({MAX_LINIEN}):
    if i >= len(linien):
        ui.hide(f"linie{{i + 1}}")
        continue
    zeilen, alle_frei = [], True
    for s in sorted([s for s in stationen if s["linie"] == linien[i]["id"]], key=lambda s: s["nummer"] or 0):
        frei, text = stand(s)
        gesamt += 1
        frei_gesamt += frei
        alle_frei = alle_frei and frei
        zeilen.append(("🔴 " if not frei else "🟢 " if text == "Frei" else "🟡 ") + kurz(s) + ("" if text == "Frei" else " – " + text))
    ui.set(f"linie{{i + 1}}", title=linien[i]["name"], text="\\n".join(zeilen) or "Keine Stationen angelegt",
           tone="success" if zeilen and alle_frei else "danger")
if len(linien) > {MAX_LINIEN}:
    message("Es gibt mehr Linien, als diese Übersicht Felder hat.")
ui.set("frei", value=f"{{frei_gesamt}} von {{gesamt}}", tone="success" if gesamt and frei_gesamt == gesamt else "danger")
ui.set("kopf", subtitle=f"Schicht {{schicht['name']}} · Rot heißt: nicht anfahren" if schicht else "Zurzeit läuft keine Schicht")
"""
app("gmd-schichtstart", "Schichtstart & Arbeitsplatzfreigabe", "🚦", "Werker · Einrichter · Meister", "mittel",
    "Zu Schichtbeginn je Station Poka-Yoke, Erstteil und Prüfmittel prüfen, Freigabe durch Einrichter oder Meister",
    [t("Prüfpunkte", "pruefpunkte",
       f("Prüfpunkt", "punkt", required=True),
       f("Station (leer: alle)", "station", "reference", ref="gmd-stammdaten:stationen"),
       f("Art", "art", "choice", ["Poka-Yoke", "Erstteil", "Werkzeug", "Prüfmittel", "Sicherheit"])),
     t("Freigaben", "freigaben",
       # Name des Eintrags (erstes Feld): Aus einem Verweis würde in Überschriften nur die Nummer.
       f("Arbeitsplatz", "arbeitsplatz", liste=False, formular=False),
       f("Station", "station", "reference", ref="gmd-stammdaten:stationen", required=True, vor="meine-station"),
       f("Linie", "linie", "reference", ref="gmd-stammdaten:linien", vor="meine-linie"),
       f("Datum", "datum", "date", required=True, vor="schichttag"),
       f("Schicht", "schicht", "choice", SCHICHTEN, required=True, vor="aktuelle-schicht"),
       f("Prüfung", "pruefung", "checklist", ref="pruefpunkte", required=True),
       f("Erstteil-DMC", "dmc"),
       f("Messwert Erstteil", "messwert", "decimal"),
       f("Foto", "foto", "photo", liste=False),
       f("Bemerkung", "bemerkung", "longtext", liste=False),
       f("Status", "status", "choice", ["Offen", "Zur Freigabe", "Freigegeben", "Gesperrt"], required=True, vor="Zur Freigabe",
         freigabe=[regel("Freigegeben", "Einrichter", "Meister", vier_augen=True, sperre=True),
                   regel("Gesperrt", "Einrichter", "Meister", sperre=True)]))],
    [page("Schichtstart", "schichtstart",
          b("heading", text="Schichtstart", subtitle="Station scannen, prüfen, zur Freigabe geben", level="1"),
          b("scan", width=8, title="Station scannen", entity="freigaben", field="station", mode="new",
            placeholder="z. B. LG-2 St. 10 Vormontage"),
          b("arbeitsplatz", width=4, entity="freigaben", line_field="linie", station_field="station"),
          b("table", title="Meine Linie in dieser Schicht", entity="freigaben", where=MEINE_SCHICHT,
            columns="station, pruefung, messwert, status", searchable=False, page_size=12, target_page="freigabe"),
          shopfloor=True),
     page("Übersicht", "uebersicht",
          b("heading", text="Freigaben dieser Schicht", subtitle="Rot heißt: nicht anfahren", level="1", name="kopf"),
          b("stat", width=4, label="Stationen frei", entity="freigaben", where=f"{DIESE_SCHICHT}\nStatus = Freigegeben",
            name="frei"),
          b("stat", width=4, label="Stationen", entity="gmd-stammdaten:stationen"),
          b("stat", width=4, label="Linien in Betrieb", entity="gmd-stammdaten:linien", where="In Betrieb = ja"),
          *[b("notice", width=4, name=f"linie{i}", title="", text="…", tone="info") for i in range(1, MAX_LINIEN + 1)],
          shopfloor=True),
     page("Freigeben", "freigeben",
          b("heading", text="Arbeitsplätze freigeben", subtitle="Einrichter und Meister · nie den eigenen Eintrag", level="1"),
          b("stat", width=4, label="Wartet auf Freigabe", entity="freigaben", where="Status = Zur Freigabe", warn_at="1", alarm_at="4"),
          b("stat", width=4, label="Gesperrt in dieser Schicht", entity="freigaben", where=f"{DIESE_SCHICHT}\nStatus = Gesperrt",
            alarm_at="1"),
          b("stat", width=4, label="Freigegeben in dieser Schicht", entity="freigaben",
            where=f"{DIESE_SCHICHT}\nStatus = Freigegeben"),
          b("table", title="Wartet auf Freigabe", entity="freigaben", where="Status = Zur Freigabe", target_page="freigabe",
            columns="station, datum, schicht, pruefung, messwert", searchable=False),
          b("table", title="Offen oder gesperrt", entity="freigaben", where="Status = Offen, Gesperrt", target_page="freigabe",
            columns="station, datum, schicht, pruefung, status", searchable=False, page_size=10),
          shopfloor=True),
     page("Freigabe", "freigabe",
          b("stepper", title="Freigabe", entity="freigaben", field="status"),
          b("detail", entity="freigaben"), nav=False, shopfloor=True),
     page("Auswertung", "auswertung",
          b("filter", entity="freigaben", field="linie", field2="schicht", field3="datum"),
          b("chart", width=6, label="Schichtstarts mit n. i. O. je Station (30 Tage)", entity="freigaben", field="station",
            where="Prüfung = n. i. O.\nDatum >= heute-30"),
          b("donut", width=6, label="Nach Status", entity="freigaben", field="status"),
          b("table", title="Alle Schichtstarts", entity="freigaben", target_page="freigabe", sort="datum",
            columns="station, datum, schicht, pruefung, messwert, status")),
     page("Prüfpunkte", "pruefpunkte",
          b("text", text="Prüfpunkte ohne Station gelten überall. Eine Änderung gilt ab dem nächsten Schichtstart; "
                         "ausgefüllte Listen bleiben, wie sie waren."),
          b("table", entity="pruefpunkte", page_size=50),
          b("form", width=6, entity="pruefpunkte", submit_label="Prüfpunkt anlegen"))],
    {"pruefpunkte": pruefpunkte, "freigaben": schichtfreigaben},
    [script("Stand je Linie", UEBERSICHT_CODE, page="uebersicht"),
     script("Linie zur Station", """
# Die Station gehört zu genau einer Linie. Ein PC, der auf eine andere Linie eingestellt ist, darf das nicht verfälschen.
station = app.table("gmd-stammdaten:stationen").get(int(record["station"])) if record.get("station") else None
if station:
    record["arbeitsplatz"] = station["name"]
    if station["linie"]:
        record["linie"] = station["linie"]
""", trigger="save", entity="freigaben")],
    [gap("fehlende_eintraege", "Stationen ohne Eintrag zeigt kein Baustein: Listen und Kennzahlen kennen nur, was erfasst ist. "
                              "Ein Seitenskript vergleicht die Stammdaten mit den Freigaben und färbt Hinweis-Bausteine.")])
freigeben("gmd-schichtstart", "freigaben", "gmd-linien-tv")


# ---------------------------------------------------------------- Prozessabweichungen & Sonderfreigaben
SONDERFREIGABEN = [r["dmc"] for a in APPS if a["slug"] == "gmd-fehlerteile" for r in a["beispieldaten"]["fehlerteile"]
                   if r["status"] == "Sonderfreigabe" and r["teil"] == "Zahnstange"]
freigeben("gmd-fehlerteile", "fehlerteile", "gmd-abweichung", "gmd-linien-tv")
# (Titel, Art, Station, Anlass, Begründung, Risiko, Bewertung, Absicherung, ab, bis, Stück, Status)
_ABWEICHUNGEN = [
    ("Drehmoment 24 statt 25 Nm mit Ersatzschrauber", "Prozess", "LG-2 St. 30 Verschrauben", "Schrauber 3 in Reparatur",
     "Der Ersatzschrauber erreicht 25 Nm nicht sicher. 24 Nm liegen in der Toleranz 25 ±2 Nm.",
     "Verschraubung kann sich setzen", "2 Mittel", "Drehmoment an jedem 10. Teil nachprüfen und aufschreiben", -4, 10, 4000, "Freigegeben"),
    ("Sichtprüfung statt Kamera am Stecker", "Prüfung", "EPS-3 St. 30 Stecker und Kabel", "Kamera ausgefallen",
     "Die Ersatzkamera ist bestellt. Die Pins sind mit der Lehre gut zu prüfen.",
     "Verbogener Pin wird übersehen", "3 Hoch", "Zwei Personen prüfen jedes Teil mit der Lehre", -6, 2, 1500, "Freigegeben"),
    ("Ersatzfett Typ B", "Material", "EPS-3 St. 10 Motor fügen", "Lieferengpass Fett Typ A",
     "Typ B hat dieselbe Klasse und ist im Dauerlauf erprobt.", "Reibwert bei Kälte höher", "1 Niedrig",
     "Reibwert am ersten Teil jeder Charge messen", -12, 18, 9000, "Freigegeben"),
    ("Taktzeit 48 statt 45 s beim Räumen", "Prozess", "ZS-1 St. 20 Räumen", "Neues Räumwerkzeug wird eingefahren",
     "Mit 48 s bleibt die Zahndicke stabil.", "Ausbringung sinkt um 6 %", "1 Niedrig",
     "Standzeit und Zahndicke stündlich aufschreiben", -2, 12, None, "Freigegeben"),
    ("Zahnstangen mit Schlagstelle am Bund verwenden", "Sonderfreigabe Teile", "ZS-1 St. 30 Messen", "Schlagstelle beim Umsetzen",
     "Die Schlagstelle liegt außerhalb der Funktionsfläche.", "Optische Reklamation", "2 Mittel",
     "Teile einzeln kennzeichnen, DMC-Liste an die Endprüfung", -3, 5, 48, "Freigegeben"),
    ("Härten mit Rezept 12b", "Prozess", "HT-5 St. 20 Härten", "Neue Stahlcharge",
     "Rezept 12b gleicht den höheren Kohlenstoffgehalt aus.", "Risse bei zu schnellem Abschrecken", "3 Hoch",
     "Rissprüfung 100 %, Härteprüfung an jedem 20. Teil", -20, -1, 3000, "Freigegeben"),
    ("Leckprüfung mit 4 statt 5 bar", "Prüfung", "VM-6 St. 20 Dichtheit prüfen", "Druckminderer defekt",
     "Der Grenzwert ist auf 4 bar umgerechnet.", "Kleine Leckagen werden später erkannt", "2 Mittel",
     "Jedes 50. Teil im Labor mit 5 bar prüfen", 0, 7, 2000, "Beantragt"),
    ("Verpackung ohne Zwischenlage", "Material", "PR-4 St. 30 Verpacken", "Zwischenlagen nicht geliefert",
     "Kurze Strecke im Werk, die Teile haben Schutzkappen.", "Kratzer am Gehäuse", "1 Niedrig",
     "Nur 2 statt 3 Lagen je Behälter", 0, 5, 600, "Beantragt"),
    ("Handhebel statt Presse für kleine Lose", "Werkzeug / Vorrichtung", "LG-2 St. 20 Einpressen", "Presse in Wartung",
     "Überbrückung für 80 Ersatzteile.", "Presskraft wird nicht aufgezeichnet", "3 Hoch", "Noch offen", 1, 3, 80, "Entwurf"),
    ("Prüfumfang Akustik halbieren", "Prüfung", "PR-4 St. 20 Akustikprüfung", "Rückstand nach Störung",
     "Seit drei Monaten kein Fund.", "Geräusch fällt erst beim Kunden auf", "3 Hoch", "Stichprobe 50 %", -9, -2, 1000, "Abgelehnt"),
    ("Ersatzschrauben Charge 4711", "Material", "EPS-3 St. 20 Verschrauben", "Fehlmenge",
     "Gleiche Festigkeitsklasse, Prüfzeugnis liegt vor.", "Reibwert abweichend", "2 Mittel",
     "Drehwinkel überwachen", -40, -19, 2500, "Beendet"),
    ("Richten von Hand", "Prozess", "HT-5 St. 30 Richten", "Richtautomat ausgefallen",
     "Zwei geschulte Personen je Schicht.", "Rundlauf streut stärker", "2 Mittel", "Rundlauf 100 % messen", -55, -41, 900, "Beendet"),
]
abweichungen = []
for _i, (_titel, _art, _station, _anlass, _grund, _risiko, _wert, _absich, _ab, _bis, _stk, _status) in enumerate(_ABWEICHUNGEN, 1):
    _zeile = {"nummer": f"AB-{_i:04d}", "titel": _titel, "art": _art, "station": f"={_station}", "linie": f"={linie_zu(_station)}",
              "anlass": _anlass, "begruendung": _grund, "risiko": _risiko, "bewertung": _wert, "absicherung": _absich,
              "von": f"@{_ab:+d}", "bis": f"@{_bis:+d}", "max_stueck": _stk, "status": _status, "_von": 1, "_fertig": True}
    if _art == "Sonderfreigabe Teile" and SONDERFREIGABEN:
        _zeile["fehlerteil"] = f"={SONDERFREIGABEN[0]}"
    if _status in ("Freigegeben", "Abgelehnt", "Beendet"):
        _zeile["_frei_von"] = 2
    abweichungen.append(_zeile)

GILT = "Status = Freigegeben\nGültig ab <= heute\nGültig bis >= heute"
ABGELAUFEN = "Status = Freigegeben\nGültig bis < heute"
app("gmd-abweichung", "Prozessabweichungen & Sonderfreigaben", "📝", "Prozessingenieur · Qualität · Meister", "mittel",
    "Befristete Änderung an Prozess oder Prüfung beantragen, Freigabe nur durch die Qualität, läuft von selbst ab",
    [t("Abweichungen", "abweichungen",
       f("Nummer", "nummer", formular=False),
       f("Titel", "titel", required=True),
       f("Art", "art", "choice", ["Prozess", "Prüfung", "Material", "Werkzeug / Vorrichtung", "Sonderfreigabe Teile"], required=True),
       f("Linie", "linie", "reference", ref="gmd-stammdaten:linien", required=True, vor="meine-linie"),
       f("Station", "station", "reference", ref="gmd-stammdaten:stationen"),
       f("Fehlerteil (bei Sonderfreigabe)", "fehlerteil", "reference", ref="gmd-fehlerteile:fehlerteile", liste=False),
       f("Anlass", "anlass", required=True, liste=False),
       f("Begründung", "begruendung", "longtext", required=True, liste=False),
       f("Risiko", "risiko", "longtext", required=True, liste=False),
       f("Bewertung Risiko", "bewertung", "choice", ["1 Niedrig", "2 Mittel", "3 Hoch"], required=True),
       f("Absicherung", "absicherung", "longtext", required=True, liste=False),
       f("Gültig ab", "von", "date", required=True, vor="heute"),
       f("Gültig bis", "bis", "date", required=True),
       f("Höchstens Stück", "max_stueck", "number", liste=False),
       f("Status", "status", "choice", ["Entwurf", "Beantragt", "Freigegeben", "Abgelehnt", "Beendet"], required=True,
         vor="Entwurf",
         freigabe=[regel("Freigegeben", "Qualität", vier_augen=True, sperre=True),
                   regel("Abgelehnt", "Qualität", vier_augen=True, sperre=True),
                   regel("Beendet", "Qualität", sperre=True)])),
     t("Maßnahmen", "massnahmen",
       f("Maßnahme", "text", required=True), f("Abweichung", "abweichung", "reference", ref="abweichungen", required=True),
       f("Verantwortlich", "verantwortlich", "person"), f("Fällig", "faellig", "date"), f("Erledigt", "erledigt", "bool"))],
    [page("Aktiv", "aktiv",
          b("heading", text="Was gilt heute anders?", subtitle="Nur freigegebene Abweichungen in ihrer Laufzeit", level="1"),
          b("stat", width=4, label="Gilt heute", entity="abweichungen", where=GILT),
          b("stat", width=4, label="Läuft in 3 Tagen ab", entity="abweichungen", where=f"{GILT}\nGültig bis <= heute+3", warn_at="1"),
          b("stat", width=4, label="Abgelaufen, noch nicht beendet", entity="abweichungen", where=ABGELAUFEN, alarm_at="1"),
          b("table", width=8, title="An meiner Linie", entity="abweichungen", where=f"Linie = meine-linie\n{GILT}",
            columns="nummer, titel, station, bis", searchable=False, target_page="abweichung"),
          b("arbeitsplatz", width=4, entity="abweichungen", line_field="linie"),
          b("table", width=8, title="Alle Linien", entity="abweichungen", where=GILT, sort="bis", sort_dir="asc",
            columns="linie, titel, bis, bewertung", searchable=False, target_page="abweichung"),
          b("chart", width=4, label="Gilt heute je Linie", entity="abweichungen", field="linie", where=GILT),
          b("table", title="Abgelaufen: gilt nicht mehr, Prozess zurückstellen", entity="abweichungen", where=ABGELAUFEN,
            columns="linie, nummer, titel, bis", searchable=False, target_page="abweichung"),
          shopfloor=True),
     page("Antrag", "antrag",
          b("heading", text="Abweichung beantragen", subtitle="Befristet, begründet, abgesichert. Fertig? Status „Beantragt“ wählen.",
            level="2"),
          b("form", entity="abweichungen", submit_label="Antrag speichern"),
          b("table", title="Entwürfe", entity="abweichungen", where="Status = Entwurf", columns="nummer, titel, linie, bis",
            searchable=False, target_page="abweichung")),
     page("Freigabe", "freigabe",
          b("heading", text="Offene Anträge", subtitle="Freigeben darf nur die Qualität, nie den eigenen Antrag", level="2"),
          b("stat", width=4, label="Wartet auf Entscheid", entity="abweichungen", where="Status = Beantragt", warn_at="1", alarm_at="5"),
          b("stat", width=4, label="davon Risiko hoch", entity="abweichungen", where="Status = Beantragt\nBewertung Risiko = 3 Hoch",
            alarm_at="1"),
          b("stat", width=4, label="Offene Maßnahmen", entity="massnahmen", where="Erledigt = nein"),
          b("table", title="Beantragt", entity="abweichungen", where="Status = Beantragt",
            columns="nummer, titel, art, linie, bewertung, von, bis", searchable=False, target_page="abweichung")),
     page("Abweichung", "abweichung",
          b("stepper", title="Status", entity="abweichungen", field="status"),
          b("detail", width=8, entity="abweichungen"),
          b("related_list", width=4, title="Maßnahmen", entity="massnahmen", ref_field="abweichung"), nav=False),
     page("Auswertung", "auswertung",
          b("filter", entity="abweichungen", field="linie", field2="art", field3="von"),
          b("chart", width=6, label="Abweichungen je Linie", entity="abweichungen", field="linie"),
          b("donut", width=6, label="Nach Art", entity="abweichungen", field="art"),
          b("pivot", width=6, title="Risiko × Status", entity="abweichungen", row_field="bewertung", col_field="status"),
          b("timeline", width=6, label="Beginn je Monat", entity="abweichungen", field="von", months=6),
          b("checklist", title="Maßnahmen", entity="massnahmen", field="erledigt", label_field="text", detail="faellig"),
          b("table", title="Alle Abweichungen", entity="abweichungen", target_page="abweichung",
            columns="nummer, titel, linie, bewertung, bis, status"))],
    {"abweichungen": abweichungen,
     "massnahmen": [{"abweichung": f"#{n}", "text": text, "faellig": f"@{tage:+d}", "erledigt": fertig} for n, text, tage, fertig in [
         (1, "Schrauber 3 reparieren und kalibrieren", 6, False), (2, "Ersatzkamera bestellen", -3, True),
         (2, "Kamera einbauen und mit Grenzmustern prüfen", 2, False), (3, "Zweite Quelle für Fett Typ A freigeben", 15, False),
         (6, "Rezept 12 dauerhaft anpassen", -1, False), (7, "Druckminderer tauschen", 5, False),
         (11, "Mindestbestand Schrauben anheben", -20, True)]]},
    [script("Nummer vergeben", """
# Aus der Nummer des Eintrags: eindeutig, auch wenn zwei Personen gleichzeitig speichern.
if not record.get("nummer"):
    record["nummer"] = f"AB-{record['id']:04d}"
""", trigger="save", entity="abweichungen")],
    [gap("ablauf", "Eine Freigabe endet nicht von selbst: Der Status bliebe nach dem Ablaufdatum „Freigegeben“.",
         jetzt="„Aktiv“ ist kein Status, sondern eine Bedingung (Freigegeben und Gültig bis >= heute). Nach Ablauf "
               "verschwindet die Abweichung überall aus „Gilt heute“, ohne dass jemand etwas tut.")])
freigeben("gmd-abweichung", "abweichungen", "gmd-linien-tv")


# ---------------------------------------------------------------- Linien-TV
for _quelle, _tabelle in [("gmd-andon", "stoerungen"), ("gmd-stundentafel", "stundenwerte"), ("gmd-fehlerteile", "sperrungen"),
                          ("gmd-sicherheit", "meldungen"), ("gmd-sfm", "themen"), ("gmd-sfm", "kennzahlen")]:
    freigeben(_quelle, _tabelle, "gmd-linien-tv")
KOPF_CODE = """
linie = platz["linie"]
ui.set("kopf", text=linie or "Für diesen Bildschirm ist keine Linie eingestellt",
       subtitle="__TITEL__" + (f" · Schicht {schicht['name']}" if schicht else ""))
"""
# Stück gegen Stück, nicht der Durchschnitt der Stundenwerte: So passt die Zahl zu Soll und Ist daneben.
ERFUELLUNG_CODE = """
soll = ist = 0
if linie and schicht:
    for r in app.table("gmd-stundentafel:stundenwerte").filter(linie=linie, datum=schicht["datum"], schicht=schicht["name"]):
        soll += r["soll"] or 0
        ist += r["ist"] or 0
if soll:
    prozent = round(ist / soll * 100)
    ui.set("erfuellung", value=prozent, tone="success" if prozent >= 95 else "warning" if prozent >= 85 else "danger")
"""
MAX_STATIONEN = 6
TV_STATIONEN_CODE = STAND_CODE.replace("__QUELLE__", "gmd-schichtstart:freigaben") + f"""
meine = [li["id"] for li in app.table("gmd-stammdaten:linien").all() if linie and li["name"].lower() == linie.lower()]
hier = sorted([s for s in stationen if s["linie"] in meine], key=lambda s: s["nummer"] or 0)
staende = [stand(s) for s in hier]
for i in range({MAX_STATIONEN}):
    if i >= len(hier):
        ui.hide(f"station{{i + 1}}")
    else:
        frei, text = staende[i]
        ui.set(f"station{{i + 1}}", title=kurz(hier[i]), text=("🔴 " if not frei else "🟢 " if text == "Frei" else "🟡 ") + text,
               tone="danger" if not frei else "success" if text == "Frei" else "warning")
if len(hier) > {MAX_STATIONEN}:
    message(f"{{len(hier) - {MAX_STATIONEN}}} weitere Stationen stehen in der App „Schichtstart“.")
n = len([1 for frei, text in staende if frei])
ui.set("frei", value=f"{{n}} von {{len(hier)}}", tone="success" if hier and n == len(hier) else "danger")
"""
ANDON, STUNDEN, SFM = "gmd-andon:stoerungen", "gmd-stundentafel:stundenwerte", "gmd-sfm:themen"
STOERUNG_HIER = "Linie = meine-linie\nStatus != Behoben"
app("gmd-linien-tv", "Linien-TV", "📺", "alle in der Halle", "mittel",
    "Bildschirm an der Linie: Störungen, Soll/Ist, Freigaben, Sicherheit; richtet sich nach der Linie des Geräts",
    [],
    [page("Jetzt an der Linie", "jetzt",
          b("heading", width=8, text="Jetzt an der Linie", subtitle="", level="1", name="kopf"),
          # Zeigt nebenbei die Tabelle „Linien“: Ohne sie kann ein Bildschirm „Linie = meine-linie“ bei Verweisen nicht auflösen.
          b("stat", width=4, label="Ziel je Schicht", entity="gmd-stammdaten:linien", where="Name = meine-linie", aggregate="sum",
            field="ziel_schicht", unit="Stk."),
          b("stat", width=4, label="Offene Störungen", entity=ANDON, where=STOERUNG_HIER, warn_at="1", alarm_at="3"),
          b("stat", width=4, label="Fehlerteile heute", entity="gmd-fehlerteile:fehlerteile",
            where="Linie = meine-linie\nGefunden am = heute", aggregate="sum", field="menge", unit="Stk.", warn_at="1", alarm_at="5"),
          b("stat", width=4, label="Abweichungen aktiv", entity="gmd-abweichung:abweichungen", where=f"Linie = meine-linie\n{GILT}",
            warn_at="1"),
          b("stat", width=4, label="Soll bis jetzt", entity=STUNDEN, aggregate="sum", field="soll", where=MEINE_SCHICHT, unit="Stk."),
          b("stat", width=4, label="Ist", entity=STUNDEN, aggregate="sum", field="ist", where=MEINE_SCHICHT, unit="Stk."),
          b("stat", width=4, label="Erfüllung", entity=STUNDEN, aggregate="avg", field="erfuellung", where=MEINE_SCHICHT, unit="%",
            direction="lower_worse", warn_at="95", alarm_at="85", name="erfuellung"),
          b("table", width=6, title="Störungen", entity=ANDON, where=STOERUNG_HIER,
            columns="titel, prioritaet, status", searchable=False, page_size=4),
          b("table", width=6, title="Gilt heute anders", entity="gmd-abweichung:abweichungen", where=f"Linie = meine-linie\n{GILT}",
            columns="titel, bis", searchable=False, page_size=3),
          shopfloor=True),
     page("Diese Schicht", "schicht",
          b("heading", text="Diese Schicht", subtitle="", level="1", name="kopf"),
          b("stat", width=6, label="Ist", entity=STUNDEN, aggregate="sum", field="ist", where=MEINE_SCHICHT, unit="Stk."),
          b("stat", width=6, label="Erfüllung", entity=STUNDEN, aggregate="avg", field="erfuellung", where=MEINE_SCHICHT, unit="%",
            direction="lower_worse", warn_at="95", alarm_at="85", name="erfuellung"),
          b("chart", width=6, label="Ist je Stunde, Strich = Soll (Stück)", entity=STUNDEN, field="stunde", agg="sum", value_field="ist",
            target_field="soll", order="field", where=MEINE_SCHICHT),
          b("chart", width=6, label="Fehlmenge nach Grund (Stück)", entity=STUNDEN, field="grund", agg="sum", value_field="fehlmenge",
            where=f"{MEINE_SCHICHT}\nGrund bei Abweichung ist nicht leer"),
          shopfloor=True),
     page("Freigaben", "freigaben",
          b("heading", text="Freigaben", subtitle="", level="1", name="kopf"),
          b("stat", width=4, label="Stationen frei", entity="gmd-schichtstart:freigaben",
            where=f"{MEINE_SCHICHT}\nStatus = Freigegeben", name="frei"),
          b("stat", width=4, label="Stationen", entity="gmd-stammdaten:stationen", where="Linie = meine-linie"),
          b("stat", width=4, label="Ziel je Schicht", entity="gmd-stammdaten:linien", where="Name = meine-linie", aggregate="sum",
            field="ziel_schicht", unit="Stk."),
          *[b("notice", width=6, name=f"station{i}", title="", text="…", tone="info") for i in range(1, MAX_STATIONEN + 1)],
          shopfloor=True),
     page("Sicherheit und Werk", "werk",
          b("heading", text="Sicherheit und Werk", subtitle="Gilt für alle Linien", level="1"),
          b("stat", width=4, label="Tage ohne Unfall mit Ausfall", entity="gmd-sicherheit:meldungen", aggregate="days_since", field="datum",
            where="Art = Unfall mit Ausfall", direction="lower_worse", warn_at="30", alarm_at="7"),
          b("stat", width=4, label="Gefahren gemeldet (7 Tage)", entity="gmd-sicherheit:meldungen", where="Datum >= heute-7"),
          b("stat", width=4, label="Gesperrte Lose", entity="gmd-fehlerteile:sperrungen", where="Status = Gesperrt, In Klärung",
            warn_at="1", alarm_at="10"),
          b("stat", width=4, label="Liefertreue (7 Tage)", entity="gmd-sfm:kennzahlen", aggregate="avg", field="d", where="Datum >= heute-7",
            unit="%", direction="lower_worse", warn_at="95", alarm_at="90"),
          b("stat", width=4, label="Produktivität (7 Tage)", entity="gmd-sfm:kennzahlen", aggregate="avg", field="c",
            where="Datum >= heute-7", unit="%", direction="lower_worse", warn_at="90", alarm_at="80"),
          b("stat", width=4, label="Überfällige Themen", entity=SFM, where="Status != Erledigt\nFällig < heute", warn_at="1", alarm_at="5"),
          b("table", title="Themen bei Abteilung und Werksleitung", entity=SFM,
            where="Status != Erledigt\nEskalationsstufe = 3 Abteilung, 4 Werksleitung", columns="thema, bereich, stufe, faellig",
            searchable=False, page_size=4, sort="faellig", sort_dir="asc"),
          shopfloor=True),
     page("Einrichten", "einrichten",
          b("heading", text="Linien-TV einrichten", subtitle="Diese Seite gehört nicht auf den Bildschirm", level="1"),
          b("arbeitsplatz", width=6, title="Vorschau für eine Linie", entity="gmd-schichtstart:freigaben", line_field="linie"),
          b("notice", width=6, title="Nur für die Vorschau", tone="info",
            text="Die Auswahl links gilt für diesen Browser. Ein gekoppelter Bildschirm bekommt seine Linie beim Gerät eingetragen."),
          b("text", text="So kommt der Linien-TV auf einen Bildschirm:\n"
                         "1. „Geräte“ öffnen und ein Gerät anlegen. Bei „Linie“ den Namen genau wie in der Liste unten eintragen.\n"
                         "2. Die vier Seiten „Jetzt an der Linie“, „Diese Schicht“, „Freigaben“ und „Sicherheit und Werk“ anhaken, "
                         "diese Seite nicht.\n"
                         "3. „Neuen Code erzeugen“. Am Bildschirm die Adresse mit /tafel/ öffnen und den Code eintippen (15 Minuten gültig).\n"
                         "4. Auf den Bildschirm klicken: Vollbild."),
          b("button", label="Geräte öffnen (für Designer)", target="url", url="/geraete/"),
          b("table", title="Linien in den Stammdaten", entity="gmd-stammdaten:linien", columns="name, bereich", searchable=False,
            sort="name", sort_dir="asc"))],
    {},
    [script("Kopf Jetzt an der Linie", KOPF_CODE.replace("__TITEL__", "Jetzt an der Linie") + ERFUELLUNG_CODE, page="jetzt"),
     script("Kopf Diese Schicht", KOPF_CODE.replace("__TITEL__", "Diese Schicht, Soll und Ist") + ERFUELLUNG_CODE, page="schicht"),
     script("Stand der Stationen", KOPF_CODE.replace("__TITEL__", "Freigaben zum Schichtstart") + TV_STATIONEN_CODE, page="freigaben")],
    [gap("tafel_modus", "Für die Halle gab es nur öffentliche Seiten oder ein angemeldetes Konto am Fernseher, und je Linie eine Seite.",
         jetzt="Gekoppeltes Gerät mit vier Seiten im Wechsel. „Linie = meine-linie“ nimmt die Linie des Geräts, eine Seite reicht für alle."),
     gap("fremde_tabellen", "Jede App kannte nur ihre eigenen Tabellen; für eine gemeinsame Tafel hätte man Daten kopiert.",
         jetzt="Tabellen aus acht Apps, nur lesend freigegeben, keine Kopie.")])
