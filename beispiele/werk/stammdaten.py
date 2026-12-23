"""Stammdaten Shopfloor: Linien, Anlagen, Stationen und Maschinenstunden einmal pflegen, überall nutzen.

Die anderen Shopfloor-Apps lesen diese Tabellen (helfer.freigeben, ADR 0018). Der Name einer Linie ist
derselbe wie in den Auswahlfeldern der älteren Werks-Apps, damit „Linie = meine-linie“ überall passt.
Die Tabelle „maschinenstunden“ hat genau das Format, das plugins/maschinendaten schreibt.
"""
import random

from helfer import LINIEN, app, b, f, page, t

R = random.Random(815)

# Linie: (Bereich, Taktzeit in s, Ziel je Stunde, Ziel je Schicht)
WERTE = {"ZS-1 Zahnstange": ("Fertigung", 45, 80, 620), "LG-2 Lenkgetriebe": ("Montage", 58, 60, 480),
         "EPS-3 Servoeinheit": ("Montage", 68, 52, 410), "PR-4 Endprüfung": ("Prüfung", 31, 115, 900),
         "HT-5 Härterei": ("Fertigung", 90, 40, 300), "VM-6 Ventilmontage": ("Montage", 52, 68, 540)}
# Kurzname: (Bezeichnung, Linie, Art)
ANLAGEN = {"ZS-DREH-1": ("Drehmaschine Zahnstange", 0, "Zerspanung"), "ZS-RAEUM-1": ("Räummaschine", 0, "Zerspanung"),
           "LG-PRESS-1": ("Einpressstation Ritzel", 1, "Presse"), "LG-SCHRAUB-1": ("Schraubstation Gehäuse", 1, "Schrauber"),
           "EPS-SCHRAUB-1": ("Schraubstation Motorflansch", 2, "Schrauber"), "EPS-FUEGE-1": ("Fügestation Servoeinheit", 2, "Presse"),
           "PR-PRUEF-1": ("Endprüfstand 1", 3, "Prüfstand"), "PR-PRUEF-2": ("Endprüfstand 2", 3, "Prüfstand"),
           "HT-OFEN-1": ("Induktionshärteanlage", 4, "Ofen"), "VM-MONT-1": ("Ventilmontageautomat", 5, "Montageautomat")}
STATIONEN = {0: ["Drehen", "Räumen", "Messen"], 1: ["Vormontage", "Einpressen", "Verschrauben", "Fetten"],
             2: ["Motor fügen", "Verschrauben", "Stecker und Kabel"], 3: ["Funktionsprüfung", "Akustikprüfung", "Verpacken"],
             4: ["Beladen", "Härten", "Richten"], 5: ["Hülse montieren", "Dichtheit prüfen"]}
STOERCODES = ["E101 Teil fehlt", "E205 Drehmoment nicht erreicht", "E310 Lichtgitter unterbrochen", "E412 Werkzeugbruch",
              "E520 Druckluft niedrig"]


def station(linie, i):
    """„EPS-3 St. 20 Verschrauben“: Name einer Station, wie ihn auch der Barcode am Platz enthält."""
    return f"{LINIEN[linie].split()[0]} St. {(i + 1) * 10} {STATIONEN[linie][i]}"


STATION_NAMEN = {linie: [station(linie, i) for i in range(len(namen))] for linie, namen in STATIONEN.items()}


def _maschinenstunden():
    zeilen = []
    for kurz, (_name, linie, _art) in ANLAGEN.items():
        ziel = WERTE[LINIEN[linie]][2]
        zaehler = R.randint(200_000, 900_000)
        for zurueck in range(47, -1, -1):
            stillstand = round(R.choice([0, 0, 0, 1.5, 4, 7.5, 18]) * R.uniform(0.7, 1.3), 1)
            gut = int(ziel * (60 - stillstand) / 60 * R.uniform(0.88, 1.0))
            schlecht = R.choice([0, 0, 0, 1, 1, 2, 4])
            zaehler += gut + schlecht
            zeilen.append({"schluessel": f"maschinenstunde:{kurz}:-{zurueck}", "anlage": kurz, "datum": f"stundentag:-{zurueck}",
                           "stunde": f"stunde:-{zurueck}", "gutteile": gut, "schlechtteile": schlecht, "zaehler": zaehler,
                           "stillstand_min": stillstand, "stoercode": R.choice(STOERCODES) if stillstand else "",
                           "stoerungen": R.randint(1, 3) if stillstand else 0})
    return zeilen


app("gmd-stammdaten", "Stammdaten Shopfloor", "🏭", "Meister, Arbeitsvorbereitung", "mittel",
    "Linien, Anlagen und Stationen einmal pflegen; Maschinenstunden aus dem Edge-Gateway",
    [t("Linien", "linien",
       f("Name", "name", required=True), f("Bereich", "bereich", "choice", ["Fertigung", "Montage", "Prüfung"]),
       f("Taktzeit (s)", "takt", "number"), f("Ziel je Stunde", "ziel_stunde", "number"),
       f("Ziel je Schicht", "ziel_schicht", "number"), f("In Betrieb", "aktiv", "bool")),
     t("Anlagen", "anlagen",
       f("Kurzname", "kurzname", required=True), f("Bezeichnung", "bezeichnung", required=True),
       f("Linie", "linie", "reference", ref="linien", required=True),
       f("Art", "art", "choice", ["Zerspanung", "Presse", "Schrauber", "Prüfstand", "Ofen", "Montageautomat"])),
     t("Stationen", "stationen",
       f("Name", "name", required=True), f("Linie", "linie", "reference", ref="linien", required=True),
       f("Nummer", "nummer", "number")),
     # Schreibt das Edge-Gateway (docs/anleitungen/maschinendaten.md; API dafür im Designer einschalten); nicht Gemessenes bleibt leer
     t("Maschinenstunden", "maschinenstunden",
       f("Schlüssel", "schluessel", required=True, liste=False), f("Anlage", "anlage"), f("Datum", "datum", "date"),
       f("Stunde", "stunde"), f("Gutteile", "gutteile", "number"), f("Schlechtteile", "schlechtteile", "number"),
       f("Zählerstand", "zaehler", "number", liste=False), f("Stillstand (min)", "stillstand_min", "decimal"),
       f("Störcode", "stoercode"), f("Störungen", "stoerungen", "number"))],
    [page("Übersicht", "uebersicht",
          b("heading", text="Stammdaten Shopfloor", subtitle="Einmal pflegen, in allen Shopfloor-Apps nutzen", level="1"),
          b("stat", width=4, label="Linien", entity="linien"), b("stat", width=4, label="Anlagen", entity="anlagen"),
          b("stat", width=4, label="Stationen", entity="stationen"),
          b("table", title="Linien", entity="linien"),
          b("form", width=6, entity="linien", submit_label="Linie anlegen"),
          b("notice", width=6, title="Namen nicht nebenbei ändern", tone="warning",
            text="Der Name einer Linie steckt auch in der Einstellung der Linien-PCs und Tafeln. "
                 "Nach einer Umbenennung den Platz dort neu wählen.")),
     page("Anlagen und Stationen", "anlagen",
          b("table", title="Anlagen", entity="anlagen", searchable=True),
          b("form", width=6, entity="anlagen", submit_label="Anlage anlegen"),
          b("form", width=6, entity="stationen", submit_label="Station anlegen"),
          b("table", title="Stationen", entity="stationen", searchable=True)),
     page("Maschinenstunden", "maschinenstunden",
          b("heading", text="Maschinenstunden", subtitle="Verdichtet je Stunde, keine Rohsignale, kein Bezug zu Personen", level="2"),
          b("stat", width=4, label="Gutteile heute", entity="maschinenstunden", aggregate="sum", field="gutteile", where="Datum = heute"),
          b("stat", width=4, label="Schlechtteile heute", entity="maschinenstunden", aggregate="sum", field="schlechtteile",
            where="Datum = heute"),
          b("stat", width=4, label="Stillstand heute (min)", entity="maschinenstunden", aggregate="sum", field="stillstand_min",
            where="Datum = heute"),
          b("chart", width=6, label="Stillstand je Anlage (min)", entity="maschinenstunden", field="anlage", agg="sum",
            value_field="stillstand_min", where="Datum >= heute-1"),
          b("chart", width=6, label="Stillstand je Störcode (min)", entity="maschinenstunden", field="stoercode", agg="sum",
            value_field="stillstand_min", where="Störcode ist nicht leer"),
          b("table", entity="maschinenstunden", page_size=24))],
    {"linien": [{"name": n, "bereich": w[0], "takt": w[1], "ziel_stunde": w[2], "ziel_schicht": w[3], "aktiv": True}
                for n, w in WERTE.items()],
     "anlagen": [{"kurzname": k, "bezeichnung": n, "linie": f"={LINIEN[i]}", "art": a} for k, (n, i, a) in ANLAGEN.items()],
     "stationen": [{"name": n, "linie": f"={LINIEN[i]}", "nummer": (j + 1) * 10}
                   for i, namen in STATION_NAMEN.items() for j, n in enumerate(namen)],
     "maschinenstunden": _maschinenstunden()})
