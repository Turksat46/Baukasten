# 0021: KI-Modelle über eine OpenAI-kompatible Schnittstelle, je App mit verschlüsseltem Schlüssel

Status: angenommen · Datum: 2026-12-12 (aufgeschrieben 2026-12-23 aus Code, CHANGELOG und Commits)

## Kontext

Der Baustein „KI-Chat“ (#84) braucht ein Sprachmodell, das der Baukasten selbst aufruft. Zuerst ließen sich
Modelle nur vom Betrieb als Verbindung unter `/admin/` einrichten. Seit #87 richten Verwalter einer App sie
selbst im Designer ein. Welche Daten an ein Modell gehen dürfen, entscheidet weiter der Betrieb.

## Entscheidung

- **Eine Schnittstelle, kein fest verdrahteter Anbieter:** Der Baukasten ruft `/chat/completions` im
  OpenAI-Format auf (`builder/anbindung/ki.py`). Damit gehen LiteLLM, eine Model Farm, vLLM oder Ollama.
- **Zwei Wege:** je App in der Karte „KI-Modelle“ (`AppKiZugang`) oder als Verbindung der Art „KI-Modell“
  für mehrere Apps. Die Modelle der App haben Vorrang.
- **Der Betrieb gibt den Rahmen vor:** Anbieter, Adresse und höchste Schutzklasse kommen aus `KI_LITELLM_*` und
  `KI_MODELFARM_*`. Eine eigene Adresse je App geht nur, wenn ihr Host in `HTTP_ALLOWED_HOSTS` steht.
- **Der Schlüssel der App liegt verschlüsselt in der Datenbank** (`builder/anbindung/geheim.py`, Fernet, abgeleitet
  aus `KI_SCHLUESSEL_KEY`, sonst `SECRET_KEY`). Ein Hash wie bei API-Schlüsseln reicht nicht, der Server muss den
  Klartext senden. Er geht nie zurück an den Browser und steht nicht in Versionen, Export oder Kopien.
- **„Modelle laden“** ruft nur die gespeicherte Adresse der App oder die des Betriebs auf, nie eine aus der Anfrage.
- **Der Baustein nennt die Schutzklasse seiner Daten;** Modelle mit niedrigerer Grenze lehnt er ab.
- **Keine Gespräche auf dem Server:** Der Verlauf bleibt im Browser. Dauerhaft gespeichert werden nur Summen je App
  (Anfragen, Tokens) für die Kosten, nie je Person.

## Folgen

- Wer `KI_SCHLUESSEL_KEY` ändert (oder ohne ihn `SECRET_KEY`), macht die gespeicherten Schlüssel unlesbar. Die Oberfläche
  bittet dann, sie neu einzugeben.
- Wer Datenbank und diesen Schlüssel hat, kann die KI-Schlüssel lesen. Beides getrennt sichern.
- Die Angabe am Baustein und die Einstufung der App sind zwei Werte; siehe offene Frage 7 in
  [RECHTE_UND_SCHUTZKLASSEN.md](../RECHTE_UND_SCHUTZKLASSEN.md#6-offene-fragen).
- Antworten dauern länger als andere Anfragen: `KI_TIMEOUT` muss unter `GUNICORN_TIMEOUT` liegen.
