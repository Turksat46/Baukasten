"""MQTT: abonniert Themen eines Brokers. Sendet nie etwas. Braucht paho-mqtt (Extra „mqtt“)."""
import hashlib
import ssl

from ..verdichten import MENGE, ZUSTAND
from . import Quelle, aus_json, jetzt, lies_zeit, paket_fehlt

LEBENSZEICHEN = 10


class MqttQuelle(Quelle):
    signal_felder = {"topic": True, "feld": False, "zeit_feld": False}

    def einstellen(self, a):
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            raise paket_fehlt("paho-mqtt", "mqtt", "mqtt") from None
        self.mqtt = mqtt
        self.host = a.text("host", pflicht=True)
        tls = a.schalter("tls", True)
        self.port = int(a.zahl("port", 8883 if tls else 1883, 1, 65535))
        self.benutzer, self.passwort = a.text("benutzer"), a.geheimnis("passwort")
        self.ca_datei = a.pfad("ca_datei")
        self.kennung = a.text("client_id", f"baukasten-gateway-{self.name}")
        self.tls = None
        if tls:  # Zertifikat und Hostname werden immer geprüft
            self.tls = ssl.create_default_context()
            try:
                if self.ca_datei:
                    self.tls.load_verify_locations(cafile=str(self.ca_datei))
            except OSError as exc:
                raise a.fehler(f"ca_datei {self.ca_datei} ist nicht lesbar: {exc}") from None
        self.offen = bool(self.passwort and not tls)
        self.themen = {}
        for signal in self.signale:
            thema = signal.wo["topic"]
            if "+" in thema or "#" in thema:
                raise a.fehler(f"topic „{thema}“: Platzhalter (+, #) gehen nicht, jedes Signal braucht sein eigenes Thema.")
            if signal.art == MENGE and not signal.wo["zeit_feld"]:
                raise a.fehler(f"{signal.name}: Mengen brauchen zeit_feld (Zeitstempel der Buchung im JSON). Der Broker "
                               "stellt Nachrichten auch doppelt zu; mit der Ankunftszeit zählte jede als neue Buchung.")
            self.themen.setdefault(thema, []).append(signal)

    def laufen(self):
        if self.offen:
            self.log.warning("MQTT ohne TLS: Das Passwort geht unverschlüsselt durchs Netz.")
        mqtt = self.mqtt
        # clean_session=False: Der Broker hebt Nachrichten (QoS 1) auf, während das Gateway neu startet.
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self.kennung, clean_session=False)
        if self.benutzer:
            client.username_pw_set(self.benutzer, self.passwort or None)
        if self.tls:
            client.tls_set_context(self.tls)
        client.reconnect_delay_set(1, 120)
        client.on_connect, client.on_disconnect, client.on_message = self._verbunden, self._getrennt, self._nachricht
        client.connect_async(self.host, self.port, keepalive=30)
        client.loop_start()
        try:
            while not self.halt.wait(LEBENSZEICHEN):
                if client.is_connected():
                    self.liefern(stand=jetzt())
        finally:
            client.disconnect()
            client.loop_stop()

    def _verbunden(self, client, _daten, _flags, grund, _eigenschaften):
        if grund.is_failure:
            self.log.error("Der Broker %s lehnt die Anmeldung ab: %s", self.host, grund)
            return
        self.log.info("Mit dem Broker %s:%s verbunden.", self.host, self.port)
        self.liefern(unterbrochen=True)
        client.subscribe([(thema, 1) for thema in self.themen])

    def _getrennt(self, _client, _daten, _flags, grund, _eigenschaften):
        if not self.halt.is_set():
            self.log.warning("Verbindung zum Broker %s verloren (%s), neuer Versuch läuft.", self.host, grund)

    def _nachricht(self, _client, _daten, nachricht):
        """Eine kaputte Nachricht darf den Empfang nicht beenden: Fehler nur melden."""
        werte = []
        # Zwei Buchungen mit derselben Zeit sind zwei, dieselbe Nachricht noch einmal zugestellt ist eine.
        kennung = hashlib.sha256(bytes(nachricht.payload)).hexdigest()[:16]
        for signal in self.themen.get(nachricht.topic, ()):
            if signal.art == MENGE and nachricht.retain:
                continue  # „Retained“ kommt bei jedem Verbinden wieder: eine alte Buchung, kein neuer Zustand
            try:
                zeit = jetzt()
                # „Retained“ ist der aktuelle Zustand: Er gilt ab jetzt, auch wenn er älter ist.
                if signal.wo["zeit_feld"] and not (nachricht.retain and signal.art == ZUSTAND):
                    zeit = lies_zeit(aus_json(nachricht.payload, signal.wo["zeit_feld"]), self.zone)
                werte.append(self.messwert(signal, zeit, aus_json(nachricht.payload, signal.wo["feld"]), kennung))
            except ValueError as exc:
                self.log.warning("Thema %s: %s", nachricht.topic, exc)
        if any(werte):
            self.liefern([w for w in werte if w])
