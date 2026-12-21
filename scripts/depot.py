"""Les gestes sur GitHub : créer le dépôt de l'élève, montrer le corrigé, supprimer.

Tout passe par `gh`, avec le compte de l'élève. Un dépôt n'est supprimé que s'il porte la
marque de la formation dans sa description ET que l'élève retape son nom.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from catalogue import Atelier, lire_toml

MARQUE = "Dépôt d'exercice, formation GitHub et IA agentique"


class ErreurGh(RuntimeError):
    pass


def lancer(*commande: str, dans: Path | None = None, entree: str | None = None) -> str:
    r = subprocess.run(commande, cwd=dans, input=entree, capture_output=True, text=True)
    if r.returncode != 0:
        raise ErreurGh((r.stderr.strip() or r.stdout.strip() or "échec sans message"))
    return r.stdout.strip()


def api(chemin: str, methode: str = "GET", corps: dict | None = None, version: str | None = None):
    """Un appel à l'API GitHub. Lève ErreurGh avec le message de GitHub."""
    options = ["-X", methode] + (["-H", f"X-GitHub-Api-Version: {version}"] if version else []) + (["--input", "-"] if corps is not None else [])
    sortie = lancer("gh", "api", *options, chemin, entree=json.dumps(corps) if corps is not None else None)
    return json.loads(sortie) if sortie else None


def compte() -> dict:
    if not shutil.which("gh"):
        sys.exit("Il manque GitHub CLI (gh) : https://cli.github.com")
    try:
        return api("user")
    except ErreurGh:
        sys.exit("gh n'est pas connecté à GitHub. Tapez : gh auth login")


def nom_depot(a: Atelier, suffixe: str = "") -> str:
    return f"ia-agentique-{a.identifiant}" + (f"-{suffixe}" if suffixe else "")


def proprietaire(moi: dict) -> str:
    """Où vivent les dépôts d'exercice : le compte de l'élève, sauf si FORMATION_PROPRIETAIRE nomme une organisation
    (les répétitions du formateur, voir CONTRIBUER.md)."""
    return os.environ.get("FORMATION_PROPRIETAIRE") or moi["login"]


def depot_de(a: Atelier, moi: dict, suffixe: str = "") -> str:
    return f"{proprietaire(moi)}/{nom_depot(a, suffixe)}"


def existe(depot: str) -> bool:
    """Vrai ou faux seulement si GitHub a répondu : une coupure de réseau ne veut pas dire « ce dépôt n'existe pas »."""
    try:
        api(f"repos/{depot}")
        return True
    except ErreurGh as e:
        if "404" in str(e) or "Not Found" in str(e):
            return False
        sys.exit(f"GitHub n'a pas répondu ({str(e).splitlines()[-1][:120]}). Rien n'a été changé : réessayez dans un instant.")


def _droits_du_jeton() -> None:
    entetes = lancer("gh", "api", "-i", "user").split("\n\n")[0].lower()
    ligne = next((x for x in entetes.splitlines() if x.startswith("x-oauth-scopes:")), "")
    if ligne and "workflow" not in ligne:
        sys.exit("Votre connexion gh ne peut pas envoyer de fichiers de workflow. Tapez : gh auth refresh -s workflow")


def _remplacer(dossier: Path, valeurs: dict[str, str]) -> None:
    for f in dossier.rglob("*"):
        if f.is_file() and ".git" not in f.relative_to(dossier).parts:
            try:
                texte = f.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            nouveau = texte
            for cle, valeur in valeurs.items():
                nouveau = nouveau.replace(cle, valeur)
            if nouveau != texte:
                f.write_text(nouveau, encoding="utf-8")


def _regler_git(git, moi: dict) -> None:
    git("config", "user.name", moi["login"])
    # Adresse de substitution de GitHub : la vraie n'apparaît pas dans un dépôt public.
    git("config", "user.email", f"{moi['id']}+{moi['login']}@users.noreply.github.com")
    git("config", "credential.https://github.com.helper", "!gh auth git-credential")


def _forker(amont: str, source: Path, cible: Path, depot: str, moi: dict, valeurs: dict[str, str]) -> None:
    """Forke le dépôt d'amont, puis pose le dossier de départ par-dessus, dans un commit."""
    proprio, nom = depot.split("/")
    if amont.split("/")[0] == proprio:
        sys.exit(f"{amont} appartient déjà à {proprio} : GitHub ne laisse pas forker un dépôt chez son propriétaire. "
                 "L'amont doit être dans une autre organisation.")
    corps = {"name": nom, "default_branch_only": True} | ({"organization": proprio} if proprio != moi["login"] else {})
    api(f"repos/{amont}/forks", "POST", corps)
    for _ in range(30):  # GitHub répond avant que la copie soit finie
        try:
            api(f"repos/{depot}/commits/main")
            break
        except ErreurGh:
            time.sleep(2)
    else:
        raise ErreurGh(f"le fork {depot} n'est pas prêt après une minute ; supprimez-le sur GitHub, puis recommencez")
    api(f"repos/{depot}", "PATCH", {"description": MARQUE})
    api(f"repos/{depot}/actions/permissions", "PUT", {"enabled": True, "allowed_actions": "all"})
    cible.mkdir()
    git = lambda *x: lancer("git", *x, dans=cible)  # noqa: E731
    git("init", "-q", "-b", "main")
    _regler_git(git, moi)
    git("remote", "add", "origin", f"https://github.com/{depot}.git")
    git("config", "remote.origin.gh-resolved", "base")  # sinon gh s'adresse à l'amont
    git("pull", "-q", "origin", "main")
    shutil.copytree(source, cible, dirs_exist_ok=True)
    _remplacer(cible, valeurs)
    git("add", "-A")
    git("commit", "-q", "-m", "Point de départ de l'atelier")
    git("push", "-q", "-u", "origin", "main")


def _publier(source: Path, cible: Path, depot: str, prive: bool, moi: dict, valeurs: dict[str, str]) -> None:
    """Copie un dossier de départ, en fait un dépôt git, le crée sur GitHub et l'envoie."""
    shutil.copytree(source, cible)
    _remplacer(cible, valeurs)
    git = lambda *x: lancer("git", *x, dans=cible)  # noqa: E731
    git("init", "-q", "-b", "main")
    _regler_git(git, moi)
    git("add", "-A")
    git("commit", "-q", "-m", "Point de départ de l'atelier")
    try:
        lancer("gh", "repo", "create", depot, "--private" if prive else "--public", "--description", MARQUE)
    except ErreurGh:
        # GitHub a refusé (trop de dépôts créés d'affilée, coupure…). La copie ne contient que le point de départ :
        # on l'enlève, sinon le prochain « make creer » la prendrait pour le travail de l'élève.
        shutil.rmtree(cible)
        raise
    git("remote", "add", "origin", f"https://github.com/{depot}.git")
    git("push", "-q", "-u", "origin", "main")


def creer(a: Atelier, forcer_prive: bool = False) -> None:
    moi = compte()
    _droits_du_jeton()
    etat = a.github
    depot = depot_de(a, moi)
    prive = forcer_prive or etat.get("visibilite") == "prive"
    annexes = etat.get("annexes", [])
    noms = [depot] + [depot_de(a, moi, x["suffixe"]) for x in annexes]
    if a.travail.exists():
        sys.exit(f"{a.travail} existe déjà : votre travail y est. Pour repartir de zéro : make nettoyer A={a.identifiant}")
    for n in noms:
        if existe(n):
            sys.exit(f"Le dépôt {n} existe déjà sur GitHub. Pour repartir de zéro : make nettoyer A={a.identifiant}")

    valeurs = {"__LOGIN__": moi["login"], "__DEPOT__": depot}
    for x, n in zip(annexes, noms[1:]):
        valeurs[f"__DEPOT_{x['suffixe'].upper()}__"] = n
    refus: list[str] = []

    def regler(quoi: str, *args, **kw) -> None:
        try:
            api(*args, **kw)
        except ErreurGh as e:
            refus.append(f"{quoi} : {str(e).split('{')[-1].splitlines()[-1]}")

    amont = "" if prive else etat.get("fork", {}).get("amont", "")
    print(f"Création de {depot} ({'privé' if prive else f'fork de {amont}' if amont else 'public'})…")
    a.travail.parent.mkdir(exist_ok=True)
    if amont:
        _forker(amont, a.dossier / "depart", a.travail, depot, moi, valeurs)
    else:
        _publier(a.dossier / "depart", a.travail, depot, prive, moi, valeurs)
    for x, n in zip(annexes, noms[1:]):
        print(f"Création de {n} (privé)…")
        _publier(a.dossier / x["dossier"], a.travail.with_name(f"{a.identifiant}-{x['suffixe']}"), n, True, moi, valeurs)

    if not prive:  # la PR d'un inconnu ne doit jamais lancer un job sur le runner local
        regler("Approbation des PR extérieures", f"repos/{depot}/actions/permissions/fork-pr-contributor-approval",
               "PUT", {"approval_policy": "all_external_contributors"})
    if etat.get("politique_actions") and not prive:  # en privé, GitHub ne bloque rien par défaut
        x = etat["politique_actions"]
        regler("Politique Actions", f"repos/{depot}/actions/policies", "POST", {"name": x["nom"], "enforcement": "active", "rules": [
            {"type": "restrict_action_events", "parameters": {"allowed_events": x["evenements"]}}]}, version="2026-03-10")
    if etat.get("actions_creent_des_pr"):
        regler("PR créées par Actions", f"repos/{depot}/actions/permissions/workflow", "PUT",
               {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": True})
    for x in etat.get("variables", []):
        regler(f"Variable {x['nom']}", f"repos/{depot}/actions/variables", "POST", {"name": x["nom"], "value": x["valeur"]})
    for x in etat.get("environnements", []):
        corps = {"reviewers": [{"type": "User", "id": moi["id"]}]} if x.get("relecteur") else {}
        regler(f"Environnement {x['nom']}", f"repos/{depot}/environments/{x['nom']}", "PUT", corps)
    for x in etat.get("labels", []):
        regler(f"Label {x['nom']}", f"repos/{depot}/labels", "POST", {"name": x["nom"], "color": x.get("couleur", "ededed")})
    for x in etat.get("issues", []):
        regler(f"Issue « {x['titre']} »", f"repos/{depot}/issues", "POST",
               {"title": x["titre"], "body": x.get("corps", ""), "labels": x.get("labels", [])})
    for x in etat.get("branches", []):
        _branche(a, x, valeurs)

    print(f"\nPrêt. Votre copie de travail : travail/{a.identifiant}")
    print(f"Sur GitHub : https://github.com/{depot}")
    if "fork" in etat and not amont:
        print("\nCe dépôt n'est pas un fork" + (", car il est privé" if prive else " : le formateur n'a pas encore publié le dépôt d'amont") +
              ". Les exercices qui demandent une PR venue d'ailleurs ne se jouent pas sur GitHub.")
    if refus:
        print("\nRefusé par GitHub (souvent une limite de l'offre gratuite en dépôt privé, l'énoncé en tient compte) :")
        for r in refus:
            print(f"  · {r}")
    import copilot_refus
    copilot_refus.afficher(copilot_refus.avant_atelier(a.dossier, depot, creation=True))


def _branche(a: Atelier, x: dict, valeurs: dict[str, str]) -> None:
    git = lambda *y: lancer("git", *y, dans=a.travail)  # noqa: E731
    git("switch", "-q", "-c", x["nom"])
    shutil.copytree(a.dossier / x["dossier"], a.travail, dirs_exist_ok=True)
    _remplacer(a.travail, valeurs)
    git("add", "-A")
    git("commit", "-q", "-m", x["titre"])
    git("push", "-q", "-u", "origin", x["nom"])
    if x.get("pr"):
        lancer("gh", "pr", "create", "--base", "main", "--head", x["nom"], "--title", x["titre"],
               "--body", x.get("corps", ""), dans=a.travail)
    git("switch", "-q", "main")


def corrige(a: Atelier, appliquer: bool) -> None:
    """Sans option : ce qui sépare votre travail du corrigé. Avec : le corrigé est copié, sans commit."""
    source = a.dossier / "corrige" / "fichiers"
    if not a.travail.exists():
        sys.exit(f"Rien à comparer : commencez par make creer A={a.identifiant}")
    moi = compte()
    valeurs = {"__LOGIN__": moi["login"], "__DEPOT__": depot_de(a, moi)}
    for x in a.github.get("annexes", []):
        valeurs[f"__DEPOT_{x['suffixe'].upper()}__"] = depot_de(a, moi, x["suffixe"])
    import tempfile

    with tempfile.TemporaryDirectory() as t:
        copie = Path(t) / "corrige"
        shutil.copytree(source, copie)
        _remplacer(copie, valeurs)
        if appliquer:
            shutil.copytree(copie, a.travail, dirs_exist_ok=True)
            print(f"Corrigé copié dans travail/{a.identifiant}. Regardez avec git diff, puis committez vous-même.")
            return
        for f in sorted(x for x in copie.rglob("*") if x.is_file()):
            r = f.relative_to(copie)
            subprocess.run(["git", "--no-pager", "diff", "--no-index", "--", str(a.travail / r), str(f)])
    print(f"\nLes explications : ateliers/{a.identifiant}/corrige/README.md")


def nettoyer(a: Atelier) -> None:
    moi = compte()
    noms = [nom_depot(a)] + [nom_depot(a, x["suffixe"]) for x in a.github.get("annexes", [])]
    for nom in noms:
        depot = f"{proprietaire(moi)}/{nom}"
        if existe(depot):
            if api(f"repos/{depot}")["description"] != MARQUE:
                sys.exit(f"{depot} ne porte pas la marque de la formation : je n'y touche pas.")
            if input(f"Supprimer {depot} et tout son contenu ? Retapez « {nom} » : ").strip() != nom:
                sys.exit("Rien n'a été supprimé.")
            try:
                api(f"repos/{depot}", "DELETE")
                print(f"Supprimé : {depot}")
            except ErreurGh:
                sys.exit("GitHub refuse : votre connexion n'a pas le droit de supprimer un dépôt.\n"
                         f"Tapez : gh auth refresh -s delete_repo   (ou supprimez-le sur https://github.com/{depot}/settings)")
    for d in [a.travail] + [a.travail.with_name(f"{a.identifiant}-{x['suffixe']}") for x in a.github.get("annexes", [])]:
        if d.exists():
            if input(f"Supprimer aussi votre copie locale {d.relative_to(d.parents[1])} ? (oui/non) ").strip() == "oui":
                shutil.rmtree(d)
