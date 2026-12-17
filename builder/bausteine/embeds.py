"""Baustein „Einbettung“: fremde Dashboards und Seiten über einen EmbedProvider (builder.sdk)."""
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from .blocks import register


def prep_embed(request, app, block):
    from ..anbindung import plugins

    props = block["props"]
    url = str(props.get("url") or "").strip()
    provider = plugins.EMBEDS.get(props.get("provider") or "iframe")
    if provider is None:
        return {"error": gettext("Der Anbieter „%(key)s“ ist nicht geladen.") % {"key": props.get("provider")}}
    if not url:
        return {"error": gettext("Bitte eine Adresse eintragen.")}
    if not provider.allowed(url):
        return {"error": gettext("Diese Adresse darf nicht eingebettet werden. Der Betrieb gibt Hosts über "
                                 "EMBED_HOSTS frei (nur https).")}
    try:
        height = max(200, min(2000, int(props.get("height") or 600)))
    except (TypeError, ValueError):
        height = 600
    return {"height": height, **provider.render(url, props, request)}


register("embed", _("Einbettung"), "🖼️", [
    {"key": "title", "label": _("Überschrift (optional)"), "type": "text", "default": ""},
    {"key": "provider", "label": _("Anbieter"), "type": "select", "default": "iframe",
     "options": [["iframe", _("Webseite oder Dashboard (iframe)")]]},
    {"key": "url", "label": _("Adresse (https)"), "type": "text", "default": ""},
    {"key": "height", "label": _("Höhe in Pixeln"), "type": "number", "default": 600},
], prep_embed, "Anbindung", _("Dashboard oder Seite eines anderen Systems einbetten (Power BI, Grafana …)"))
