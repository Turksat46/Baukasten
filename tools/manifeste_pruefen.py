"""Prüft die Kubernetes-Manifeste in k8s/ gegen den Pod Security Standard „restricted“.

Cluster, die „restricted“ erzwingen, lehnen Pods ohne diese Angaben ab. Geprüft wird jeder
Container in Deployments und Jobs (die lokale PostgreSQL unter k8s/lokal/ ist ausgenommen,
das offizielle Image startet als root):

- runAsNonRoot, seccompProfile RuntimeDefault (Pod oder Container)
- allowPrivilegeEscalation: false, capabilities.drop: [ALL]
- readOnlyRootFilesystem: true (beschreibbar nur über emptyDir-Volumes)
- Ressourcen-Anforderungen gesetzt

Aufruf (in CI und lokal): python tools/manifeste_pruefen.py
"""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FILES = sorted((ROOT / "k8s").glob("*.yaml"))
EXEMPT = {"baukasten-db"}


def _check(doc, path):
    kind = doc.get("kind")
    if kind not in ("Deployment", "Job", "StatefulSet", "DaemonSet", "CronJob"):
        return []
    name = doc["metadata"]["name"]
    if name in EXEMPT:
        return []
    spec = doc["spec"]
    if kind == "CronJob":
        spec = spec["jobTemplate"]["spec"]
    pod = spec["template"]["spec"]
    pod_sc = pod.get("securityContext") or {}
    problems = []
    where = f"{path.name}: {kind} {name}"
    for container in pod.get("containers", []) + pod.get("initContainers", []):
        sc = container.get("securityContext") or {}
        c = f"{where}, Container {container['name']}"
        if not (sc.get("runAsNonRoot") or pod_sc.get("runAsNonRoot")):
            problems.append(f"{c}: runAsNonRoot fehlt")
        seccomp = (sc.get("seccompProfile") or pod_sc.get("seccompProfile") or {}).get("type")
        if seccomp not in ("RuntimeDefault", "Localhost"):
            problems.append(f"{c}: seccompProfile RuntimeDefault fehlt")
        if sc.get("allowPrivilegeEscalation") is not False:
            problems.append(f"{c}: allowPrivilegeEscalation: false fehlt")
        if "ALL" not in ((sc.get("capabilities") or {}).get("drop") or []):
            problems.append(f"{c}: capabilities.drop [ALL] fehlt")
        if sc.get("readOnlyRootFilesystem") is not True:
            problems.append(f"{c}: readOnlyRootFilesystem: true fehlt")
        if not (container.get("resources") or {}).get("requests"):
            problems.append(f"{c}: resources.requests fehlen")
    return problems


def main():
    problems = []
    for path in FILES:
        for doc in yaml.safe_load_all(path.read_text(encoding="utf-8")):
            if doc:
                problems += _check(doc, path)
    for problem in problems:
        print(problem)
    if problems:
        return 1
    print(f"{len(FILES)} Manifeste erfüllen den Pod Security Standard „restricted“.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
