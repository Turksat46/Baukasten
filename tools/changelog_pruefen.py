"""Prüft in Pull Requests, ob zu Änderungen am Code ein CHANGELOG-Eintrag gehört.

Ändert ein Pull Request Dateien unter builder/, config/ oder k8s/, muss auch CHANGELOG.md
geändert sein – es sei denn, der Pull Request trägt das Label „keine-doku“ (z. B. reine
Refaktorierung, Tests, Dependabot). Läuft in der CI nur bei Pull Requests.

    python tools/changelog_pruefen.py <basis-commit>
"""
import json
import os
import subprocess
import sys

CODE = ("builder/", "config/", "k8s/", "Dockerfile")
SKIP_LABELS = {"keine-doku", "dependencies"}


def changed_files(base):
    out = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"],
                         capture_output=True, text=True, check=True).stdout
    return [line for line in out.splitlines() if line]


def labels():
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as handle:
        event = json.load(handle)
    return {label["name"] for label in (event.get("pull_request") or {}).get("labels", [])}


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    if labels() & SKIP_LABELS:
        print("Label „keine-doku“ gesetzt: kein CHANGELOG-Eintrag nötig.")
        return 0
    files = changed_files(argv[1])
    code = [f for f in files if f.startswith(CODE) and "/tests/" not in f]
    if code and "CHANGELOG.md" not in files:
        print("Code geändert, aber kein Eintrag in CHANGELOG.md:")
        for f in code[:10]:
            print("  " + f)
        print("Bitte unter „Unveröffentlicht“ ergänzen oder das Label „keine-doku“ setzen.")
        return 1
    print("CHANGELOG passt.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
