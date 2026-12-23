"""OPC UA: abonniert Knoten einer Steuerung oder eines Servers. Braucht asyncua (Extra „opcua“).

Nur lesend: Dieser Adapter abonniert Werte und ruft nirgends Schreib- oder Methodenaufrufe auf (ein
Test prüft das). Zusätzlich gehört auf der Gegenseite ein Benutzer ohne Schreibrecht eingerichtet."""
import asyncio

from ..puffer import Messwert
from ..verdichten import MENGE, ZUSTAND
from . import Quelle, als_utc, jetzt, paket_fehlt

LEBENSZEICHEN = 10
SERVERZUSTAND = "i=2259"  # Server_ServerStatus_State, gibt es auf jedem OPC-UA-Server


class OpcUaQuelle(Quelle):
    signal_felder = {"node": True}

    def einstellen(self, a):
        try:
            import asyncua
        except ImportError:
            raise paket_fehlt("asyncua", "opcua", "opcua") from None
        self.asyncua = asyncua
        self.url = a.text("url", pflicht=True)
        if not self.url.startswith("opc.tcp://") or "@" in self.url:
            raise a.fehler("„url“ muss mit opc.tcp:// beginnen und darf keine Zugangsdaten enthalten "
                           "(benutzer und passwort_env nehmen).")
        for signal in self.signale:
            try:
                asyncua.ua.NodeId.from_string(signal.wo["node"])
            except asyncua.ua.UaError:
                raise a.fehler(f"node „{signal.wo['node']}“ ist keine Knoten-Adresse (z. B. \"ns=2;s=Linie4.Zaehler\").") from None
        self.benutzer, self.passwort = a.text("benutzer"), a.geheimnis("passwort")
        # z. B. "Basic256Sha256,SignAndEncrypt,gateway.der,gateway.pem,server.der"
        self.sicherheit = a.text("sicherheit")
        self.abtastung = a.zahl("abtastung_ms", 1000, 100, 60_000)

    def laufen(self):
        asyncio.run(self._laufen())

    async def _laufen(self):
        client = self.asyncua.Client(self.url, timeout=10)
        if self.benutzer:
            client.set_user(self.benutzer)
            client.set_password(self.passwort)
        if self.sicherheit:
            await client.set_security_string(self.sicherheit)
        elif self.passwort:
            self.log.warning("OPC UA ohne „sicherheit“: Die Verbindung ist nicht verschlüsselt.")
        async with client:
            self.log.info("Mit %s verbunden.", self.url)
            self.liefern(unterbrochen=True)
            self.knoten, self.gesehen, self.abgelaufen = {}, set(), None
            abo = await client.create_subscription(self.abtastung, self)
            for signal in self.signale:
                try:
                    knoten = client.get_node(self.asyncua.ua.NodeId.from_string(signal.wo["node"]))
                    self.knoten[knoten.nodeid] = signal
                    await abo.subscribe_data_change(knoten, sampling_interval=float(self.abtastung))
                except self.asyncua.ua.UaError as exc:
                    self.log.error("%s: Knoten %s lässt sich nicht abonnieren: %s", signal.name, signal.wo["node"], exc)
            lebt = client.get_node(self.asyncua.ua.NodeId.from_string(SERVERZUSTAND))
            while not self.halt.is_set():
                # Wirft, wenn die Verbindung weg ist; das Gateway startet die Quelle dann neu.
                await lebt.read_value()
                if self.abgelaufen:
                    raise ConnectionError(f"Der Server hat das Abonnement beendet: {self.abgelaufen}")
                self.liefern(stand=jetzt())
                for _ in range(LEBENSZEICHEN):
                    if self.halt.is_set():
                        break
                    await asyncio.sleep(1)

    def status_change_notification(self, zustand):
        self.abgelaufen = zustand

    def datachange_notification(self, knoten, wert, daten):
        """Aufruf von asyncua bei jeder Änderung und einmal direkt nach dem Abonnieren."""
        signal = self.knoten.get(knoten.nodeid)
        if signal is None:
            return
        angabe = daten.monitored_item.Value
        zeit = als_utc(angabe.SourceTimestamp) if angabe.SourceTimestamp else jetzt()
        erster = signal.name not in self.gesehen
        self.gesehen.add(signal.name)
        if erster and signal.art == ZUSTAND:
            zeit = jetzt()  # der erste Wert ist der aktuelle Zustand: gilt ab jetzt, auch wenn er älter ist
        if erster and signal.art == MENGE and not angabe.SourceTimestamp:
            return  # nach jedem Verbinden kommt die letzte Buchung noch einmal; ohne Zeit zählte sie doppelt
        if angabe.StatusCode is not None and not angabe.StatusCode.is_good():
            if signal.art != ZUSTAND:
                return  # schlechte Qualität: kein Zählerstand
            messwert = Messwert(signal.name, zeit, None)
        else:
            messwert = self.messwert(signal, zeit, wert)
        if messwert:
            self.liefern([messwert])
