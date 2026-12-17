"""Verbindungen zu anderen Systemen (Modell Connection), eingerichtet unter /admin/.

- Zugangsdaten nur als Platzhalter {secret:NAME} in den Einstellungen; der Wert kommt aus der
  Umgebung (CONNECTION_SECRET_NAME) und erscheint nirgends in der Oberfläche.
- Freigabe je App: Eine Verbindung mit ausgewählten Apps steht nur diesen zur Verfügung.
- Prüfung: Der Hintergrunddienst testet aktive Verbindungen regelmäßig (CONNECTION_CHECK_MINUTES);
  das Ergebnis steht in /admin/ und unter /metrics (baukasten_connection_up).
- KI-Modelle (Art „KI-Modell“, Typ „openai“) haben keinen Treiber, sondern builder/anbindung/ki.py.
- Hosts: Treiber nennen die Hosts ihrer Verbindungen, daraus entsteht die Kommunikationsmatrix
  (python manage.py kommunikationsmatrix).
"""
import os
import re

from django.utils import timezone
from django.utils.translation import gettext as _

SECRET = re.compile(r"\{secret:([A-Za-z0-9_]+)\}")


class ConnectionError(Exception):  # noqa: A001 - eigener Name, bewusst sprechend
    pass


def resolve(value):
    """Setzt {secret:NAME} aus CONNECTION_SECRET_NAME ein (rekursiv in Listen und Dictionaries)."""
    if isinstance(value, dict):
        return {k: resolve(v) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v) for v in value]
    if not isinstance(value, str):
        return value

    def replace(match):
        name = match.group(1).upper()
        secret = os.environ.get(f"CONNECTION_SECRET_{name}")
        if secret is None:
            raise ConnectionError(_("Geheimnis „%(name)s“ fehlt (Umgebungsvariable CONNECTION_SECRET_%(name)s).")
                                  % {"name": name})
        return secret

    return SECRET.sub(replace, value)


def driver_for(connection):
    from . import plugins

    driver = plugins.DRIVERS.get(connection.type)
    if driver is None:
        raise ConnectionError(_("Für den Typ „%(type)s“ ist kein Treiber geladen.") % {"type": connection.type})
    return driver


def is_ki(connection):
    from ..models import Connection

    return connection.kind == Connection.KI


def url_of(connection):
    if is_ki(connection):
        return str(resolve(connection.settings or {}).get("base_url") or "")
    return driver_for(connection).build_url(resolve(connection.settings or {}))


def datasource_connections():
    from ..models import Connection

    return Connection.objects.filter(kind=Connection.DATASOURCE, active=True).prefetch_related("apps")


def allowed(connection, app):
    app_ids = [a.pk for a in connection.apps.all()]
    return not app_ids or (app is not None and app.pk in app_ids)


def hosts(connection):
    if is_ki(connection):
        from . import ki

        return ki.hosts(connection)
    try:
        return [h for h in driver_for(connection).hosts(url_of(connection)) if h]
    except ConnectionError:
        return []


def check(connection, timeout=5):
    """Prüft eine Verbindung und speichert das Ergebnis. Gibt True/False zurück."""
    try:
        if is_ki(connection):
            from . import ki

            ki.health(connection, timeout)
        else:
            driver_for(connection).health(url_of(connection), timeout)
        ok, message = True, _("erreichbar")
    except Exception as exc:  # noqa: BLE001 - jede Art Fehler ist ein Ergebnis
        from .datasources import _clean_message

        ok = False
        try:
            message = _clean_message(exc, url_of(connection))
        except Exception:  # noqa: BLE001
            message = type(exc).__name__
    for key, value in os.environ.items():  # Geheimnisse nie in die Meldung
        if key.startswith("CONNECTION_SECRET_") and value:
            # Auch in der Schreibweise des Betriebssystems: Pfade erscheinen unter Windows mit „\“.
            for variant in {value, value.replace("/", "\\"), value.replace("\\", "/")}:
                message = str(message).replace(variant, "***")
    connection.last_check_at = timezone.now()
    connection.last_check_ok = ok
    connection.last_check_message = str(message)[:500]
    connection.save(update_fields=["last_check_at", "last_check_ok", "last_check_message"])
    return ok


def check_all():
    from ..models import Connection

    return {c.name: check(c) for c in Connection.objects.filter(active=True)}
