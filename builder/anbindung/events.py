"""Ausgehende Ereignisse: Outbox, Abonnements (Webhooks) und EventSinks aus Plugins.

Ablauf:
1. Eine Änderung (Eintrag angelegt/geändert/gelöscht, App veröffentlicht, Skript fehlgeschlagen)
   schreibt in derselben Transaktion ein Event und je passendem Empfänger eine Delivery.
   Rollt die Änderung zurück, verschwindet auch das Ereignis (Outbox-Prinzip).
2. Der Hintergrunddienst stellt fällige Zustellungen zu (deliver_pending): Webhooks per HTTP POST
   mit HMAC-Signatur, nur an Hosts aus HTTP_ALLOWED_HOSTS; Plugins über EventSink.handle().
3. Fehlschläge werden mit wachsendem Abstand wiederholt (1, 5, 15, 60, 180 Minuten …), nach
   MAX_ATTEMPTS aufgegeben und alarmiert. Zugestellte Ereignisse werden nach 14 Tagen gelöscht.

Signatur: Kopfzeile X-Baukasten-Signatur: sha256=<HMAC-SHA256 des Körpers mit dem Geheimnis des
Abonnements>. Empfänger prüfen sie, bevor sie dem Inhalt trauen.
"""
import hashlib
import hmac
import json
import logging
import secrets
import uuid
from datetime import timedelta

from django.db.models.signals import post_delete, post_save, pre_save
from django.utils import timezone

log = logging.getLogger(__name__)
BACKOFF_MINUTES = [1, 5, 15, 60, 180, 360, 720]
MAX_ATTEMPTS = len(BACKOFF_MINUTES) + 1
KEEP_DAYS = 14


def new_secret():
    return secrets.token_hex(32)


def sign(secret, body):
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _cache_key(app_id):
    return f"baukasten-abos-{app_id}"


def _subscriptions(app_id):
    """Aktive Abonnements einer App, kurz zwischengespeichert: Ein CSV-Import mit tausend Einträgen
    soll nicht tausendmal nachfragen. Änderungen an Abonnements leeren den Speicher sofort."""
    from django.core.cache import cache

    from ..models import Subscription

    found = cache.get(_cache_key(app_id))
    if found is None:
        found = list(Subscription.objects.filter(app_id=app_id, active=True))
        cache.set(_cache_key(app_id), found, 60)
    return found


def _forget_subscriptions(sender, instance, **kwargs):
    from django.core.cache import cache

    cache.delete(_cache_key(instance.app_id))


def emit(event_type, app=None, entity=None, **data):
    """Legt ein Ereignis mit seinen Zustellungen an (in der laufenden Transaktion)."""
    from . import plugins
    from ..models import Delivery, Event

    subs = []
    if app is not None:
        subs = [s for s in _subscriptions(app.pk)
                if event_type in (s.events or []) and (s.entity_id is None or (entity and s.entity_id == entity.pk))]
    sinks = [key for key, sink in plugins.SINKS.items() if not sink.events or event_type in sink.events]
    if not subs and not sinks:
        return None
    payload = {"id": str(uuid.uuid4()), "event": event_type, "time": timezone.now().isoformat(),
               "app": app.slug if app else None, "table": entity.slug if entity else None, **data}
    event = Event.objects.create(app=app, type=event_type, payload=payload)
    now = timezone.now()
    Delivery.objects.bulk_create(
        [Delivery(event=event, subscription=s, next_attempt_at=now) for s in subs]
        + [Delivery(event=event, sink=key, next_attempt_at=now) for key in sinks])
    return event


def _send(delivery):
    from . import plugins
    from .services import http_request

    payload = delivery.event.payload
    if delivery.subscription_id:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        response = http_request("POST", delivery.subscription.url, data=body, headers={
            "Content-Type": "application/json",
            "X-Baukasten-Ereignis": payload.get("event", ""),
            "X-Baukasten-Zustellung": str(delivery.pk),
            "X-Baukasten-Signatur": sign(delivery.subscription.secret, body),
        })
        response.raise_for_status()
        return
    sink = plugins.SINKS.get(delivery.sink)
    if sink is None:
        raise RuntimeError(f"EventSink „{delivery.sink}“ ist nicht geladen")
    sink.handle(dict(payload))


def deliver_pending(limit=200, now=None):
    """Stellt fällige Zustellungen zu. Gibt (zugestellt, fehlgeschlagen) zurück."""
    from . import alerts
    from ..models import Delivery

    now = now or timezone.now()
    done = failed = 0
    due = (Delivery.objects.filter(status=Delivery.PENDING, next_attempt_at__lte=now)
           .select_related("event", "event__app", "subscription")[:limit])
    for delivery in due:
        try:
            _send(delivery)
        except Exception as exc:  # noqa: BLE001 - jede Art Fehler: später erneut
            failed += 1
            delivery.attempts += 1
            delivery.last_error = f"{type(exc).__name__}: {exc}"[:500]
            if delivery.attempts >= MAX_ATTEMPTS:
                delivery.status = Delivery.FAILED
                target = delivery.subscription.url if delivery.subscription_id else delivery.sink
                alerts.notify_failure(source="event_delivery", title=f"Ereignis an {target} aufgegeben",
                                      details=delivery.last_error, app=delivery.event.app)
            else:
                delivery.next_attempt_at = now + timedelta(minutes=BACKOFF_MINUTES[delivery.attempts - 1])
            delivery.save(update_fields=["attempts", "last_error", "status", "next_attempt_at"])
            continue
        delivery.status = Delivery.DONE
        delivery.attempts += 1
        delivery.save(update_fields=["status", "attempts"])
        done += 1
    return done, failed


def cleanup(now=None):
    from ..models import Event

    now = now or timezone.now()
    old = Event.objects.filter(created_at__lt=now - timedelta(days=KEEP_DAYS)).exclude(deliveries__status="offen")
    return old.delete()[0]


# ---------------------------------------------------------------- Signale


def _record_data(record):
    return {"record": {"id": record.pk, "data": record.data}}


def _record_saved(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    entity = instance.entity
    emit("record.created" if created else "record.updated", app=entity.app, entity=entity, **_record_data(instance))


def _record_deleted(sender, instance, **kwargs):
    try:
        entity = instance.entity
    except Exception:  # noqa: BLE001 - Tabelle wird gerade mitgelöscht
        return
    emit("record.deleted", app=entity.app, entity=entity, **_record_data(instance))


def _app_pre_save(sender, instance, raw=False, **kwargs):
    if raw or not instance.pk:
        instance._was_published = False
        return
    instance._was_published = type(instance).objects.filter(pk=instance.pk, published=True).exists()


def _app_saved(sender, instance, raw=False, **kwargs):
    if not raw and instance.published and not getattr(instance, "_was_published", True):
        emit("app.published", app=instance, name=instance.name)


def _run_saved(sender, instance, created, raw=False, **kwargs):
    if raw or not created or instance.ok:
        return
    script = instance.script
    emit("script.failed", app=script.app, script=script.slug, name=script.name,
         error=(instance.log or "")[-2000:])


def connect():
    from ..models import App, Record, ScriptRun, Subscription

    post_save.connect(_forget_subscriptions, sender=Subscription, dispatch_uid="events-subs-saved")
    post_delete.connect(_forget_subscriptions, sender=Subscription, dispatch_uid="events-subs-deleted")

    post_save.connect(_record_saved, sender=Record, dispatch_uid="events-record-saved")
    post_delete.connect(_record_deleted, sender=Record, dispatch_uid="events-record-deleted")
    pre_save.connect(_app_pre_save, sender=App, dispatch_uid="events-app-pre")
    post_save.connect(_app_saved, sender=App, dispatch_uid="events-app-saved")
    post_save.connect(_run_saved, sender=ScriptRun, dispatch_uid="events-run-saved")
