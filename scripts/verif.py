"""Le vérificateur d'un atelier, sans IA.

    make verifier A=garde-fous          tous les exercices : vos fichiers, puis GitHub
    make verifier A=garde-fous E=2      un seul exercice

Un atelier déclare ses contrôles dans `verifier.py` :

    from verif import exercice

    @exercice(1, "Suivre un run")
    def fichiers(v):                       # lit seulement vos fichiers, hors ligne
        v.ok("la CI lance les tests", "npm test" in v.texte(".github/workflows/ci.yml"), "Relisez l'étape 2.")

    @exercice(1, "Suivre un run", github=True)
    def en_ligne(v):                       # lit votre dépôt sur GitHub, n'y écrit jamais
        v.ok("une PR est ouverte", v.api("pulls"), "gh pr create")
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import yaml

from catalogue import Atelier


class Verification:
    def __init__(self, dossier: Path, depot: str | None = None, login: str = "") -> None:
        self.dossier, self.depot, self.login = dossier, depot, login
        self.resultats: list[tuple[bool, str, str]] = []

    def ok(self, quoi: str, condition, piste: str = "") -> bool:
        self.resultats.append((bool(condition), quoi, piste))
        return bool(condition)

    # --- vos fichiers ---
    def texte(self, chemin: str) -> str:
        f = self.dossier / chemin
        return f.read_text(encoding="utf-8") if f.is_file() else ""

    def yaml(self, chemin: str) -> dict:
        """Un workflow, avec ses déclencheurs sous la clé "on" (YAML 1.1 la lit comme « vrai »)."""
        try:
            d = yaml.safe_load(self.texte(chemin)) or {}
        except yaml.YAMLError as e:
            self.ok(f"{chemin} est un YAML valide", False, str(e).replace("\n", " ")[:160])
            return {}
        if isinstance(d, dict) and True in d:
            d["on"] = d.pop(True)
        return d if isinstance(d, dict) else {}

    # --- votre dépôt sur GitHub, en lecture ---
    def api(self, chemin: str, depot: str | None = None):
        """GET sur l'API ; None si GitHub répond une erreur (absent, refusé)."""
        separateur = "/" if chemin else ""
        r = _gh("api", f"repos/{depot or self.depot}{separateur}{chemin}")
        return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None

    def sur_main(self, chemin: str, ref: str = "main") -> bool:
        """Le fichier local est-il, à l'identique, sur la branche main de GitHub (ou à un autre commit) ?"""
        r = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw", f"repos/{self.depot}/contents/{chemin}?ref={ref}"], capture_output=True)
        f = self.dossier / chemin
        return r.returncode == 0 and f.is_file() and f.read_bytes() == r.stdout

    def runs(self, workflow: str, **filtres: str) -> list[dict]:
        """Les runs d'un fichier de workflow, du plus récent au plus ancien."""
        q = "&".join(["per_page=50"] + [f"{k}={x}" for k, x in filtres.items()])
        return (self.api(f"actions/workflows/{workflow}/runs?{q}") or {}).get("workflow_runs", [])

    def jobs(self, run: dict) -> dict[str, dict]:
        return {j["name"]: j for j in (self.api(f"actions/runs/{run['id']}/jobs?per_page=100") or {}).get("jobs", [])}

    def artefacts(self, run: dict) -> list[str]:
        return [x["name"] for x in (self.api(f"actions/runs/{run['id']}/artifacts") or {}).get("artifacts", [])]

    def contenu_artefact(self, run: dict, nom: str, fichier: str) -> str:
        import io
        import zipfile

        tous = (self.api(f"actions/runs/{run['id']}/artifacts") or {}).get("artifacts", [])
        trouve = next((x for x in tous if x["name"] == nom and not x["expired"]), None)
        if not trouve:
            return ""
        r = subprocess.run(["gh", "api", f"repos/{self.depot}/actions/artifacts/{trouve['id']}/zip"], capture_output=True)
        try:
            return zipfile.ZipFile(io.BytesIO(r.stdout)).read(fichier).decode("utf-8")
        except (KeyError, zipfile.BadZipFile):
            return ""


def _gh(*arguments: str) -> subprocess.CompletedProcess:
    """Un appel à gh, rejoué deux fois si le réseau a coupé : une coupure ne doit pas passer pour un contrôle rouge."""
    for essai in range(3):
        r = subprocess.run(["gh", *arguments], capture_output=True, text=True)
        if r.returncode == 0 or re.search(r"HTTP 4\d\d", r.stderr) or essai == 2:
            return r
        time.sleep(float(os.environ.get("FORMATION_ATTENTE", "2")))  # la variable sert aux tests
    return r


_REGISTRE: list[tuple[int, str, bool, object]] = []
_VERROU = threading.Lock()


def exercice(numero: int, titre: str, github: bool = False):
    def decorer(f):
        _REGISTRE.append((numero, titre, github, f))
        return f
    return decorer


def controles(a: Atelier) -> list[tuple[int, str, bool, object]]:
    with _VERROU:  # le registre est commun : deux chargements en même temps (tests en parallèle) se mélangeraient
        _REGISTRE.clear()
        spec = importlib.util.spec_from_file_location(f"verifier_{a.identifiant.replace('-', '_')}", a.dossier / "verifier.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return list(_REGISTRE)


def jouer(a: Atelier, dossier: Path, depot: str | None, login: str = "", seulement: int | tuple[int, ...] | None = None,
          silencieux: bool = False) -> dict[int, list[tuple[bool, str, str]]]:
    """Rend, par exercice, la liste (réussi, quoi, piste). Sans dépôt : seulement les contrôles de fichiers."""
    bilan: dict[int, list[tuple[bool, str, str]]] = {}
    titres: dict[int, str] = {}
    for numero, titre, en_ligne, f in controles(a):
        voulu = seulement is None or numero in (seulement if isinstance(seulement, tuple) else (seulement,))
        if not voulu or (en_ligne and depot is None):
            continue
        v = Verification(dossier, depot, login)
        f(v)
        titres[numero] = titre
        bilan.setdefault(numero, []).extend(v.resultats)
    if not silencieux:
        # Les pistes ne s'affichent que pour le premier exercice qui a du rouge : celles des suivants donneraient leur solution d'avance.
        en_cours = next((n for n in sorted(bilan) if any(not r for r, _, _ in bilan[n])), None)
        for numero in sorted(bilan):
            print(f"\nExercice {numero} — {titres[numero]}")
            for reussi, quoi, piste in bilan[numero]:
                print(f"  {'✓' if reussi else '✗'} {quoi}")
                if not reussi and piste and numero == en_cours:
                    print(f"      piste : {piste}")
            if numero != en_cours and any(not r for r, _, _ in bilan[numero]):
                print(f"      (les pistes de cet exercice s'afficheront quand l'exercice {en_cours} sera vert)")
    return bilan


def verifier(a: Atelier, seulement: int | None = None) -> int:
    from depot import compte, depot_de, existe

    if not a.travail.exists():
        print(f"Rien à vérifier : commencez par make creer A={a.identifiant}", file=sys.stderr)
        return 1
    moi = compte()
    login = moi["login"]
    depot = depot_de(a, moi)
    if not existe(depot):
        print(f"Le dépôt {depot} est introuvable : make creer A={a.identifiant}", file=sys.stderr)
        return 1
    sale = subprocess.run(["git", "status", "--porcelain"], cwd=a.travail, capture_output=True, text=True).stdout.strip()
    if sale:
        print("Attention : des modifications ne sont pas encore commitées, GitHub ne les voit pas.")
    if subprocess.run(["git", "log", "--oneline", "HEAD", "--not", "--remotes"], cwd=a.travail, capture_output=True, text=True).stdout.strip():
        print("Attention : des commits ne sont pas encore poussés, GitHub ne les voit pas.")
    import copilot_refus
    copilot_refus.afficher(copilot_refus.avant_atelier(a.dossier, depot))
    bilan = jouer(a, a.travail, depot, login, seulement)
    rates = sum(not r for liste in bilan.values() for r, _, _ in liste)
    total = sum(len(liste) for liste in bilan.values())
    print(f"\n{total - rates} contrôles réussis sur {total}.")
    if rates:  # un run rouge peut venir d'un refus de Copilot, pas du travail de l'élève
        copilot_refus.afficher(copilot_refus.refus_recents(a.dossier, depot))
    return 1 if rates or not total else 0
