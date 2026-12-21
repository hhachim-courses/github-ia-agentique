"""Copilot refusé par la politique d'une organisation : le dire avant l'atelier, et le reconnaître dans le log d'un run.

Dans une organisation sans Copilot (une organisation Free, par exemple), Copilot CLI lancé dans Actions avec le jeton du
workflow (`copilot-requests: write`) répond « Access denied by policy settings », même sur un dépôt public : l'usage y est
facturé à l'organisation. Sur un compte personnel, il marche. Vu le 2026-12-20 (CONTRIBUER.md, « Où vivent les dépôts »).

Seuls comptent les ateliers qui appellent Copilot, et seulement avec les vrais modèles (variable MOTEUR=copilot) :
le faux modèle, lui, ne demande rien à personne.

    python scripts/copilot_refus.py log <propriétaire/dépôt> <run>    reconnaît le refus dans le log d'un run en échec
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

MOTIF = "Access denied by policy settings"
SECRET = "COPILOT_GITHUB_TOKEN"

# Ce que l'on sait du propriétaire du dépôt d'exercice
COMPTE, AVEC, SANS, INCONNU = "compte", "avec", "sans", "inconnu"


def _gh(*args: str) -> tuple[int, str]:
    """(code HTTP, sortie) d'un appel à gh. 0 si gh n'a pas pu parler à GitHub."""
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode == 0:
        return 200, r.stdout
    m = re.search(r"HTTP (\d{3})", r.stderr)
    return (int(m.group(1)) if m else 0), r.stderr


def appelle_copilot(dossier_atelier: Path) -> bool:
    """L'atelier lance-t-il Copilot dans Actions ? Ses workflows de départ demandent alors `copilot-requests`."""
    flux = (dossier_atelier / "depart" / ".github" / "workflows")
    return flux.is_dir() and any("copilot-requests" in f.read_text(encoding="utf-8") for f in flux.glob("*.y*ml"))


def proprietaire_a_copilot(proprietaire: str) -> str:
    """COMPTE (un compte personnel : ses propres crédits), AVEC, SANS (une organisation sans Copilot) ou INCONNU."""
    code, sortie = _gh("api", f"users/{proprietaire}")
    if code != 200:
        return INCONNU
    if json.loads(sortie).get("type") != "Organization":
        return COMPTE
    code, sortie = _gh("api", f"orgs/{proprietaire}/copilot/billing")
    if code == 404:
        return SANS
    if code != 200:
        return INCONNU  # 401, 403 : seul un administrateur de l'organisation peut le lire
    x = json.loads(sortie)
    # Une organisation Free répond 200, avec « plan_type: business » mais aucun réglage ni siège : vu le 2026-12-21.
    if x.get("seat_management_setting", "unconfigured") == "unconfigured" or not x.get("seat_breakdown", {}).get("total"):
        return SANS
    return AVEC


def moteur(depot: str) -> str:
    """La variable MOTEUR du dépôt (« copilot » : les vrais modèles), ou celle du terminal pour les corrigés joués."""
    code, sortie = _gh("api", f"repos/{depot}/actions/variables/MOTEUR", "--jq", ".value")
    return sortie.strip() if code == 200 else os.environ.get("MOTEUR", "")


def a_le_secret(depot: str) -> bool:
    return _gh("api", f"repos/{depot}/actions/secrets/{SECRET}")[0] == 200


def refuse_dans_log(depot: str, run: int | str) -> bool:
    code, sortie = _gh("run", "view", str(run), "--repo", depot, "--log-failed")
    return code == 200 and MOTIF in sortie


def conseil(proprietaire: str, etat: str, secret: bool = False) -> list[str]:
    """Ce qu'il faut faire, en clair. Les deux pistes, la seconde marquée comme non prouvée."""
    qui = {SANS: f"{proprietaire} est une organisation sans Copilot",
           INCONNU: f"{proprietaire} est une organisation, et je ne peux pas lire si elle a Copilot (droit d'administrateur)"}.get(
        etat, f"{proprietaire} refuse Copilot")
    lignes = [
        f"{qui} : Copilot CLI y répond « {MOTIF} », même sur un dépôt public,",
        "car l'usage de Copilot y est facturé à l'organisation. Le faux modèle, lui, marche partout.",
        "Pour jouer avec les vrais modèles :",
        "  1. sur votre compte personnel : make nettoyer, puis make creer sans FORMATION_PROPRIETAIRE",
        "     (unset FORMATION_PROPRIETAIRE) ; les crédits sont alors les vôtres ;",
        f"  2. ou un jeton à permissions fines de votre compte, avec la permission « Copilot Requests », mis en secret {SECRET}",
        f"     (gh secret set {SECRET}) et donné à Copilot à la place du jeton du workflow :",
        f"     COPILOT_GITHUB_TOKEN: ${{{{ secrets.{SECRET} }}}} ; les crédits sont alors ceux de ce compte (essayé le 2026-12-21).",
        "Ou revenez au faux modèle : gh variable delete MOTEUR",
    ]
    if secret:
        lignes.insert(0, f"Le secret {SECRET} existe : vérifiez que les workflows le donnent à Copilot, à la place du jeton du workflow.")
    return lignes


def avant_atelier(dossier_atelier: Path, depot: str, creation: bool = False) -> list[str]:
    """L'alerte préventive, vide s'il n'y a rien à dire. À la création, MOTEUR n'est pas encore réglé : simple avertissement."""
    if not appelle_copilot(dossier_atelier):
        return []
    vrai = moteur(depot) == "copilot"
    if not (creation or vrai):
        return []
    proprietaire = depot.split("/")[0]
    etat = proprietaire_a_copilot(proprietaire)
    if etat in (COMPTE, AVEC):
        return []
    if vrai and a_le_secret(depot):  # la piste du jeton, prouvée le 2026-12-21 : plus d'alerte, un rappel
        return [f"Le secret {SECRET} existe : les workflows doivent le donner à Copilot "
                f"(COPILOT_GITHUB_TOKEN: ${{{{ secrets.{SECRET} }}}}), à la place du jeton du workflow, que {proprietaire} refuse."]
    if creation:
        return [f"À savoir : cet atelier peut lancer Copilot, et {proprietaire} est une organisation"
                + (" sans Copilot." if etat == SANS else " dont je ne peux pas lire l'offre Copilot."),
                "Avec le faux modèle (par défaut), rien ne change. Pour jouer avec les vrais modèles (MOTEUR=copilot) :",
                *conseil(proprietaire, etat)[3:]]
    return conseil(proprietaire, etat)


def refus_recents(dossier_atelier: Path, depot: str, combien: int = 3) -> list[str]:
    """Lit les derniers runs en échec : si l'un porte le refus, rend le message traduit, sinon rien."""
    if not appelle_copilot(dossier_atelier):
        return []
    code, sortie = _gh("api", f"repos/{depot}/actions/runs?status=failure&per_page={combien}", "--jq", "[.workflow_runs[] | {id, name}]")
    if code != 200:
        return []
    for run in json.loads(sortie or "[]"):
        if refuse_dans_log(depot, run["id"]):
            proprietaire = depot.split("/")[0]
            return [f"Le run {run['id']} ({run['name']}) a échoué parce que Copilot a été refusé.",
                    *conseil(proprietaire, proprietaire_a_copilot(proprietaire), a_le_secret(depot))]
    return []


def afficher(lignes: list[str], fichier=sys.stdout) -> None:
    if lignes:
        print("\n" + "\n".join(["⚠ " + lignes[0], *("  " + x for x in lignes[1:])]), file=fichier)


def principal(args: list[str]) -> int:
    if len(args) == 3 and args[0] == "log":
        depot, run = args[1], args[2]
        if refuse_dans_log(depot, run):
            proprietaire = depot.split("/")[0]
            afficher([f"Le run {run} a échoué parce que Copilot a été refusé.",
                      *conseil(proprietaire, proprietaire_a_copilot(proprietaire), a_le_secret(depot))], sys.stderr)
            return 3
        return 0
    print(__doc__.strip().splitlines()[-1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
