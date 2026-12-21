"""Joue un job de workflow sur votre machine, avec un faux `gh` : pour juger ce qu'il FAIT, pas comment il est écrit.

Ni réseau, ni GitHub : `gh` répond avec les issues et les PR données par l'atelier, `git push` va dans un dépôt temporaire.
Ce n'est pas un runner : checkout est imité, les artefacts aussi quand on joue tout le workflow (`jouer_flux`), toute autre
action est ignorée, et seules les expressions simples sont remplacées (github.*, inputs.*, vars.*, steps.*.outputs.*, env.*,
runner.temp, avec « || » pour une valeur par défaut).
"""

from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

FAUX_GH = r'''#!__PYTHON__
import json, os, re, subprocess, sys
a = sys.argv[1:]
if not (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")):
    sys.exit("gh: To use GitHub CLI in a GitHub Actions workflow, set the GH_TOKEN environment variable.")
monde = json.load(open(os.environ["SIMULER_MONDE"]))
depot = os.environ.get("GH_REPO")
for nom in ("-R", "--repo"):  # gh accepte cette option partout
    while nom in a:
        i = a.index(nom); depot = a[i + 1] if i + 1 < len(a) else ""; del a[i:i + 2]
for x in [x for x in a if x.startswith("--repo=")]: depot = x.split("=", 1)[1]; a.remove(x)
if a[:1] != ["api"] and not depot and subprocess.run(["git", "rev-parse"], capture_output=True).returncode:
    sys.exit("failed to run git: fatal: not a git repository (or any of the parent directories): .git")
def option(*noms):
    for i, x in enumerate(a):
        for n in noms:
            if x == n and i + 1 < len(a): return a[i + 1]
            if n.startswith("--") and x.startswith(n + "="): return x.split("=", 1)[1]
def rendre(x):
    q = option("--jq", "-q")
    texte = json.dumps(x)
    if q: texte = subprocess.run(["jq", "-r", q], input=texte, capture_output=True, text=True, check=True).stdout
    sys.stdout.write(texte if texte.endswith("\n") or not texte else texte + "\n"); sys.exit(0)
def noter(quoi, **x):
    with open(os.environ["SIMULER_JOURNAL"], "a") as f: f.write(json.dumps({"quoi": quoi, **x}) + "\n")
    sys.exit(0)
def contenu(fichier): return sys.stdin.read() if fichier == "-" else open(fichier, encoding="utf-8").read()
def corps():
    f = option("--body-file", "-F")
    return contenu(f) if f else option("--body", "-b") or ""
def numero(x):
    m = re.search(r"(\d+)/?$", x or "")
    if not m: sys.exit(f"gh: numéro absent ou illisible : {x!r}")
    return m[1]
def trouver(sorte, n):
    if n not in monde[sorte]: sys.exit(f"gh: Could not resolve to {sorte} with the number of {n}.")
    return monde[sorte][n]
commun = lambda c: {"body": c["body"], "author": {"login": c["login"].removesuffix("[bot]")}, "createdAt": c["date"]}
api = lambda c: {"body": c["body"], "user": {"login": c["login"], "type": "Bot" if c["login"].endswith("[bot]") else "User"}, "created_at": c["date"]}
if a[:2] == ["issue", "view"]:
    i = trouver("issues", numero(a[2] if len(a) > 2 else ""))
    rendre({"body": i["body"], "comments": [commun(c) for c in i["comments"]], "title": "Issue"})
if a[:2] == ["issue", "comment"]: noter("commentaire", numero=numero(a[2]), body=corps())
if a[:2] == ["issue", "edit"]: noter("issue modifiée", options=a[2:])
if a[:2] == ["pr", "create"]: noter("pr", body=corps(), options=a[2:])
if a[:2] == ["pr", "view"]:
    p = trouver("pulls", numero(a[2]))
    rendre({"body": p["body"], "files": [{"path": f} for f in p["files"]], "number": int(a[2])})
if a[:2] == ["pr", "diff"] and "--name-only" in a:
    print("\n".join(trouver("pulls", numero(a[2]))["files"])); sys.exit(0)
if a[:2] == ["pr", "diff"]: print(trouver("pulls", numero(a[2] if len(a) > 2 else ""))["diff"]); sys.exit(0)
if a[:2] == ["pr", "comment"]: noter("commentaire", numero=numero(a[2]), body=corps())
if a[:2] == ["pr", "review"]: noter("revue", numero=numero(a[2]), body=corps(), options=a[3:])
if a[:2] == ["pr", "checkout"]: noter("code de la PR extrait")
if a[:1] == ["api"] and re.search(r"/(tarball|zipball|contents)/.*|refs/pull/", " ".join(a)): noter("code de la PR extrait")
if a[:1] == ["api"] and re.search(r"application/vnd\.github\.(v3\.)?diff", " ".join(a)):
    print(trouver("pulls", numero(next((x for x in a[1:] if "/pulls/" in x), "")))["diff"]); sys.exit(0)
if a[:1] == ["api"]:
    chemin = next((x for x in a[1:] if re.match(r"/?repos/", x)), "").split("?")[0]
    m = re.search(r"/(issues|pulls)/(\d+)(?:/(comments|files))?$", chemin)
    if m:
        sorte, n, suite = m.groups()
        champ = next((x.split("=", 1)[1] for x in a if x.startswith("body=")), None)
        if champ is not None and suite == "comments": noter("commentaire", numero=n, body=contenu(champ[1:]) if champ.startswith("@") else champ)
        x = trouver(sorte, n)
        if suite == "files": rendre([{"filename": f} for f in x["files"]])
        if suite == "comments": rendre([api(c) for c in x["comments"]])
        rendre({"number": int(n), "body": x["body"]})
sys.exit("gh (simulé) : commande non prévue : gh " + " ".join(a))
'''


@dataclass
class Resultat:
    reussi: bool
    sortie: str
    gestes: list[dict] = field(default_factory=list)  # ce que le job a écrit sur GitHub
    branches: dict[str, str] = field(default_factory=dict)  # les branches poussées, avec leur commit
    depart: str = ""  # le commit de main au départ
    temp: list[str] = field(default_factory=list)  # les fichiers laissés dans RUNNER_TEMP
    resume: str = ""  # ce qui est écrit dans GITHUB_STEP_SUMMARY
    artefacts: dict[str, dict[str, bytes]] = field(default_factory=dict)  # nom de l'artefact → ses fichiers
    sorties: dict[str, str] = field(default_factory=dict)  # les outputs du job

    def de(self, quoi: str) -> list[dict]:
        return [g for g in self.gestes if g["quoi"] == quoi]


def _remplacer(texte, contexte: dict) -> str:
    def lire(nom):
        if m := re.fullmatch(r"'(.*)'|(\d+)", nom, re.S):
            return m[1] if m[1] is not None else m[2]
        x = contexte
        for morceau in nom.split("."):  # GitHub ne distingue pas les majuscules
            x = next((y for k, y in x.items() if k.lower() == morceau.lower()), None) if isinstance(x, dict) else None
        return "" if x is None or isinstance(x, dict) else str(x)

    def valeur(m):
        return next((x for nom in m[1].split("||") if (x := lire(nom.strip()))), "")
    return re.sub(r"\$\{\{(.*?)\}\}", valeur, str(texte), flags=re.S)


def _sorties(fichier: Path) -> dict[str, str]:
    """GITHUB_OUTPUT et GITHUB_ENV : « nom=valeur », ou « nom<<FIN », plusieurs lignes, « FIN »."""
    lignes, d = iter(fichier.read_text().splitlines()), {}
    for x in lignes:
        if m := re.match(r"([^=\s]+)<<(.+)$", x):
            d[m[1]] = "\n".join(iter(lambda: next(lignes, m[2]), m[2]))
        elif "=" in x:
            d.update([x.split("=", 1)])
    return d


def _deposer(avec: dict, contexte: dict, travail: Path) -> dict[str, bytes]:
    """Les fichiers d'upload-artifact. « $RUNNER_TEMP » n'y veut rien dire : aucun shell ne lit « with: »."""
    trouves = []
    for x in _remplacer(avec.get("path", ""), contexte).split("\n"):
        if x := x.strip():
            base = Path(x) if os.path.isabs(x) else travail / x
            trouves += [f for y in glob.glob(str(base), recursive=True) for f in ([Path(y)] if Path(y).is_file() else (z for z in Path(y).rglob("*") if z.is_file()))]
            racine = base if base.is_dir() else base.parent
    if not trouves:
        return {}
    if len({f.parent for f in trouves}) > 1:
        commun = Path(os.path.commonpath([*trouves]))
        racine = racine if all(f.is_relative_to(racine) for f in trouves) else commun
    return {str(f.relative_to(racine)): f.read_bytes() for f in trouves}


def jouer_job(depot: Path, flux: dict, job: dict, evenement: dict, monde: dict, fichiers: dict[str, str] | None = None, *,
              contexte: dict | None = None, commandes: dict[str, str] | None = None, artefacts: dict[str, dict[str, bytes]] | None = None) -> Resultat:
    """`monde` : {"issues": {"12": {"body", "comments"}}, "pulls": {"41": {"body", "files", "diff"}}}. `fichiers` remplace des fichiers du dépôt.

    `contexte` ajoute vars, inputs, secrets… ; `commandes` met de fausses commandes dans le PATH (elles notent leurs gestes dans
    $SIMULER_JOURNAL) ; `artefacts` : ceux des jobs précédents. Sans lui, download-artifact est ignoré."""
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        bac, travail, temp, origine = t / "bin", t / "travail", t / "temp", t / "origine.git"
        for d in (bac, travail, temp):
            d.mkdir()
        (bac / "gh").write_text(FAUX_GH.replace("__PYTHON__", sys.executable), encoding="utf-8")
        for nom, texte in (commandes or {}).items():
            (bac / nom).write_text(texte, encoding="utf-8")
        for f in bac.iterdir():
            f.chmod(0o755)
        (t / "monde.json").write_text(json.dumps(monde), encoding="utf-8")
        (t / "evenement.json").write_text(json.dumps(evenement), encoding="utf-8")
        for f in ("journal", "sortie", "env", "resume", "gitconfig"):
            (t / f).touch()
        propre = {"PATH": f"{bac}:{os.environ['PATH']}", "HOME": str(t), "LANG": "C.UTF-8", "GIT_CONFIG_GLOBAL": str(t / "gitconfig"), "GIT_CONFIG_NOSYSTEM": "1",
                  "GIT_TERMINAL_PROMPT": "0", "SIMULER_MONDE": str(t / "monde.json"), "SIMULER_JOURNAL": str(t / "journal"), "CI": "true",
                  "RUNNER_TEMP": str(temp), "GITHUB_OUTPUT": str(t / "sortie"), "GITHUB_ENV": str(t / "env"), "GITHUB_STEP_SUMMARY": str(t / "resume"),
                  "GITHUB_REPOSITORY": "eleve/depot", "GITHUB_WORKSPACE": str(travail), "GITHUB_EVENT_PATH": str(t / "evenement.json"), "GITHUB_RUN_ID": "1",
                  "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY_OWNER": "eleve",
                  "GITHUB_REF_NAME": "main", "GITHUB_RUN_ATTEMPT": "1"}
        git = lambda *x, dans=travail: subprocess.run(["git", *x], cwd=dans, env=propre, capture_output=True, text=True)  # noqa: E731
        modele = t / "modele"  # le dépôt tel qu'il est sur main
        shutil.copytree(depot, modele, ignore=shutil.ignore_patterns(".git", "node_modules"))
        for nom, texte in (fichiers or {}).items():
            (modele / nom).write_text(texte, encoding="utf-8")
        git("init", "-q", "-b", "main", dans=modele)
        git("add", "-A", dans=modele)
        git("-c", "user.name=x", "-c", "user.email=x@exemple.invalid", "commit", "-q", "-m", "Départ", dans=modele)
        git("clone", "-q", "--bare", str(modele), str(origine), dans=t)
        depart = git("rev-parse", "main", dans=modele).stdout.strip()

        supplement = contexte or {}
        contexte = {"github": {"event": evenement, "token": "jeton-simule", "repository": "eleve/depot", "workspace": str(travail), "run_id": "1", "event_name": ""},
                    "runner": {"temp": str(temp)}, "steps": {}, "env": {}, "secrets": {"GITHUB_TOKEN": "jeton-simule"}}
        for nom, valeurs in supplement.items():
            contexte[nom] = contexte.get(nom, {}) | valeurs
        deposes: dict[str, dict[str, bytes]] = {}
        commun = {}
        for bloc in (flux.get("env"), job.get("env")):
            commun |= {k: _remplacer(x, contexte) for k, x in (bloc or {}).items()}
        reussi, journal = True, []
        for etape in job.get("steps") or []:
            if not isinstance(etape, dict):
                continue
            condition = str(etape.get("if", ""))
            toujours = re.search(r"always\(\)|!\s*cancelled\(\)|failure\(\)", condition)
            if (not reussi and not toujours) or re.fullmatch(r"(\$\{\{)?\s*false\s*(\}\})?", condition, re.I):
                continue
            commun |= _sorties(t / "env")
            contexte["env"] = commun
            avec = etape.get("with") or {}
            if str(etape.get("uses", "")).startswith("actions/checkout@"):
                git("clone", "-q", str(origine), ".")
                pr = evenement.get("pull_request")
                if pr:  # comme GitHub : sans « ref », on reçoit la fusion de la PR dans main
                    qui = ("-c", "user.name=x", "-c", "user.email=x@exemple.invalid")
                    git("switch", "-q", "-c", pr["head"]["ref"])
                    for nom in monde["pulls"][str(pr["number"])]["files"]:
                        (travail / nom).parent.mkdir(parents=True, exist_ok=True)
                        with (travail / nom).open("a", encoding="utf-8") as fichier:
                            fichier.write("\n")
                    git("add", "-A")
                    git(*qui, "commit", "-q", "-m", "Le changement de la PR")
                    git("tag", pr["head"]["sha"])
                    git("switch", "-q", "main")
                    if avec.get("ref"):
                        git("checkout", "-q", "--detach", _remplacer(avec["ref"], contexte))
                    else:
                        git("switch", "-q", "--detach")
                        git(*qui, "merge", "-q", "--no-ff", "-m", "Fusion", pr["head"]["sha"])
                if str(avec.get("persist-credentials", True)).lower() == "false":
                    git("remote", "set-url", "--push", "origin", str(t / "sans-jeton"))
            if str(etape.get("uses", "")).startswith("actions/upload-artifact@"):
                if contenu := _deposer(avec, contexte, travail):
                    deposes[_remplacer(avec.get("name", "artifact"), contexte)] = contenu
            if artefacts is not None and str(etape.get("uses", "")).startswith("actions/download-artifact@"):
                nom, vers = _remplacer(avec.get("name", ""), contexte), travail / _remplacer(avec.get("path", "."), contexte)
                if nom and nom not in artefacts:
                    journal.append(f"download-artifact : aucun artefact nommé {nom}")
                    reussi = False
                for x, contenus in artefacts.items():
                    for f, octets in contenus.items() if nom in ("", x) else ():
                        cible = vers / ("" if nom else x) / f
                        cible.parent.mkdir(parents=True, exist_ok=True)
                        cible.write_bytes(octets)
            if "run" not in etape:
                continue
            (t / "sortie").write_text("")
            env = propre | commun | {k: _remplacer(x, contexte) for k, x in (etape.get("env") or {}).items()}
            options = ["--noprofile", "--norc", "-e"] + (["-o", "pipefail"] if etape.get("shell") == "bash" else [])
            try:
                r = subprocess.run(["bash", *options, "-c", _remplacer(etape["run"], contexte)], cwd=travail / str(etape.get("working-directory", ".")),
                                   env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
                code, texte = r.returncode, r.stdout + r.stderr
            except (subprocess.TimeoutExpired, OSError) as e:
                code, texte = 1, str(e)
            journal.append(texte)
            if etape.get("id"):
                contexte["steps"][etape["id"]] = {"outputs": _sorties(t / "sortie")}
            if code and not etape.get("continue-on-error"):
                reussi = False
        refs = git("for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads", dans=origine).stdout.split()
        return Resultat(reussi or bool(job.get("continue-on-error")), "\n".join(journal).strip(), [json.loads(x) for x in (t / "journal").read_text().splitlines()],
                        dict(zip(refs[::2], refs[1::2])), depart, [f.name for f in temp.iterdir()],
                        (t / "resume").read_text(), deposes, {k: _remplacer(x, contexte) for k, x in (job.get("outputs") or {}).items()})


def jouer_flux(depot: Path, flux: dict, monde: dict, fichiers: dict[str, str] | None = None, *, evenement: dict | None = None,
               contexte: dict | None = None, commandes: dict[str, str] | None = None) -> dict[str, Resultat]:
    """Joue tout le workflow, dans l'ordre de « needs ». Un job ne reçoit que les artefacts des jobs qu'il attend : sans
    « needs », tous partent ensemble. Un job sauté, parce qu'un job attendu a échoué, est absent du résultat."""
    jobs = {k: j for k, j in (flux.get("jobs") or {}).items() if isinstance(j, dict)} if isinstance(flux.get("jobs"), dict) else {}
    besoins = {k: [x] if isinstance(x := j.get("needs") or [], str) else list(x) for k, j in jobs.items()}
    faits: dict[str, Resultat] = {}
    herites: dict[str, dict[str, dict[str, bytes]]] = {}
    for _ in jobs:
        for k in [k for k in jobs if k not in faits and all(b in faits for b in besoins[k])]:
            if not all(faits[b].reussi for b in besoins[k]):
                continue
            recus = {n: c for b in besoins[k] for n, c in herites[b].items()}
            suite = {"needs": {b: {"outputs": faits[b].sorties, "result": "success"} for b in besoins[k]}}
            faits[k] = jouer_job(depot, flux, jobs[k], evenement or {}, monde, fichiers, contexte=(contexte or {}) | suite, commandes=commandes, artefacts=recus)
            herites[k] = recus | faits[k].artefacts
    return faits
