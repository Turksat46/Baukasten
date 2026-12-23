"""Protokoll auf der Standardausgabe (systemd, Docker und Kubernetes sammeln es ein), ohne Geheimnisse."""
import logging
import sys

from .konfig import GEHEIMNISSE


class OhneGeheimnisse(logging.Formatter):
    """Ersetzt bekannte Geheimnisse in der fertigen Zeile, also auch in Fehlertexten und Tracebacks."""

    def format(self, record):
        text = super().format(record)
        for geheimnis in sorted(GEHEIMNISSE, key=len, reverse=True):
            text = text.replace(geheimnis, "***")
        return text


def einrichten(stufe="INFO"):
    ausgabe = logging.StreamHandler(sys.stdout)
    ausgabe.setFormatter(OhneGeheimnisse("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    wurzel = logging.getLogger()
    wurzel.handlers[:] = [ausgabe]
    wurzel.setLevel(stufe)
    for laut in ("asyncua", "paho"):  # melden sonst jeden Lebenstakt
        logging.getLogger(laut).setLevel(max(logging.WARNING, wurzel.level))
