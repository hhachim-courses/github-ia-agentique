"""Contrôles de l'atelier projet-final. Les scripts sont joués, pas seulement lus."""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from verif import exercice

AGENTS, AVIS, PRODUCTION = (f".github/workflows/{x}.yml" for x in ("agents", "avis", "production"))
CONFIG, LANCEUR = ".github/modeles.json", "scripts/agent.sh"
ROLES = ("trieur", "planificateur", "codeur", "relecteur")
NOM = re.compile(r"\b(claude|gpt|gemini|grok)-[a-z0-9.-]*\d", re.I)  # un nom de modèle


# ---------- lire ----------
def en_json(texte: str):
    try:
        return json.loads(texte)
    except ValueError:
        return None


def config(v) -> dict:
    c = en_json(v.texte(CONFIG))
    return c if isinstance(c, dict) else {}


def modele(v, role) -> str:
    x = config(v).get(role)
    return str(x.get("modele") or "") if isinstance(x, dict) else ""


def retires(v) -> list:
    return en_json(v.texte("simulation/retires.json")) or []


def jobs(v, chemin) -> dict:
    j = v.yaml(chemin).get("jobs")
    return {k: x for k, x in j.items() if isinstance(x, dict)} if isinstance(j, dict) else {}


def etapes(job) -> list[dict]:
    return [s for s in job.get("steps") or [] if isinstance(s, dict)]


def ecritures(flux, job) -> set[str]:
    """Ce que le jeton de ce job peut écrire. Sans bloc « permissions », on ne sait pas : on le dit."""
    p = job.get("permissions", flux.get("permissions"))
    if not isinstance(p, dict):
        return {"tout"} if p != "read-all" else set()
    return {k for k, x in p.items() if x == "write"}


def role_de(etape) -> str | None:
    m = re.search(r"agent\.sh[\"']?\s+[\"']?([a-z]+)", str(etape.get("run", "")).replace("\\\n", " "))
    return m[1] if m else None


def utilise(etape, action) -> bool:
    return str(etape.get("uses", "")).startswith(f"actions/{action}@")


def avec_de(etape) -> dict:
    return etape.get("with") if isinstance(etape.get("with"), dict) else {}


def sans_jeton(etape) -> bool:
    return str(avec_de(etape).get("persist-credentials")).lower() == "false"


def environnement_de(flux, job, etape) -> dict:
    """Les variables que reçoit une étape : celles du workflow, du job, puis les siennes."""
    return {k: str(x) for d in (flux, job, etape) if isinstance(d.get("env"), dict) for k, x in d["env"].items()}


def variable(valeur: str) -> str:
    """« ${{ vars['X'] || '' }} » et « ${{ vars.X }} » disent la même chose : rend « vars.X »."""
    x = re.sub(r"\s|^\$\{\{|\}\}$", "", valeur.strip())
    return re.sub(r"\['(\w+)'\]", r".\1", re.sub(r"\|\|''$", "", x))


def environnement(job) -> str:
    e = job.get("environment")
    return str(e.get("name") if isinstance(e, dict) else e or "")


# ---------- jouer agent.sh ----------
def lancer(v, role: str, variable: str = "", cfg: dict | None = None) -> tuple[int, list[str] | None, str]:
    """Joue agent.sh devant un faux « copilot » qui note ce qu'on lui demande. Rend (code de sortie, arguments ou None, réponse)."""
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        depot, bac = t / "depot", t / "bin"
        shutil.copytree(v.dossier, depot, ignore=shutil.ignore_patterns(".git", "node_modules"))
        bac.mkdir()
        if cfg is not None:
            (depot / CONFIG).write_text(json.dumps(cfg), encoding="utf-8")
        for nom, texte in (("copilot", '#!/bin/sh\nfor a in "$@"; do printf "%s\\0" "$a"; done > "$SORTIE"\necho bien-recu\n'), ("npm", "#!/bin/sh\nexit 1\n")):
            (bac / nom).write_text(texte)
            (bac / nom).chmod(0o755)
        (t / "demande").write_text("essai")
        outils = [str(Path(x).parent) for x in map(shutil.which, ("jq", "node")) if x]
        env = {"PATH": ":".join([str(bac), *outils, "/usr/bin", "/bin"]), "HOME": str(t), "RUNNER_TEMP": str(t), "SORTIE": str(t / "vu"), "MOTEUR": "copilot", "MODELE": variable}
        try:
            code = subprocess.run(["bash", LANCEUR, role, str(t / "demande"), str(t / "reponse")], cwd=depot, env=env, capture_output=True, timeout=20).returncode
        except subprocess.TimeoutExpired:
            code = 1
        return (code, (t / "vu").read_text().split("\0")[:-1] if (t / "vu").exists() else None,
                (t / "reponse").read_text() if (t / "reponse").exists() else "")


def option(args: list[str] | None, nom: str) -> list[str]:
    """Les valeurs données à une option, « --x y » ou « --x=y »."""
    args = args or []
    return [args[i + 1] for i, a in enumerate(args[:-1]) if a == nom] + [a.split("=", 1)[1] for a in args if a.startswith(nom + "=")]


# ---------- 1 ----------
@exercice(1, "À chaque rôle son modèle")
def modeles(v):
    v.ok("modeles.json donne un modèle Claude aux quatre rôles", all(re.fullmatch(r"claude-[a-z]+-\d+(\.\d+)?(-[a-z]+)?", modele(v, r)) for r in ROLES), '"codeur": { "modele": "claude-…", "credits": … } ; la version s\'écrit avec un point')
    plafonds = [(config(v).get(r) or {}).get("credits") if isinstance(config(v).get(r), dict) else None for r in ROLES]
    v.ok("chaque rôle a un plafond de 30 crédits au moins", all(type(x) is int and x >= 30 for x in plafonds), "un nombre, sans guillemets ; Copilot CLI refuse moins de 30")
    v.ok("aucun de ces modèles n'est retiré", all(modele(v, r) and modele(v, r) not in retires(v) for r in ROLES), "simulation/retires.json, et la page des modèles de GitHub")
    v.ok("le trieur n'a pas le même modèle que le codeur", modele(v, "trieur") and modele(v, "trieur") != modele(v, "codeur"), "un tri est court et simple : le modèle le moins cher suffit")

    racines = [v.dossier / ".github", v.dossier / "scripts"]
    durs = sorted(str(f.relative_to(v.dossier)) for r in racines for f in r.rglob("*") if f.is_file() and str(f.relative_to(v.dossier)) != CONFIG
                  and (NOM.search(t := f.read_text(encoding="utf-8", errors="ignore")) or (f.name.endswith(".agent.md") and re.search(r"^model\s*:", t, re.M))))
    v.ok("aucun nom de modèle ailleurs : ni profil, ni script, ni workflow", not durs, ", ".join(durs))

    essai = {r: {"modele": f"modele-{r}", "credits": 42} for r in ROLES}
    vus = {r: lancer(v, r, cfg=essai) for r in ROLES}
    v.ok("agent.sh prend le modèle du rôle dans modeles.json", all(c == 0 and option(a, "--model") == [f"modele-{r}"] for r, (c, a, _) in vus.items()), "jq, avec le nom du rôle")
    v.ok("il prend aussi le plafond de crédits", all(option(a, "--max-ai-credits") == ["42"] for _, a, _ in vus.values()), "--max-ai-credits")
    v.ok("il garde le profil du rôle, la réponse et le fichier d'usage", all(option(a, "--agent") == [r] and "bien-recu" in rep and option(a, "--usage-output-file")[-1:] and option(a, "--usage-output-file")[-1].endswith(f"/usage-{r}.json")
         for r, (_, a, rep) in vus.items()), "ces lignes étaient déjà dans agent.sh : --agent, > \"$reponse\", --usage-output-file")
    vus = {r: lancer(v, r, variable="autre-modele", cfg=essai) for r in ROLES}
    v.ok("la variable MODELE, si elle n'est pas vide, passe devant", all(c == 0 and option(a, "--model") == ["autre-modele"] for c, a, _ in vus.values()), "${MODELE:-…}")
    vides = [lancer(v, "codeur", cfg=x) for x in ({}, {"codeur": {}}, {"codeur": {"modele": ""}})]
    v.ok("sans modèle, il s'arrête avant de lancer Copilot", all(c != 0 and a is None for c, a, _ in vides), "--model \"\" ne donne aucune erreur : Copilot prend un autre modèle")

    trouves, rates, prives = set(), [], []
    for chemin in (AGENTS, AVIS):
        flux = v.yaml(chemin)
        for job in jobs(v, chemin).values():
            for s in etapes(job):
                role = role_de(s)
                if role:
                    trouves.add(role)
                    env = environnement_de(flux, job, s)
                    if variable(env.get("MODELE", "")) != f"vars.MODELE_{role.upper()}":
                        rates.append(role)
                    if variable(env.get("MOTEUR", "")) != "vars.MOTEUR" or not re.fullmatch(r"github\.token|secrets\.\w+", variable(env.get("COPILOT_GITHUB_TOKEN", ""))):
                        prives.append(role)
    v.ok("chaque étape reçoit la variable de son rôle", trouves == set(ROLES) and not rates, "MODELE: ${{ vars.MODELE_… }} ; à revoir : " + ", ".join(rates or sorted(set(ROLES) - trouves)))
    v.ok("elle garde aussi MOTEUR et COPILOT_GITHUB_TOKEN", trouves and not prives, "sans eux, pas de vrai modèle ; à revoir : " + ", ".join(prives))
    regles = v.texte(".github/copilot-instructions.md").lower()
    v.ok("les règles du dépôt sont dans copilot-instructions.md", all(re.search(x, regles) for x in ("français", "dépendance|paquet", "test/", "npm test", "valid|échapp")), "les quatre règles de l'énoncé")


# ---------- 2 ----------
@exercice(2, "L'agent propose, un script écrit")
def separer(v):
    flux, js = v.yaml(AGENTS), jobs(v, AGENTS)
    avec = {n: j for n, j in js.items() if any(role_de(s) for s in etapes(j))}
    trop = [f"{n} : {', '.join(sorted(ecritures(flux, j) - {'copilot-requests'}))}" for n, j in avec.items() if ecritures(flux, j) - {"copilot-requests"}]
    v.ok("aucun job où tourne un agent ne peut écrire sur GitHub", len(avec) == 3 and not trop, " ; ".join(trop) or "trois jobs lancent un agent : tri, plan et code")
    sans = [n for n, j in avec.items() if "copilot-requests" not in ecritures(flux, j)]
    v.ok("ces jobs peuvent appeler un modèle", avec and not sans, "copilot-requests: write ; à revoir : " + ", ".join(sans))
    juge = [(v.yaml(AVIS), j) for j in jobs(v, AVIS).values() if any(role_de(s) for s in etapes(j))]
    v.ok("dans avis.yml non plus, et l'avis n'est jamais une approbation", juge and all(ecritures(f, j) == {"copilot-requests"} for f, j in juge)
         and "--approve" not in v.texte(AVIS) and "--comment" in v.texte(AVIS), "ces lignes étaient déjà bonnes : le job relire n'écrit pas, le job publier utilise --comment")
    garde = [n for n, j in avec.items() for s in etapes(j) if utilise(s, "checkout") and not sans_jeton(s)]
    v.ok("le checkout de ces jobs n'y laisse pas le jeton", avec and not garde, "persist-credentials: false ; à revoir : " + ", ".join(garde))

    ouvre = {n: j for n, j in js.items() if any("ouvrir-pr.sh" in str(s.get("run", "")) for s in etapes(j))}
    n, o = next(iter(ouvre.items()), ("", {}))
    v.ok("un job sans agent ouvre la PR", len(ouvre) == 1 and n not in avec, "un nouveau job, après code")
    v.ok("il a les deux droits qu'il lui faut, et eux seuls", n not in avec and ecritures(flux, o) == {"contents", "pull-requests"}, "contents et pull-requests")
    code = next((k for k, j in avec.items() if any(role_de(s) == "codeur" for s in etapes(j))), "")
    planifie = next((k for k, j in avec.items() if any(role_de(s) == "planificateur" for s in etapes(j))), "")
    c = js.get(code, {})
    besoins = lambda j: [j["needs"]] if isinstance(j.get("needs"), str) else j.get("needs") or []  # noqa: E731
    recus = [avec_de(s) for s in etapes(o) if utilise(s, "download-artifact")]
    v.ok("il attend le job code, et reçoit le plan et le changement", code and code in besoins(o) and "always()" not in str(o.get("if"))
         and ({w.get("name") for w in recus} >= {"plan", "changement"} or any(not w.get("name") and str(w.get("merge-multiple")).lower() == "true" for w in recus)), "needs, puis deux download-artifact")
    pr = next((s for s in etapes(o) if "ouvrir-pr.sh" in str(s.get("run", ""))), {})
    temporaire = bool(re.search(r"RUNNER_TEMP|runner\.temp", str(pr.get("run"))))
    v.ok("il trouve ces fichiers là où le script les cherche", recus and all(("runner.temp" in str(w.get("path"))) == temporaire for w in recus), "path: ${{ runner.temp }} sur chaque download-artifact")
    v.ok("il peut pousser la branche et ouvrir la PR", any(utilise(s, "checkout") and not sans_jeton(s) for s in etapes(o)) and environnement_de(flux, o, pr).get("GH_TOKEN"),
         "ici, un checkout qui garde son jeton, et GH_TOKEN sur l'étape")
    depose = [avec_de(s) for s in etapes(c) if utilise(s, "upload-artifact")]
    v.ok("le job code dépose son changement", any(w.get("name") == "changement" and ".patch" in str(w.get("path")) for w in depose) and "git diff" in str([s.get("run") for s in etapes(c)]), "git add -A, git diff --cached, puis upload-artifact avec name: changement")
    v.ok("le job code attend le plan, puis l'accord d'une personne", planifie and planifie in besoins(c) and environnement(c) == "plan-approuve", "needs: plan et environment: plan-approuve")
    v.ok("une simple question s'arrête toujours après le tri", "question" in str(js.get(planifie, {}).get("if")), "le if: du job plan")

    joues = {r: lancer(v, r, variable="x")[1] for r in ROLES}
    permis = {r: sorted(x.strip() for p in option(a, "--allow-tool") for x in re.split(r",(?![^(]*\))", p) if x.strip()) for r, a in joues.items()}
    partout = v.texte(AGENTS) + v.texte(AVIS) + v.texte(LANCEUR)
    large = "COPILOT_ALLOW_ALL" in partout or any({x.split("=")[0] for x in a or []} & {"--allow-all-tools", "--allow-all", "--yolo", "--allow-all-paths"} for a in joues.values())
    v.ok("le codeur n'écrit que dans src/ et test/, sans terminal", joues["codeur"] and not large and permis["codeur"] == ["write(src/**)", "write(test/**)"], "--allow-tool='write(…), write(…)'")
    v.ok("les trois autres rôles n'ont aucune permission", all(joues[r] and not permis[r] for r in ROLES if r != "codeur") and not large, "ils lisent et répondent : rien à ajouter")


def preuve(v, run, artefact, role) -> str:
    """Le modèle qui a vraiment servi, d'après le fichier d'usage écrit par Copilot CLI."""
    u = en_json(v.contenu_artefact(run, artefact, f"usage-{role}.json")) if run else None
    return ", ".join(u.get("modelMetrics", {})) if isinstance(u, dict) else ""


def relecteur_exige(v, nom) -> bool:
    return any(r.get("type") == "required_reviewers" for r in (v.api(f"environments/{nom}") or {}).get("protection_rules", []))


def approuve_par(v, run, environnement) -> bool:
    return bool(run) and any(x["state"] == "approved" and x["user"]["login"] == v.login and any(e["name"] == environnement for e in x["environments"])
                             for x in v.api(f"actions/runs/{run['id']}/approvals") or [])


def prs_agent(v, etat) -> list[dict]:
    return [p for p in v.api(f"pulls?state={etat}&per_page=50") or [] if p["head"]["ref"].startswith("agent/issue-1-") and p["user"]["login"] == "github-actions[bot]"]


@exercice(2, "L'agent propose, un script écrit", github=True)
def en_route(v):
    v.ok("vos fichiers sont sur main", all(v.sur_main(f) for f in (CONFIG, LANCEUR, AGENTS, AVIS)), "committez et poussez")
    v.ok("l'environnement plan-approuve a un relecteur", relecteur_exige(v, "plan-approuve"), "sans lui, GitHub crée l'environnement et n'attend personne")
    run = next((r for r in v.runs("agents.yml") if r["display_title"] == "Issue 1"), None)
    v.ok("le dernier run sur l'issue 1 est vert", run and run["conclusion"] == "success", "gh workflow run agents.yml -f issue=1")
    v.ok("vous avez approuvé son plan", approuve_par(v, run, "plan-approuve"), "page du run, Review deployments")
    vus = {r: preuve(v, run, a, r) for r, a in (("trieur", "tri"), ("planificateur", "plan"), ("codeur", "changement"))}
    v.ok("trois rôles ont demandé un modèle Claude, pas tous le même", all(x.startswith("claude-") for x in vus.values()) and len(set(vus.values())) > 1,
         "fichiers usage-*.json du run : " + ", ".join(f"{k} {x or 'rien'}" for k, x in vus.items()))
    v.ok("une PR de github-actions[bot] répond à l'issue 1", prs_agent(v, "all"), "gh pr list --state all")


# ---------- 3 ----------
@exercice(3, "La production et son secret")
def production(v):
    flux, j = v.yaml(PRODUCTION), jobs(v, PRODUCTION)
    d = next((x for x in j.values() if "deployer.mjs" in str(x.get("steps"))), {})
    v.ok("le déploiement passe par l'environnement production", environnement(d) == "production", "environment")
    c = d.get("concurrency") or flux.get("concurrency") or {}
    c = c if isinstance(c, dict) else {"group": c}
    v.ok("deux déploiements ne se croisent pas, et aucun n'est coupé en route", c.get("group") and not re.search(r"github\.(sha|run_|event)", str(c["group"])) and not c.get("cancel-in-progress"), "concurrency : un groupe fixe")
    ailleurs = [f.name for f in (v.dossier / ".github/workflows").glob("*.y*ml") if f.name != "production.yml" and "CLE_DEPLOIEMENT" in f.read_text(encoding="utf-8")]
    ailleurs += [f"production.yml, job {n}" for n, x in j.items() if environnement(x) != "production" and "CLE_DEPLOIEMENT" in str(x)]
    v.ok("la clé n'est lue que derrière cet environnement", d and "secrets.CLE_DEPLOIEMENT" in str(d) and not ailleurs, ", ".join(ailleurs) or "CLE_DEPLOIEMENT: ${{ secrets.CLE_DEPLOIEMENT }}, sur l'étape qui déploie")


@exercice(3, "La production et son secret", github=True)
def production_reglee(v):
    v.ok("production.yml est sur main", v.sur_main(PRODUCTION), "committez et poussez")
    v.ok("l'environnement production a un relecteur", relecteur_exige(v, "production"), "comme plan-approuve")
    regles = [b["name"] for b in (v.api("environments/production/deployment-branch-policies") or {}).get("branch_policies", [])]
    politique = (v.api("environments/production") or {}).get("deployment_branch_policy") or {}
    v.ok("seule la branche main peut y déployer", regles == ["main"] and politique.get("custom_branch_policies"), "deployment-branch-policies")
    noms = lambda chemin: {s["name"] for s in (v.api(chemin) or {}).get("secrets", [])}  # noqa: E731
    v.ok("la clé est un secret de l'environnement", "CLE_DEPLOIEMENT" in noms("environments/production/secrets"), "gh secret set CLE_DEPLOIEMENT --env production")
    v.ok("elle n'est pas aussi un secret du dépôt", v.api("actions/secrets") is not None and "CLE_DEPLOIEMENT" not in noms("actions/secrets"), "gh secret delete CLE_DEPLOIEMENT : tout job pourrait la lire")


# ---------- 4 ----------
def une_approbation(pr: dict) -> bool:
    x = pr.get("required_approving_review_count")
    return type(x) is int and x >= 1


def portes(regles: list) -> tuple[dict, set]:
    """Les réglages « pull_request » et les contrôles exigés, d'une liste de règles."""
    pr, controles = {}, set()
    for r in regles:
        p = r.get("parameters") or {}
        if r.get("type") == "pull_request":
            pr = p
        elif r.get("type") == "required_status_checks":
            controles |= {c.get("context") for c in p.get("required_status_checks") or []}
    return pr, controles


@exercice(4, "Jusqu'en production")
def porte(v):
    r = en_json(v.texte("rulesets/main.json")) or {}
    pr, controles = portes(r.get("rules") or [])
    v.ok("main exige les deux contrôles", controles == {"tests", "plan-respecte"}, "les noms des jobs de ci.yml ; l'avis de l'agent n'en est pas un")
    v.ok("main exige l'approbation d'une personne", une_approbation(pr), "une règle pull_request")
    v.ok("la règle pull_request a ses cinq réglages", all(type(pr.get(k)) is bool for k in ("dismiss_stale_reviews_on_push", "require_code_owner_review", "require_last_push_approval", "required_review_thread_resolution")), "GitHub les veut tous : true ou false")
    v.ok("un commit de plus annule l'approbation", pr.get("dismiss_stale_reviews_on_push") and pr.get("require_last_push_approval"), "dismiss_stale_reviews_on_push, require_last_push_approval")
    noms = ((r.get("conditions") or {}).get("ref_name") or {})
    v.ok("le ruleset vise main, et interdit toujours de la supprimer ou de la réécrire", set(noms.get("include") or []) & {"~DEFAULT_BRANCH", "~ALL", "refs/heads/main"} and not noms.get("exclude")
         and {"deletion", "non_fast_forward"} <= {x.get("type") for x in r.get("rules") or []}, "ces lignes étaient déjà dans le fichier")
    v.ok("personne ne passe à côté, et la règle est active", r.get("bypass_actors") == [] and r.get("enforcement") == "active", "bypass_actors")


@exercice(4, "Jusqu'en production", github=True)
def livre(v):
    if not (v.api("") or {}).get("private"):
        pr, controles = portes(v.api("rules/branches/main") or [])
        v.ok("les portes sont posées sur GitHub", {"tests", "plan-respecte"} <= controles and une_approbation(pr), "gh api … /rulesets --input rulesets/main.json")
        v.ok("aucun ruleset ne laisse passer quelqu'un", all((v.api(f"rulesets/{r['id']}") or {}).get("bypass_actors") == [] for r in v.api("rulesets") or [{"id": 0}]), "bypass_actors")
    p = next((p for p in prs_agent(v, "closed") if p["merged_at"]), None)
    avis = v.api(f"pulls/{p['number']}/reviews") or [] if p else []
    v.ok("la PR de l'agent est fusionnée", p, "gh pr merge")
    v.ok("l'agent relecteur y a donné son avis", any(a["user"]["login"] == "github-actions[bot]" and a["state"] == "COMMENTED" for a in avis), "autorisez les workflows de la PR")
    v.ok("vous en avez approuvé le dernier commit", p and any(a["user"]["login"] == v.login and a["state"] == "APPROVED" and a["commit_id"] == p["head"]["sha"] for a in avis), "gh pr review --approve")
    run = next((r for r in v.runs("production.yml") if p and r["head_sha"] == p["merge_commit_sha"]), None)
    v.ok("ce commit est en production, avec votre accord", run and run["conclusion"] == "success" and approuve_par(v, run, "production") and "livraison" in v.artefacts(run), "le run Production attend une approbation")


# ---------- 5 ----------
def tri_rouge(v, run, essais) -> bool:
    """Le job tri a-t-il échoué, à l'un de ces essais ? « Re-run » garde le numéro du run et ajoute un essai."""
    return any(j["name"] == "tri" and j["conclusion"] == "failure" for n in essais
               for j in (v.api(f"actions/runs/{run['id']}/attempts/{n}/jobs?per_page=100") or {}).get("jobs", []))


@exercice(5, "Le modèle a disparu", github=True)
def remplacer(v):
    runs = [r for r in v.runs("agents.yml") if r["display_title"] == "Issue 2"]
    dernier = runs[0] if runs else None
    v.ok("un run sur l'issue 2 a échoué au tri", any(tri_rouge(v, r, range(1, r["run_attempt"] + (r is not dernier))) for r in runs), "un modèle retiré dans MODELE_TRIEUR")
    j = v.jobs(dernier) if dernier else {}
    v.ok("le dernier run sur l'issue 2 est vert, et s'est arrêté après le tri", dernier and dernier["conclusion"] == "success" and j.get("plan", {}).get("conclusion") == "skipped", "gh workflow run agents.yml -f issue=2")
    vu = preuve(v, dernier, "tri", "trieur")
    v.ok("un autre modèle que celui de modeles.json a servi", vu.startswith("claude-") and vu != modele(v, "trieur"), f"gh variable set MODELE_TRIEUR ; vu : {vu or 'rien'}")
    v.ok("sans toucher au code", v.sur_main(CONFIG) and v.sur_main(LANCEUR), "la variable suffit")
