"""Bausteine der Generatoren in diesem Ordner: kurze Schreibweisen für Felder, Seiten, Skripte und Apps."""
APPS = []

LINIEN = ["ZS-1 Zahnstange", "LG-2 Lenkgetriebe", "EPS-3 Servoeinheit", "PR-4 Endprüfung", "HT-5 Härterei",
          "VM-6 Ventilmontage"]
SCHICHTEN = ["Früh", "Spät", "Nacht"]
VORNAMEN = ["Ayşe", "Bernd", "Chiara", "Dragan", "Elif", "Frank", "Gül", "Heike", "Ivan", "Jana", "Kemal", "Lena",
            "Marco", "Nadine", "Oleksandr", "Petra", "Rüdiger", "Selin", "Thomas", "Uwe", "Vesna", "Wolfgang",
            "Yusuf", "Zoe"]
NACHNAMEN = ["Abele", "Bauer", "Celik", "Dietrich", "Engel", "Fuchs", "Gruber", "Hahn", "Ilić", "Jäger", "Kaya",
             "Lutz", "Maier", "Nowak", "Ott", "Pfeiffer", "Rapp", "Schäfer", "Traub", "Ulrich", "Vogel", "Wolf"]


def f(label, key, type="text", choices=None, ref=None, required=False, formula="", liste=True, formular=True, vor="",
      freigabe=()):
    """Feld. vor: Vorbelegung („aktuelle-schicht“, „meine-linie“, …), freigabe: Regeln aus regel()."""
    out = {"label": label, "key": key, "type": type}
    if choices:
        out["choices"] = choices
    if ref:
        out["reference"] = ref
    if required:
        out["required"] = True
    if formula:
        out["formula"] = formula
    if not liste:
        out["show_in_list"] = False
    if not formular:
        out["show_in_form"] = False
    if vor:
        out["default"] = vor
    if freigabe:
        out["approvals"] = list(freigabe)
    return out


def regel(wert, *gruppen, vier_augen=False, sperre=False):
    """Freigabe-Regel eines Auswahlfelds: Nur diese Gruppen setzen den Wert."""
    return {"value": wert, "groups": list(gruppen), "four_eyes": vier_augen, "lock": sperre}


def b(type, width=12, name=None, refresh=None, **props):
    out = {"type": type, "width": width, "props": props}
    if name:
        out["name"] = name
    if refresh:
        out["refresh"] = refresh  # Sekunden, für Tafeln am Linien-Bildschirm
    return out


def t(name, slug, *fields):
    return {"name": name, "slug": slug, "fields": list(fields)}


def page(title, slug, *layout, nav=True, public=False, shopfloor=False):
    out = {"title": title, "slug": slug, "layout": list(layout)}
    if shopfloor:
        out["display"] = "shopfloor"
    if not nav:
        out["show_in_nav"] = False
    if public:
        out["public"] = True
    return out


def script(name, code, trigger="page", page=None, entity=None, interval=None):
    out = {"name": name, "language": "python", "trigger": trigger, "code": code.strip() + "\n"}
    if page:
        out["page"] = page
    if entity:
        out["entity"] = entity
    if interval:
        out["interval_minutes"] = interval
    return out


def gap(key, ersatz, jetzt=""):
    """Ein fehlender Baustein, wie er zuerst ersatzweise gebaut wurde und – falls inzwischen eingebaut – wie jetzt."""
    out = {"baustein": key, "ersatz": ersatz, "geloest": bool(jetzt)}
    if jetzt:
        out["jetzt"] = jetzt
    return out


def app(slug, name, icon, rolle, komplexitaet, description, entities, pages, data, scripts=(), nachbauten=()):
    APPS.append({
        "slug": slug, "name": name, "icon": icon, "description": description,
        "rolle": rolle, "komplexitaet": komplexitaet,
        "entities": entities, "pages": pages, "scripts": list(scripts),
        "beispieldaten": data, "nachbauten": list(nachbauten),
    })


def freigeben(slug, tabelle, *apps):
    """Tabelle einer Werks-App für andere Werks-Apps lesbar machen (gemeinsame Stammdaten, ADR 0018).
    Aufrufen, nachdem die Quell-App mit app() angelegt ist."""
    quelle = next(a for a in APPS if a["slug"] == slug)
    if tabelle not in {e["slug"] for e in quelle["entities"]}:
        raise ValueError(f"{slug} hat keine Tabelle {tabelle}")
    ziel = quelle.setdefault("freigaben", {}).setdefault(tabelle, [])
    ziel.extend(a for a in apps if a not in ziel)
