#!/usr/bin/env python3
"""Le pas à pas d'un atelier : chaque geste d'un exercice, pour l'élève qui le demande et pour le robot qui le joue.

    make pas-a-pas                    les gestes de l'exercice en cours
    make jouer-pas-a-pas A=…          (contributeur) joue tous les gestes sur GitHub, après make creer

Un atelier le déclare dans `pas-a-pas.toml` ; `ateliers/_modele/pas-a-pas.toml` montre chaque champ.
Un geste est une commande, un changement de fichier, une attente ou une chose à lire. Le texte montré
à l'élève et ce que le robot exécute viennent du même champ : un pas à pas que le robot ne sait pas
mener au vert est faux.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from catalogue import RACINE, Atelier, atelier, lire_toml

FICHIER = "pas-a-pas.toml"
JOKER = re.compile(r"<[^<>\n]+>")
CLES = {"dire", "pourquoi", "voir", "terminal", "commande", "ou", "attendu", "echec", "attendre",
        "fichier", "apres", "ajouter", "remplacer", "par", "ecrire"}
# Dans une commande, ces formes changent un fichier sans que le robot hors ligne le voie.
CHANGE_UN_FICHIER = re.compile(r"sed\s+-i|(?<![0-9&|>-])>{1,2}(?![&>])|\btee\b|git\s+(checkout\s+.*--|restore)|make\s+.*corrige")
TEXTE = (10, 240)


class Inapplicable(ValueError):
    pass


def existe(a: Atelier) -> bool:
    return (a.dossier / FICHIER).is_file()


def exercices(a: Atelier) -> list[dict]:
    return lire_toml(a.dossier / FICHIER).get("exercices", []) if existe(a) else []


def genre(g: dict) -> str:
    return next((x for x in ("fichier", "commande", "attendre") if x in g), "lire")


def resoudre(x, valeurs: dict[str, str]):
    """Remplace __LOGIN__, __DEPOT__… dans tous les textes d'un geste."""
    if isinstance(x, str):
        for cle, valeur in valeurs.items():
            x = x.replace(cle, valeur)
        return x
    if isinstance(x, dict):
        return {k: resoudre(v, valeurs) for k, v in x.items()}
    return x


# ---------- Changer un fichier ----------
def appliquer(g: dict, dossier: Path) -> None:
    """Fait le changement d'un geste « fichier ». Lève Inapplicable si le fichier n'est pas dans l'état attendu."""
    f = dossier / g["fichier"]
    texte = f.read_text(encoding="utf-8") if f.is_file() else None
    if "ecrire" in g:
        nouveau = g["ecrire"]
    elif texte is None:
        raise Inapplicable(f"{g['fichier']} n'existe pas")
    elif "remplacer" in g:
        n = texte.count(g["remplacer"])
        if n != 1:
            raise Inapplicable(f"{g['fichier']} : le texte à remplacer s'y trouve {n} fois, il en faut une")
        nouveau = texte.replace(g["remplacer"], g["par"])
    else:
        ajout = g["ajouter"] if g["ajouter"].endswith("\n") else g["ajouter"] + "\n"
        if "apres" in g:
            lignes = texte.split("\n")
            places = [i for i, ligne in enumerate(lignes) if ligne == g["apres"]]
            if len(places) != 1:
                raise Inapplicable(f"{g['fichier']} : la ligne repère « {g['apres']} » s'y trouve {len(places)} fois, il en faut une")
            nouveau = "\n".join(lignes[:places[0] + 1]) + "\n" + ajout + "\n".join(lignes[places[0] + 1:])
        else:
            nouveau = texte + ("" if texte.endswith("\n") else "\n") + ajout
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(nouveau, encoding="utf-8")


# ---------- Ce que l'élève lit ----------
def _bloc(titre: str, texte: str) -> list[str]:
    return [f"     ── {titre} ──", *texte.rstrip("\n").split("\n")]


def afficher(a: Atelier, numero: int, valeurs: dict[str, str] | None = None) -> str:
    """Le pas à pas d'un exercice, pour un terminal. Le code est à la marge : il se copie tel quel."""
    ex = next((x for x in exercices(a) if x["numero"] == numero), None)
    if ex is None:
        return ""
    ex = resoudre(ex, valeurs or {})
    lignes = [f"Exercice {numero}, pas à pas. À la fin : {ex['but']}", "",
              f"Les commandes se tapent dans le terminal Dépôt (travail/{a.identifiant}), sauf mention contraire.",
              "Le code se copie tel quel, espaces de début de ligne compris."]
    for i, g in enumerate(ex["gestes"], 1):
        lignes += ["", f"{i:>2}. {g['dire']}"]
        if "pourquoi" in g:
            lignes.append(f"    Pourquoi ? {g['pourquoi']}")
        quoi = genre(g)
        if quoi == "commande":
            ou = "     ── terminal Formation ──" if g.get("terminal") == "formation" else "     ──"
            lignes += [ou, *g["commande"].rstrip("\n").split("\n"), "     ──"]
            if g.get("echec"):
                lignes.append("    La commande finit en erreur : c'est attendu.")
        elif quoi == "attendre":
            lignes += ["     ──", "gh run watch", "     ──",
                       f"    Choisissez le run de {g['attendre']} en haut de la liste : la commande rend la main quand il est fini.",
                       "    Si elle ne trouve aucun run en cours, il est déjà fini."]
        elif quoi == "fichier":
            if "ecrire" in g:
                lignes += _bloc(f"{g['fichier']} : le fichier entier", g["ecrire"])
            elif "remplacer" in g:
                lignes += _bloc(f"{g['fichier']} : remplacez", g["remplacer"]) + _bloc("par", g["par"])
            elif "apres" in g:
                lignes += _bloc(f"{g['fichier']} : après cette ligne", g["apres"]) + _bloc("ajoutez", g["ajouter"])
            else:
                lignes += _bloc(f"{g['fichier']} : ajoutez à la fin", g["ajouter"])
            lignes.append("     ──")
        if "voir" in g:
            lignes.append(f"    À voir : {g['voir']}")
    return "\n".join(lignes)


# ---------- Ce que le contributeur doit respecter ----------
def defauts(a: Atelier) -> list[str]:
    from verif import controles

    d: list[str] = []
    try:
        liste = exercices(a)
    except Exception as e:  # noqa: BLE001 — un TOML illisible est un défaut, pas un plantage
        return [f"{FICHIER} illisible : {e}"]
    attendus = sorted({n for n, *_ in controles(a)})
    if [x.get("numero") for x in liste] != attendus:
        d.append(f"les exercices doivent être {attendus}, dans l'ordre ; ici {[x.get('numero') for x in liste]}")
    flux = {f.name for dossier in ("depart", "corrige/fichiers") for f in (a.dossier / dossier / ".github" / "workflows").glob("*.yml")}
    for ex in liste:
        ou = f"exercice {ex.get('numero')}"
        but = ex.get("but", "")
        if not TEXTE[0] <= len(but) <= TEXTE[1]:
            d.append(f"{ou} : « but » fait {len(but)} caractères, il en faut {TEXTE[0]} à {TEXTE[1]}")
        if not ex.get("gestes"):
            d.append(f"{ou} : aucun geste")
        for i, g in enumerate(ex.get("gestes", []), 1):
            ici = f"{ou}, geste {i}"
            d += [f"{ici} : champ inconnu « {k} »" for k in g if k not in CLES]
            dire = g.get("dire", "")
            if not TEXTE[0] <= len(dire) <= TEXTE[1]:
                d.append(f"{ici} : « dire » fait {len(dire)} caractères, il en faut {TEXTE[0]} à {TEXTE[1]}")
            d += [f"{ici} : « {k} » dépasse {TEXTE[1]} caractères" for k in ("pourquoi", "voir") if len(g.get(k, "")) > TEXTE[1]]
            sortes = [x for x in ("fichier", "commande", "attendre") if x in g]
            if len(sortes) > 1:
                d.append(f"{ici} : un seul geste à la fois, pas {' et '.join(sortes)}")
            quoi = genre(g)
            if quoi == "fichier":
                formes = [x for x in ("ecrire", "remplacer", "ajouter") if x in g]
                if len(formes) != 1:
                    d.append(f"{ici} : il faut une seule forme parmi ecrire, remplacer et ajouter")
                if ("remplacer" in g) != ("par" in g):
                    d.append(f"{ici} : « remplacer » va avec « par »")
                if "apres" in g and "ajouter" not in g:
                    d.append(f"{ici} : « apres » va avec « ajouter »")
                if not g.get("pourquoi"):
                    d.append(f"{ici} : un changement de fichier s'explique, il manque « pourquoi »")
            elif quoi == "commande":
                if not (g.get("pourquoi") or g.get("voir")):
                    d.append(f"{ici} : une commande dit pourquoi on la tape ou ce qu'on doit voir")
                if g.get("terminal", "depot") not in ("depot", "formation"):
                    d.append(f"{ici} : terminal « {g['terminal']} » inconnu")
                if g.get("terminal", "depot") == "depot" and CHANGE_UN_FICHIER.search(JOKER.sub("x", g["commande"])):
                    d.append(f"{ici} : la commande change un fichier ; écrivez un geste « fichier », que le robot sait rejouer")
                jokers, donnes = set(JOKER.findall(g["commande"])), set(g.get("ou", {}))
                d += [f"{ici} : {j} n'a pas de commande dans « ou »" for j in sorted(jokers - donnes)]
                d += [f"{ici} : « ou » donne {j}, absent de la commande" for j in sorted(donnes - jokers)]
                if "attendu" in g:
                    try:
                        re.compile(g["attendu"])
                    except re.error as e:
                        d.append(f"{ici} : « attendu » n'est pas une expression valide ({e})")
            elif quoi == "attendre":
                if g["attendre"] not in flux:
                    d.append(f"{ici} : workflow « {g['attendre']} » inconnu de l'atelier")
            elif not g.get("voir"):
                d.append(f"{ici} : un geste sans commande ni fichier dit ce qu'on doit voir")
            if quoi != "commande":
                d += [f"{ici} : « {k} » ne va qu'avec une commande" for k in ("ou", "attendu", "echec", "terminal") if k in g]
    return d


def _fichiers(d: Path) -> dict[str, bytes]:
    return {str(f.relative_to(d)): f.read_bytes() for f in sorted(d.rglob("*"))
            if f.is_file() and f.name != ".DS_Store" and "__pycache__" not in f.parts}


def jouer_hors_ligne(a: Atelier) -> list[str]:
    """Joue les gestes « fichier » sur une copie du départ. Rend les défauts.

    Avant les gestes d'un exercice, ses contrôles de fichiers sont rouges ; après, ils sont verts, et ceux
    des exercices précédents le restent. À la fin, les fichiers sont ceux du corrigé, et rien d'autre n'a changé.
    """
    from verif import jouer

    d: list[str] = []
    with tempfile.TemporaryDirectory() as t:
        copie = Path(t) / "depot"
        shutil.copytree(a.dossier / "depart", copie)
        faits: list[int] = []
        for ex in exercices(a):
            n = ex["numero"]
            avant = jouer(a, copie, None, seulement=n, silencieux=True).get(n, [])
            if avant and all(r for r, _, _ in avant):
                d.append(f"exercice {n} : ses contrôles de fichiers sont déjà verts avant ses gestes")
            for i, g in enumerate(ex["gestes"], 1):
                if genre(g) == "fichier":
                    try:
                        appliquer(g, copie)
                    except Inapplicable as e:
                        d.append(f"exercice {n}, geste {i} : {e}")
            faits.append(n)
            bilan = jouer(a, copie, None, silencieux=True)
            d += [f"après l'exercice {n}, le contrôle « {quoi} » de l'exercice {m} est rouge"
                  for m in faits for reussi, quoi, _ in bilan.get(m, []) if not reussi]
        obtenu, depart, corrige = _fichiers(copie), _fichiers(a.dossier / "depart"), _fichiers(a.dossier / "corrige" / "fichiers")
        for chemin, attendu in {**depart, **corrige}.items():
            if obtenu.get(chemin) != attendu:
                d.append(f"à la fin, {chemin} n'est pas celui du {'corrigé' if chemin in corrige else 'départ'}")
        d += [f"à la fin, {chemin} est en trop" for chemin in obtenu if chemin not in depart and chemin not in corrige]
    return d


# ---------- Le robot, sur GitHub ----------
ENV = {"GH_PAGER": "cat", "PAGER": "cat", "GH_PROMPT_DISABLED": "1", "NO_COLOR": "1", "GIT_TERMINAL_PROMPT": "0"}


COUPURE = re.compile(r"unexpected EOF|TLS handshake timeout|connection reset|i/o timeout|Could not resolve host|"
                     r"connection refused|HTTP 50[234]|error connecting to|network is unreachable", re.I)


def _bash(script: str, dans: Path, delai: int = 1200) -> subprocess.CompletedProcess:
    """Lance le script. Une coupure de réseau n'est pas une réponse de GitHub : on réessaie, trois fois au plus."""
    for essai in range(3):
        r = subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=dans, env={**os.environ, **ENV},
                           capture_output=True, text=True, timeout=delai)
        if r.returncode == 0 or not COUPURE.search(r.stdout + r.stderr) or essai == 2:
            return r
        print(f"    (coupure de réseau, nouvel essai : {(r.stderr or r.stdout).strip().splitlines()[-1][:120]})")
        time.sleep(15)
    return r


# Ce qui fait naître un run. Avant un tel geste, les runs déjà là sont « vus » : l'attente qui suit ne prend pas
# pour le sien un run plus ancien que personne n'a attendu (défaut vu en jouant actions-socle, le 2026-12-18).
DECLENCHE = re.compile(r"\bgit push\b|\bgh (workflow run|run rerun|pr (create|merge|update-branch|reopen))\b")


def _runs(depot: str, flux: str) -> list[dict]:
    import json

    r = subprocess.run(["gh", "api", f"repos/{depot}/actions/workflows/{flux}/runs?per_page=30"], capture_output=True, text=True)
    return json.loads(r.stdout).get("workflow_runs", []) if r.returncode == 0 and r.stdout.strip() else []


def _clos(r: dict) -> bool:
    """Un run de PR de bot est « completed » pour GitHub alors qu'il attend encore l'autorisation d'une personne."""
    return r["status"] == "completed" and r["conclusion"] != "action_required"


def _attendre(depot: str, flux: str, vus: dict[str, set[int]], delai: int = 1200) -> str:
    """Attend qu'un run de ce workflow, né depuis la dernière attente, soit fini. Rend ce qu'il a conclu."""
    debut = time.time()
    while time.time() - debut < delai:
        nouveaux = [r for r in _runs(depot, flux) if r["id"] not in vus.setdefault(flux, set())]
        if nouveaux and all(_clos(r) for r in nouveaux):
            vus[flux] |= {r["id"] for r in nouveaux}
            import copilot_refus
            for r in nouveaux:
                if r["conclusion"] == "failure" and copilot_refus.refuse_dans_log(depot, r["id"]):
                    copilot_refus.afficher([f"Le run {r['id']} a échoué parce que Copilot a été refusé.",
                                            *copilot_refus.conseil(depot.split("/")[0], copilot_refus.proprietaire_a_copilot(depot.split("/")[0]))])
            return ", ".join(f"{r['event']} sur {r['head_branch']} : {r['conclusion']}" for r in nouveaux)
        time.sleep(6)
    raise TimeoutError(f"aucun nouveau run de {flux} n'a fini en {delai} s")


def jouer_en_ligne(a: Atelier, depuis: int = 1) -> int:
    """Joue chaque geste dans travail/<atelier>, puis le vérificateur de l'exercice. Écrit sur le dépôt d'exercice."""
    from depot import compte, depot_de
    from verif import jouer

    if not a.travail.exists():
        print(f"Il faut un dépôt neuf : make creer A={a.identifiant}", file=sys.stderr)
        return 1
    moi = compte()
    depot = depot_de(a, moi)
    valeurs = {"__LOGIN__": moi["login"], "__DEPOT__": depot}
    import copilot_refus
    copilot_refus.afficher(copilot_refus.avant_atelier(a.dossier, depot))
    vus = {f.name: {r["id"] for r in _runs(depot, f.name) if _clos(r)} for f in (a.travail / ".github" / "workflows").glob("*.yml")}
    for ex in (resoudre(x, valeurs) for x in exercices(a)):
        n = ex["numero"]
        if n < depuis:
            continue
        print(f"\n=== Exercice {n} ===")
        for i, g in enumerate(ex["gestes"], 1):
            quoi = genre(g)
            print(f"\n[{n}.{i}] {g['dire']}")
            try:
                if quoi == "fichier":
                    appliquer(g, a.travail)
                    print(f"    fichier changé : {g['fichier']}")
                elif quoi == "attendre":
                    print(f"    {g['attendre']} — {_attendre(depot, g['attendre'], vus)}")
                elif quoi == "commande":
                    script = g["commande"]
                    if DECLENCHE.search(script):
                        for flux in vus:
                            vus[flux] |= {r["id"] for r in _runs(depot, flux) if _clos(r)}
                    for joker, capture in g.get("ou", {}).items():
                        valeur = ""
                        for _ in range(80):  # la valeur peut tarder : un run met une à trois minutes à demander une approbation
                            valeur = _bash(capture, a.travail).stdout.strip()
                            if valeur and valeur != "null":
                                break
                            time.sleep(3)
                        if not valeur or valeur == "null":
                            print(f"✗ rien à mettre à la place de {joker} : {capture}", file=sys.stderr)
                            return 1
                        script = script.replace(joker, valeur)
                    r = _bash(script, RACINE if g.get("terminal") == "formation" else a.travail)
                    sortie = (r.stdout + r.stderr).strip()
                    print("\n".join(f"    $ {x}" for x in script.rstrip("\n").split("\n")))
                    print("\n".join(f"    | {x}" for x in sortie.split("\n")[-12:]) if sortie else "    | (rien)")
                    if bool(r.returncode) != bool(g.get("echec")):
                        print(f"✗ code de sortie {r.returncode}, alors que la commande devait {'échouer' if g.get('echec') else 'réussir'}", file=sys.stderr)
                        return 1
                    if "attendu" in g and not re.search(g["attendu"], sortie, re.M):
                        print(f"✗ la sortie ne contient pas « {g['attendu']} »", file=sys.stderr)
                        return 1
            except (Inapplicable, TimeoutError, subprocess.TimeoutExpired) as e:
                print(f"✗ {e}", file=sys.stderr)
                return 1
        bilan = jouer(a, a.travail, depot, moi["login"], seulement=n)
        if not bilan.get(n) or not all(r for r, _, _ in bilan[n]):
            print(f"\n✗ Le pas à pas de l'exercice {n} ne mène pas au vert.", file=sys.stderr)
            return 1
    print("\nLe pas à pas mène au vert, exercice par exercice.")
    return 0


def principal() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("geste", choices=("verifier", "jouer"))
    p.add_argument("--atelier", "-a", default="")
    p.add_argument("--exercice", "-e", type=int, default=1)
    o = p.parse_args()
    a = atelier(o.atelier)
    if not existe(a):
        print(f"{a.identifiant} n'a pas de {FICHIER}.", file=sys.stderr)
        return 1
    d = defauts(a)
    d = d or jouer_hors_ligne(a)
    for x in d:
        print(f"✗ {a.identifiant}, pas à pas : {x}", file=sys.stderr)
    if d:
        return 1
    if o.geste == "verifier":
        print(f"Pas à pas de {a.identifiant} : aucun défaut, et ses gestes mènent aux fichiers du corrigé.")
        return 0
    return jouer_en_ligne(a, o.exercice)


if __name__ == "__main__":
    raise SystemExit(principal())
