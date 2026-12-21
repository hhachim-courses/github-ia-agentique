#!/usr/bin/env python3
"""La porte d'entrée : où j'en suis, et quoi faire maintenant. Voir `make aide`."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from catalogue import ATELIERS, RACINE, Atelier, atelier, ateliers, lire_toml, parcours, prevus

ETAT = Path(os.environ.get("FORMATION_PROGRESSION", RACINE / ".progression"))


MODES = {"autonome": "l'énoncé et ses indices, vous cherchez", "pas-a-pas": "chaque geste est donné, vous le faites"}


@dataclass
class Etat:
    """La progression : le parcours, le mode, les ateliers finis et, par atelier, les étapes passées.

    Une étape passée est « lu », « quiz », ou un exercice : « 2:auto » (validé seul), « 2:pas » (validé avec
    le pas à pas), « 2:vu » (pas à pas affiché, pas encore validé).
    """
    parcours: str | None = None
    faites: list[str] = field(default_factory=list)
    mode: str = "autonome"
    etapes: dict[str, list[str]] = field(default_factory=dict)


def lire_etat() -> Etat:
    valeurs = {}
    if ETAT.exists():
        for ligne in ETAT.read_text(encoding="utf-8").splitlines():
            if "=" in ligne and not ligne.startswith("#"):
                cle, v = ligne.split("=", 1)
                valeurs[cle.strip()] = v.strip()
    liste = lambda v: [x for x in v.split(",") if x]  # noqa: E731
    choisi, mode = valeurs.get("parcours"), valeurs.get("mode")
    return Etat(choisi if choisi in parcours() else None, liste(valeurs.get("faites", "")), mode if mode in MODES else "autonome",
                {cle.removeprefix("etapes."): liste(v) for cle, v in valeurs.items() if cle.startswith("etapes.")})


def ecrire_etat(e: Etat) -> None:
    lignes = ["# Votre progression, lue par `make`. Effacez ce fichier pour repartir.",
              f"parcours={e.parcours or ''}", f"mode={e.mode}", f"faites={','.join(e.faites)}"]
    lignes += [f"etapes.{cle}={','.join(v)}" for cle, v in sorted(e.etapes.items()) if v]
    ETAT.write_text("\n".join(lignes) + "\n", encoding="utf-8")


def outils_manquants() -> list[str]:
    return [o for o in ("git", "gh") if not shutil.which(o)]


def numeros(a: Atelier) -> dict[int, str]:
    """Les exercices de l'atelier : numéro → titre, tels que son vérificateur les déclare."""
    from verif import controles

    return dict(sorted({n: titre for n, titre, *_ in controles(a)}.items()))


def quiz(a: Atelier) -> dict | None:
    f = a.dossier / "quiz.toml"
    return lire_toml(f) if f.exists() else None


def etape(a: Atelier, e: Etat) -> tuple[str, int | None]:
    """Où en est l'élève dans cet atelier : lire, creer, exercice n, quiz ou fini."""
    passees = e.etapes.get(a.identifiant, [])
    if "lu" not in passees:
        return "lire", None
    if not a.travail.exists():
        return "creer", None
    for n in numeros(a):
        if f"{n}:auto" not in passees and f"{n}:pas" not in passees:
            return "exercice", n
    if quiz(a) and "quiz" not in passees:
        return "quiz", None
    return "fini", None


def prochain(e: Etat) -> Atelier | None:
    connus = ateliers()
    return next((connus[x] for x in parcours()[e.parcours]["ateliers"] if x in connus and x not in e.faites), None)


def guides(e: Etat, identifiant: str) -> list[str]:
    return [x.split(":")[0] for x in e.etapes.get(identifiant, []) if x.endswith(":pas")]


def theorie(a: Atelier) -> list[str]:
    """Ce que l'examen attend sur le sujet de l'atelier : objectifs du guide d'étude, et où les réviser."""
    ref = lire_toml(RACINE / "referentiels" / "gh-600.toml")
    domaines = {d["numero"]: d["objectifs"] for d in ref.get("domaines", [])}
    textes = {p["id"]: p["texte"] for p in ref["puces"]}
    objectifs = sorted({p.rsplit(".", 1)[0] for p in a.fiche["puces"]})
    lignes = ["  Ce que l'examen attend sur ce sujet (guide d'étude GH-600) :"]
    for o in objectifs:
        d, i = (int(x) for x in o.split("."))
        lignes.append(f"    {o}  {domaines[d][i - 1] if d in domaines and i <= len(domaines[d]) else ''}")
    lignes.append("  Ce que l'atelier vous fera pratiquer :")
    lignes += [f"    {p}  {textes.get(p, '')}" for p in a.fiche["puces"]]
    kit = RACINE.parent / "certiications" / "GitHubAgenticAIDeveloper" / "learn.microsoft.com"
    if (kit / "quiz_content").is_dir():
        lignes.append(f"  Où réviser : le quiz théorique, mini-cours {' et '.join(objectifs)}. Dans Quiz Content Manager :")
        lignes.append(f"    Dossier… → {os.path.relpath(kit / 'quiz_content', RACINE)}, puis Parcours.")
    else:
        lignes.append(f"  Où réviser : le cours GH-600 de Microsoft Learn, objectifs {' et '.join(objectifs)}.")
    return lignes


def bloc_etape(a: Atelier, e: Etat) -> tuple[list[str], str]:
    """Ce qu'il y a à faire maintenant dans l'atelier, et la commande conseillée."""
    import guide

    quoi, n = etape(a, e)
    exos = numeros(a)
    if quoi == "lire":
        return ["À faire — lire, avant de pratiquer", *theorie(a)], "make suivant   (quand c'est lu)"
    if quoi == "creer":
        lignes = ["À faire — créer votre dépôt d'exercice sur GitHub"]
        lignes += [f"  il faut : {x}" for x in a.fiche.get("prerequis", [])]
        lignes.append(f"  make creer A={a.identifiant}")
        return lignes, f"make creer A={a.identifiant}, puis make"
    if quoi == "exercice":
        lignes = [f"À faire — exercice {n} sur {len(exos)} : {exos[n]}"]
        if e.mode == "pas-a-pas" and guide.existe(a):
            lignes += ["", guide.afficher(a, n, valeurs(a)), ""]
        else:
            if e.mode == "pas-a-pas":
                lignes.append("  Cet atelier n'a pas encore de pas à pas : suivez l'énoncé et ses indices.")
            lignes.append(f"  Énoncé : {a.readme}, section {n}")
            lignes.append(f"  Deux terminaux : Formation (ici, pour make) et Dépôt (travail/{a.identifiant}, pour git et gh).")
            if guide.existe(a):
                lignes.append("  Bloqué ? make pas-a-pas donne chaque geste ; l'exercice sera noté « fait en pas à pas ».")
        lignes.append(f"  Contrôler sans avancer : make verifier A={a.identifiant} E={n}")
        return lignes, f"make suivant   (quand l'exercice {n} est fait)"
    if quoi == "quiz":
        q = quiz(a)
        return ["À faire — réviser avec le quiz de l'atelier",
                "  Dans Quiz Content Manager : Dossier… → quiz_content, puis Parcours.",
                f"  Le dossier de l'atelier : « {q['fiche']['titre']} », un aide-mémoire et {len(q['questions'])} questions.",
                "  Les questions sont en anglais, comme l'examen ; le mode Défilement montre le français."], "make suivant   (quand le quiz est fait)"
    return [], "make suivant"


def valeurs(a: Atelier) -> dict[str, str]:
    """Le compte et le dépôt de l'élève, si le pas à pas les cite."""
    import guide

    if "__" not in (a.dossier / guide.FICHIER).read_text(encoding="utf-8"):
        return {}
    from depot import compte, depot_de

    moi = compte()
    return {"__LOGIN__": moi["login"], "__DEPOT__": depot_de(a, moi)}


def suite() -> int:
    e = lire_etat()
    connus = ateliers()
    print("Formation pratique « GitHub et IA agentique »\n")
    manque = outils_manquants()
    if manque:
        print(f"Il manque : {', '.join(manque)}. GitHub CLI : https://cli.github.com   puis : gh auth login\n")
    if not e.parcours:
        print("Choisissez votre parcours :\n")
        for cle, p in parcours().items():
            prets = sum(x in connus for x in p["ateliers"])
            print(f"  make parcours P={cle:<10} {p['titre']} — {p['duree']} — {prets} atelier(s) prêt(s) sur {len(p['ateliers'])}")
        print("\nOù taper : toujours ici, à la racine de ce dossier. Toutes les commandes : make aide")
        print(f"\nReco → make parcours P={next(iter(parcours()))}")
        return 0
    p = parcours()[e.parcours]
    a = prochain(e)
    quoi, n = etape(a, e) if a else ("fini", None)
    ecrits = [x for x in p["ateliers"] if x in connus]
    print(f"Parcours « {p['titre']} » ({p['duree']}) — mode {e.mode} : {MODES[e.mode]}")
    if a and quoi != "lire":  # en cours d'atelier, on ne redit pas tout le parcours
        print(f"  atelier {ecrits.index(a.identifiant) + 1} sur {len(ecrits)} écrits, {len(e.faites)} terminé(s)")
    else:
        print()
        for x in p["ateliers"]:
            if x in connus:
                marque = "✓" if x in e.faites else "▶" if a and x == a.identifiant else "☐"
                aide = guides(e, x)
                print(f"  {marque} {x:<26} {connus[x].titre}" + (f"   (en pas à pas : exercice {', '.join(aide)})" if aide else ""))
            else:
                print(f"  · {x:<26} {prevus().get(x, '?')}  (pas encore écrit)")
    if a is None:
        print("\nTout ce qui est écrit est fait. Pour recommencer : make oublier")
        print("\nReco → make oublier")
        return 0
    passees = e.etapes.get(a.identifiant, [])
    fil = [("lire", "lu" in passees, quoi == "lire"), ("créer", a.travail.exists(), quoi == "creer")]
    fil += [(f"exercice {m}", f"{m}:auto" in passees or f"{m}:pas" in passees, (quoi, n) == ("exercice", m)) for m in numeros(a)]
    if quiz(a):
        fil.append(("quiz", "quiz" in passees, quoi == "quiz"))
    print(f"\nAtelier : {a.titre} ({a.fiche['duree']})")
    print("  " + "   ".join(f"{'▶' if ici else '✓' if passe else '☐'} {nom}" for nom, passe, ici in fil) + "\n")
    lignes, reco = bloc_etape(a, e)
    print("\n".join(lignes))
    print("\nOù taper : ici, à la racine. Reprendre plus tard : revenez ici et tapez make.")
    autre = next(m for m in MODES if m != e.mode)
    print(f"Changer de mode : make mode M={autre}   ({MODES[autre]})")
    print(f"\nReco → {reco}")
    return 0


def choisir(cle: str) -> int:
    if cle not in parcours():
        print(f"Parcours inconnu : {cle or '(vide)'}. Choix : {', '.join(parcours())}.", file=sys.stderr)
        return 1
    e = lire_etat()
    e.parcours = cle
    ecrire_etat(e)
    return suite()


def changer_de_mode(mode: str) -> int:
    e = lire_etat()
    if mode not in MODES:
        print(f"Mode actuel : {e.mode}. Choix :", file=sys.stderr if mode else sys.stdout)
        for m, quoi in MODES.items():
            print(f"  make mode M={m:<10} {quoi}", file=sys.stderr if mode else sys.stdout)
        return 1 if mode else 0
    e.mode = mode
    ecrire_etat(e)
    return suite()


def suivant() -> int:
    """Valide l'étape en cours et montre la suivante. Un exercice ne passe que si ses contrôles sont verts."""
    import guide

    e = lire_etat()
    if not e.parcours:
        print("Choisissez d'abord un parcours : make", file=sys.stderr)
        return 1
    a = prochain(e)
    if a is None:
        return suite()
    quoi, n = etape(a, e)
    passees = e.etapes.setdefault(a.identifiant, [])
    if quoi == "lire":
        passees.append("lu")
    elif quoi == "creer":
        print(f"Le dépôt d'exercice n'existe pas encore : make creer A={a.identifiant}", file=sys.stderr)
        return 1
    elif quoi == "exercice":
        from verif import verifier

        if verifier(a, n) != 0:
            print(f"\nL'exercice {n} n'est pas validé : il reste des contrôles rouges.", file=sys.stderr)
            print("Reco → " + ("make pas-a-pas" if guide.existe(a) else f"les indices de la section {n} de l'énoncé, puis make suivant"))
            return 1
        aide = guide.existe(a) and (e.mode == "pas-a-pas" or f"{n}:vu" in passees)
        passees[:] = [x for x in passees if x != f"{n}:vu"] + [f"{n}:{'pas' if aide else 'auto'}"]
        print(f"\nExercice {n} validé.\n")
    elif quoi == "quiz":
        passees.append("quiz")
    if etape(a, e)[0] == "fini" and a.identifiant not in e.faites:
        e.faites.append(a.identifiant)
        print(f"Atelier terminé : {a.titre}\n")
    ecrire_etat(e)
    return suite()


def pas_a_pas(identifiant: str, numero: int | None) -> int:
    """Montre les gestes d'un exercice, et note que l'élève les a demandés."""
    import guide

    e = lire_etat()
    a = atelier(identifiant) if identifiant else (prochain(e) if e.parcours else None)
    if a is None:
        print("Aucun atelier en cours : make", file=sys.stderr)
        return 1
    if not guide.existe(a):
        print(f"{a.identifiant} n'a pas encore de pas à pas. Les indices sont dans l'énoncé ; "
              f"le corrigé : make corrige A={a.identifiant}", file=sys.stderr)
        return 1
    quoi, n = etape(a, e)
    if numero is None and quoi != "exercice":
        avant = quoi in ("lire", "creer")
        print("Le pas à pas commence au premier exercice. D'abord : make" if avant else
              f"Tous les exercices sont validés. Pour relire un pas à pas : make pas-a-pas A={a.identifiant} E=1", file=sys.stderr)
        return 1
    numero = numero or n
    texte = guide.afficher(a, numero, valeurs(a))
    if not texte:
        print(f"{a.identifiant} n'a pas d'exercice {numero}.", file=sys.stderr)
        return 1
    print(texte)
    passees = e.etapes.setdefault(a.identifiant, [])
    if not {f"{numero}:auto", f"{numero}:pas", f"{numero}:vu"} & set(passees):
        passees.append(f"{numero}:vu")
        ecrire_etat(e)
    print(f"\nReco → make suivant   (quand l'exercice {numero} est fait)")
    return 0


def fait(identifiant: str) -> int:
    from verif import verifier

    a = atelier(identifiant)
    e = lire_etat()
    if verifier(a) != 0:
        print("\nL'atelier n'est pas noté : il reste des contrôles rouges.", file=sys.stderr)
        return 1
    # Un atelier se joue seul : il est noté même si aucun parcours n'est choisi, et le restera quand on en choisira un.
    if identifiant not in e.faites:
        e.faites.append(identifiant)
    ecrire_etat(e)
    print(f"Noté : {a.titre}\n")
    if not e.parcours:
        print("Un autre atelier ? Ils se jouent dans l'ordre que vous voulez : la liste est dans README.md. Pour suivre un parcours : make")
        return 0
    return suite()


def oublier() -> int:
    ETAT.unlink(missing_ok=True)
    print("Progression effacée (vos dépôts et vos fichiers restent). Tapez make.")
    return 0


def nouvel_atelier(identifiant: str) -> int:
    cible = ATELIERS / identifiant
    if not identifiant or not identifiant.replace("-", "").isalnum() or identifiant != identifiant.lower():
        print("Donnez un identifiant en minuscules avec des tirets : make nouvel-atelier ID=mon-sujet", file=sys.stderr)
        return 1
    if cible.exists():
        print(f"{identifiant} existe déjà.", file=sys.stderr)
        return 1
    shutil.copytree(ATELIERS / "_modele", cible)
    for f in cible.rglob("*"):
        if f.is_file():
            f.write_text(f.read_text(encoding="utf-8").replace("__IDENTIFIANT__", identifiant), encoding="utf-8")
    print(f"Créé : ateliers/{identifiant}. Ensuite : remplir atelier.toml, une ligne dans parcours.toml, "
          "make briques, make check. Le détail : CONTRIBUER.md")
    return 0


def principal() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("geste", nargs="?", default="suite")
    p.add_argument("--atelier", "-a", default="")
    p.add_argument("--parcours", "-p", default="")
    p.add_argument("--mode", "-m", default="")
    p.add_argument("--exercice", "-e", type=int)
    p.add_argument("--prive", action="store_true")
    p.add_argument("--appliquer", action="store_true")
    o = p.parse_args()
    if o.geste in ("creer", "corrige", "nettoyer"):
        import depot

        a = atelier(o.atelier)
        try:
            if o.geste == "creer":
                depot.creer(a, o.prive)
                print("\nReco → make")
            elif o.geste == "corrige":
                depot.corrige(a, o.appliquer)
            else:
                depot.nettoyer(a)
        except depot.ErreurGh as e:
            print(f"Échec : {e}", file=sys.stderr)
            return 1
        except (EOFError, KeyboardInterrupt):
            print("\nRien n'a été confirmé.", file=sys.stderr)
            return 1
        return 0
    if o.geste == "verifier":
        from verif import verifier

        return verifier(atelier(o.atelier), o.exercice)
    if o.geste == "runner":
        import depot

        a = atelier(o.atelier)
        print(depot.depot_de(a, depot.compte()))
        return 0
    gestes = {"suite": suite, "oublier": oublier, "parcours": lambda: choisir(o.parcours),
              "suivant": suivant, "mode": lambda: changer_de_mode(o.mode), "pas-a-pas": lambda: pas_a_pas(o.atelier, o.exercice),
              "fait": lambda: fait(o.atelier), "nouvel-atelier": lambda: nouvel_atelier(o.atelier)}
    return gestes[o.geste]()


if __name__ == "__main__":
    raise SystemExit(principal())
