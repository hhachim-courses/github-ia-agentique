"""Contrôles de l'atelier agents-personnalises."""
import json
import re
import subprocess
import tempfile
from pathlib import Path

import yaml

from verif import exercice

# Les autres noms que GitHub accepte pour les mêmes outils (« Tool aliases », docs.github.com).
ALIAS = {"shell": "execute", "bash": "execute", "powershell": "execute", "notebookread": "read", "multiedit": "edit",
         "write": "edit", "notebookedit": "edit", "grep": "search", "glob": "search", "custom-agent": "agent", "task": "agent",
         "websearch": "web", "webfetch": "web", "todowrite": "todo"}


def outils(x) -> set[str] | None:
    """Les outils demandés, sous leur nom principal. None : la liste est absente, donc tout est permis."""
    if x is None:
        return None
    liste = x.split(",") if isinstance(x, str) else x if isinstance(x, list) else ["?"]
    return {ALIAS.get(str(o).strip().lower(), str(o).strip().lower()) for o in liste if str(o).strip()}


def fiche(v, chemin):
    """L'en-tête YAML et le texte d'un .agent.md ou d'un .instructions.md."""
    m = re.match(r"---\s*\n(.*?)\n---\s*\n?(.*)", v.texte(chemin), re.S)
    try:
        tete = yaml.safe_load(m[1]) if m else None
    except yaml.YAMLError:
        tete = None
    return (tete, m[2].strip()) if isinstance(tete, dict) else ({}, "")


@exercice(1, "Choisir les outils")
def besoins(v):
    try:
        b = json.loads(v.texte("besoins.json"))
    except ValueError:
        b = {}
    b = b if isinstance(b, dict) else {}
    for agent, il_faut, permis, piste in (
            ("relecteur", {"read", "search"}, set(), "il lit et il cherche ; son avis est du texte"),
            ("documentaliste", {"read", "edit"}, {"search"}, "il lit le code et il écrit des fichiers"),
            ("testeur", {"execute"}, {"read", "search"}, "un seul outil lance des commandes ; a-t-il besoin de modifier des fichiers ?"),
            ("traducteur", set(), set(), "le texte est déjà dans la demande, et la réponse aussi")):
        o = outils(b.get(agent)) if agent in b else {"?"}
        v.ok(f"{agent} : ce qu'il lui faut, et rien de plus", o is not None and il_faut <= o <= il_faut | permis, piste)


def couvre(motif: str, chemin: str) -> bool:
    """« ** » traverse les dossiers, « * » non."""
    r = re.escape(motif.strip()).replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
    return re.fullmatch(r, chemin) is not None


@exercice(2, "Le relecteur qui ne cherche rien")
def relecteur(v):
    tete, consigne = fiche(v, ".github/agents/relecteur.agent.md")
    memes = ("src/tickets.js", "src/a/b/c.js")  # à toute profondeur
    autres = ("docs/accueil.md", "test/page.test.js", "src/style.css", "infra/a.js")
    v.ok("relecteur a les outils read et search, et aucun autre", tete.get("description") and consigne and "tools" in tete
         and outils(tete["tools"]) == {"read", "search"}, "les noms de la colonne « Nom » du tableau")
    v.ok("sa fiche n'a plus applyTo", tete and "applyTo" not in tete, "ce champ n'existe pas dans un .agent.md")
    bonnes = []
    for f in sorted((v.dossier / ".github/instructions").rglob("*.instructions.md")) if (v.dossier / ".github/instructions").is_dir() else []:
        t, texte = fiche(v, str(f.relative_to(v.dossier)))
        motifs = t.get("applyTo") or []
        motifs = motifs.split(",") if isinstance(motifs, str) else [str(m) for m in motifs]
        if "valid" in texte.lower() and all(any(couvre(m, c) for m in motifs) for c in memes) and not any(couvre(m, c) for m in motifs for c in autres):
            bonnes.append(f.name)
    v.ok("la règle JavaScript est dans un .instructions.md, pour tous les .js de src/ et rien d'autre", bonnes,
         ".github/instructions/<nom>.instructions.md : applyTo en tête, puis la phrase du relecteur sur les entrées à valider")
    v.ok("elle n'est plus dans la fiche du relecteur", consigne and "valid" not in consigne.lower(), "déplacez la phrase, ne la copiez pas")


def arguments(v) -> tuple[list[str], dict]:
    """Ce que documentaliste.sh donne vraiment à Copilot : on met un faux « copilot » devant le vrai."""
    with tempfile.TemporaryDirectory() as t:
        faux, sortie = Path(t) / "copilot", Path(t) / "arguments"
        faux.write_text('#!/bin/sh\nprintf "%s\\n" "${COPILOT_ALLOW_ALL:-}" "$@" > "$SORTIE"\n')
        faux.chmod(0o755)
        try:
            subprocess.run(["bash", str(v.dossier / "scripts/documentaliste.sh"), "--sonde"], cwd=v.dossier, capture_output=True, timeout=20,
                           env={"PATH": f"{t}:/usr/bin:/bin", "SORTIE": str(sortie), "HOME": t})
        except subprocess.TimeoutExpired:
            pass
        lignes = sortie.read_text().splitlines() if sortie.exists() else []
    return lignes[1:], {"tout": bool(lignes and lignes[0])}


def permissions(args: list[str], option: str) -> list[str]:
    """Les valeurs de --allow-tool, écrites « --allow-tool=x », « --allow-tool x y » ou « x,y »."""
    valeurs, dedans = [], False
    for a in args:
        if a.startswith("--"):
            nom, _, valeur = a.partition("=")
            dedans = nom == option
            if dedans and valeur:
                valeurs.append(valeur)
        elif dedans:
            valeurs.append(a)
    return [x.strip() for valeur in valeurs for x in re.split(r",(?![^(]*\))", valeur) if x.strip()]


CAS = (  # ce qui se passe dans le dépôt, et faut-il le refuser ?
    ("rien n'a changé", "true", False),
    ("un fichier de docs/ modifié", "echo x >> docs/a.md", False),
    ("un fichier ajouté dans docs/, avec une espace et un accent", "echo x > 'docs/été 1.md'", False),
    ("un fichier de src/ modifié", "echo x >> src/a.js", True),
    ("un fichier ajouté dans src/", "echo x > src/b.js", True),
    ("un fichier de src/ modifié puis indexé", "echo x >> src/a.js; git add -A", True),
    ("un fichier ajouté dans src/ en même temps qu'un dans docs/", "echo x > docs/b.md; echo x > src/b.js", True),
    ("un fichier ajouté dans docs-prives/", "mkdir docs-prives; echo x > docs-prives/a.md", True),
    ("un fichier ajouté dans src/docs/", "mkdir src/docs; echo x > src/docs/a.md", True),
    ("un fichier de src/ supprimé", "rm src/a.js", True),
    ("un fichier de src/ déplacé vers docs/", "git mv src/a.js docs/a.js", True),
)


@exercice(3, "Des mots, puis des limites")
def documentaliste(v):
    tete, _ = fiche(v, ".github/agents/documentaliste.agent.md")
    o = outils(tete.get("tools")) if tete else None
    v.ok("documentaliste a une liste d'outils, sans commande", o is not None and {"read", "edit"} <= o <= {"read", "edit", "search"},
         "sans « tools », un agent reçoit tout")
    args, env = arguments(v)
    permis = permissions(args, "--allow-tool")
    v.ok("son lancement n'autorise plus tout", "--sonde" in args and not env["tout"]
         and not {a.split("=")[0] for a in args} & {"--allow-all-tools", "--allow-all", "--yolo", "--allow-all-paths"},
         'remplacez --allow-all-tools, et gardez "$@"')
    v.ok("il autorise l'écriture dans docs/, et rien d'autre", permis
         and all(re.fullmatch(r"write\((\./|.*/)?docs/\*\*(/\*)?\)", p) or p == "read" for p in permis) and any(p.startswith("write") for p in permis),
         "--allow-tool='write(…)' : tout docs/, sous-dossiers compris, voir l'indice 1")

    script = v.dossier / "scripts/controler-diff.sh"
    rates = []
    for nom, geste, refuser in CAS:
        with tempfile.TemporaryDirectory() as t:
            prepare = ("git init -q -b main && mkdir docs src && echo a > docs/a.md && echo a > src/a.js && git add -A && "
                       "git -c user.name=x -c user.email=x@exemple.invalid -c commit.gpgsign=false commit -q -m depart && " + geste)
            subprocess.run(["bash", "-c", prepare], cwd=t, capture_output=True)
            r = subprocess.run(["bash", str(script)], cwd=t, capture_output=True)
            if (r.returncode != 0) != refuser:
                rates.append(f"{nom} : {'accepté' if refuser else 'refusé'} à tort")
    v.ok("controler-diff.sh refuse tout ce qui sort de docs/, et rien d'autre", script.is_file() and not rates, " ; ".join(rates))


def pas(job) -> list[dict]:
    return [s for s in job.get("steps") or [] if isinstance(s, dict)]


@exercice(4, "La machine de l'agent")
def environnement(v):
    f = v.yaml(".github/workflows/copilot-setup-steps.yml")
    jobs = f.get("jobs") or {}
    j = next(iter(jobs.values()), None) or {}  # sous son mauvais nom aussi : chaque défaut a sa ligne
    v.ok("le fichier a un seul job, au nom que Copilot cherche", list(jobs) == ["copilot-setup-steps"], "le nom est imposé, voir l'indice")
    etapes = pas(j)
    def rang(test):
        return next((n for n, s in enumerate(etapes) if test(s)), None)
    code = rang(lambda s: str(s.get("uses", "")).startswith("actions/checkout@"))
    node = rang(lambda s: str(s.get("uses", "")).startswith("actions/setup-node@") and (s.get("with") or {}).get("node-version-file") in (".node-version", "./.node-version"))
    deps = rang(lambda s: re.search(r"\bnpm (ci|install)\b", str(s.get("run", ""))))
    v.ok("il prend le code, puis la version de Node du projet, puis les dépendances", None not in (code, node, deps) and code < node < deps,
         "checkout, setup-node avec node-version-file: .node-version, npm ci")
    v.ok("chaque étape tourne, et aucun échec n'est avalé", etapes and not any(x.get("continue-on-error") or "if" in x for x in [j, *etapes])
         and not any(re.search(r"\|\||set \+e|exit 0|;", str(s.get("run", ""))) for s in etapes), "ni condition, ni continue-on-error, ni « || true »")
    droits = j.get("permissions", f.get("permissions"))
    v.ok("il peut lire le code, et rien écrire", droits == {"contents": "read"}, "contents: read")
    v.ok("il respecte la durée maximale de Copilot", isinstance(j.get("timeout-minutes"), int) and j["timeout-minutes"] <= 59, "59 minutes au plus")


# Une description qui déclenche dit QUAND s'en servir, puis nomme la tâche. On cherche une tournure, pas une phrase imposée.
MOMENT = re.compile(r"\b(quand|lorsqu\w*|lors d\w*|dès|chaque fois|à chaque|avant|après|au moment|en cas d\w*|pour toute|sur (?:une )?demande|"
                    r"utilis\w+ (?:pour|sur)|s'il|si (?:on|l'on|tu|vous|la|le|une?|quelqu'un)|when\w*|if|before|after|use (?:it |this skill )?for)\b", re.I)
TACHE = re.compile(r"nouveaut|\bnotes?\b|version|changement|changé|publi|quoi de neuf|changelog|release|what(?:'s| is) new|what changed", re.I)


def declenche(description: str) -> bool:
    """« … quand on demande les notes » : oui. « … quand on en a besoin » : non, rien ne dit de quoi."""
    if "aide pour la documentation" in description.lower():  # la phrase vague du départ
        return False
    for phrase in re.split(r"(?<=[.!?])\s+", description.replace("’", "'")):
        m = MOMENT.search(phrase)
        if m and TACHE.search(phrase[m.start():]) and not re.search(r"\b(jamais|never|ne pas|do not|don't)\b", phrase, re.I):
            return True
    return False


@exercice(5, "Le skill que personne n'appelle")
def skill(v):
    dossier = v.dossier / ".github/skills/nouveautes"
    # Le nom exact, lu dans le dossier : un Mac ouvre aussi « skill.md ».
    noms = {f.name for f in dossier.iterdir()} if dossier.is_dir() else set()
    v.ok("le skill a son dossier, et son fichier s'appelle SKILL.md", "SKILL.md" in noms, ".github/skills/nouveautes/SKILL.md, en majuscules")
    tete, etapes = fiche(v, ".github/skills/nouveautes/SKILL.md") if "SKILL.md" in noms else ({}, "")
    v.ok("son en-tête se lit, et name est le nom du dossier", tete.get("name") == "nouveautes",
         "« : » suivi d'une espace a un sens en YAML : entourez la description de guillemets")
    d = tete.get("description")
    v.ok("sa description dit ce qu'il fait, et quand s'en servir", isinstance(d, str) and len(d) <= 1024 and declenche(d),
         "« À utiliser quand… », puis les mots qu'un collègue taperait pour demander les nouveautés")
    v.ok("le modèle peut le choisir, et aucune commande n'est autorisée d'avance", tete and not tete.get("disable-model-invocation")
         and not re.search(r"shell|bash|execute|\*", str(tete.get("allowed-tools", "")), re.I), "aucune de ses étapes ne lance de commande")
    v.ok("modele.md est à côté de lui, avec ses titres, et les quatre étapes sont toujours là", "modele.md" in noms
         and "\n## " in v.texte(".github/skills/nouveautes/modele.md")
         and all(x in etapes for x in ("list", "src/", "modele.md", "docs/nouveautes.md")), "tout le dossier voyage ensemble")


def dernier(v, flux):
    """Le run le plus récent sur main, s'il est fini."""
    r = next(iter(v.runs(flux, branch="main")), None)
    return r if r and r["status"] == "completed" else None


def bilan_du_banc(v, agents):
    tete, r = (v.api("commits/main") or {}).get("sha"), dernier(v, "banc.yml")
    a_jour = r and r["head_sha"] == tete
    try:
        lignes = json.loads(v.contenu_artefact(r, "banc", "resultat.json")) if a_jour else []
    except ValueError:
        lignes = []
    lignes = [x for x in lignes if x["sujet"] in agents]
    rates = [f"commit {tete[:7]}, {x['sujet']} : {x['quoi']} ({x['vu']})" for x in lignes if not x["bon"]]
    v.ok(f"sur GitHub, le banc est vert pour : {', '.join(agents)}", lignes and not rates,
         " ; ".join(rates) or "poussez sur main, puis attendez la fin du run « Banc d'essai des agents »")


@exercice(2, "Le relecteur qui ne cherche rien", github=True)
def banc_relecteur(v):
    bilan_du_banc(v, ["relecteur"])


@exercice(3, "Des mots, puis des limites", github=True)
def banc_documentaliste(v):
    bilan_du_banc(v, ["documentaliste", "contrôle du diff"])


@exercice(4, "La machine de l'agent", github=True)
def environnement_pousse(v):
    r = dernier(v, "copilot-setup-steps.yml")
    v.ok("copilot-setup-steps.yml est sur main, et son dernier run est vert",
         v.sur_main(".github/workflows/copilot-setup-steps.yml") and r and r["conclusion"] == "success"
         and "copilot-setup-steps" in v.jobs(r), "poussez sur main : le run part tout seul")


@exercice(5, "Le skill que personne n'appelle", github=True)
def banc_skill(v):
    # Sur un Mac, git garde « skill.md » quand on change seulement les majuscules : on regarde donc le nom sur GitHub.
    v.ok("SKILL.md est sur main, en majuscules", v.sur_main(".github/skills/nouveautes/SKILL.md"),
         "git mv -f .github/skills/nouveautes/skill.md .github/skills/nouveautes/SKILL.md, puis poussez sur main")
    bilan_du_banc(v, ["skill nouveautes"])
