"""Baustein „Einbettung“: fremde Dashboards und Seiten über einen EmbedProvider (builder.sdk).

Auf einer Tafel (request.geraet, ADR 0019) ist die Seite nur zum Ansehen: ohne Formulare, neue Fenster und Link.
Verbietet sie das Einbetten, steht dort der Grund statt einer leeren Fläche."""
from urllib.parse import urlparse

from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from .blocks import register


def _adresse(props):
    """(Anbieter, Adresse, Fehler) zu den Einstellungen des Bausteins."""
    from ..anbindung import plugins

    url = str(props.get("url") or "").strip()
    provider = plugins.EMBEDS.get(props.get("provider") or "iframe")
    if provider is None:
        return None, url, gettext("Der Anbieter „%(key)s“ ist nicht geladen.") % {"key": props.get("provider")}
    if not url:
        return provider, url, gettext("Bitte eine Adresse eintragen.")
    if not provider.allowed(url):
        return provider, url, gettext("Diese Adresse darf nicht eingebettet werden. Der Betrieb gibt Hosts über "
                                      "EMBED_HOSTS frei (nur https).")
    return provider, url, ""


def adressfehler(props):
    """Warum die Adresse des Bausteins nicht gezeigt wird, soweit der Baukasten es ohne Nachfrage weiß, sonst ""."""
    return _adresse(props)[2]


def sperrgrund(request, props):
    """Warum die Webseite im iframe leer bliebe, sonst "". Fragt die Seite selbst (höchstens alle zehn Minuten).
    Nur für den eingebauten Anbieter: Adressen von Plugins können Einmal-Token enthalten."""
    from ..anbindung import einbettung

    provider, url, fehler = _adresse(props)
    if fehler or provider.key != "iframe":
        return fehler
    found = einbettung.sperre(url, provider.allowed, f"{request.scheme}://{request.get_host()}")
    if found is None:
        return ""
    grund, host = found
    if grund == einbettung.WEITERLEITUNG:
        return gettext("%(from)s leitet auf %(host)s weiter, und dieser Host ist nicht freigegeben (EMBED_HOSTS, nur https). "
                       "Vielleicht verlangt die Webseite eine Anmeldung.") % {"from": urlparse(url).hostname, "host": host}
    return gettext("%(host)s verbietet, in anderen Seiten angezeigt zu werden. Das legt der Betreiber der Webseite "
                   "fest, der Baukasten kann es nicht ändern.") % {"host": host}


def prep_embed(request, app, block):
    props = block["props"]
    tafel = getattr(request, "geraet", None) is not None
    provider, url, fehler = _adresse(props)
    if tafel and not fehler:
        fehler = sperrgrund(request, props)
    if fehler:
        return {"error": fehler}
    try:
        height = max(200, min(2000, int(props.get("height") or 600)))
    except (TypeError, ValueError):
        height = 600
    return {"height": height, "tafel": tafel, **provider.render(url, props, request)}


register("embed", _("Einbettung"), "🖼️", [
    {"key": "title", "label": _("Überschrift (optional)"), "type": "text", "default": ""},
    {"key": "provider", "label": _("Anbieter"), "type": "select", "default": "iframe",
     "options": [["iframe", _("Webseite oder Dashboard (iframe)")]]},
    {"key": "url", "label": _("Adresse (https)"), "type": "text", "default": "",
     "help": _("Bleibt die Fläche leer, verbietet die Webseite meist das Einbetten. Auf einer Tafel ist sie nur zum "
               "Ansehen und füllt den Bildschirm, wenn die Seite sonst nichts enthält.")},
    {"key": "height", "label": _("Höhe in Pixeln"), "type": "number", "default": 600,
     "help": _("Von 200 bis 2000. Auf einer Tafel wird die Höhe ignoriert, wenn nur die Einbettung auf der Seite steht: "
               "Dann füllt sie den ganzen Bildschirm.")},
], prep_embed, "Anbindung", _("Dashboard oder Seite eines anderen Systems einbetten (Power BI, Grafana …)"))
