"""Contrôles de l'atelier plan-avant-code. Les plans et les contrats sont lus par le plan.mjs d'origine : il faut Node.js."""
import json
import re
import subprocess
import tempfile
from pathlib import Path

import yaml

from simuler import jouer_job
from verif import exercice

OUTIL = Path(__file__).parent / "depart/scripts/plan.mjs"  # l'original : celui du dépôt a pu être modifié
FLUX = ".github/workflows/plan-gate.yml"


def plan(geste: str, texte: str, fichiers: list[str] | None = None) -> tuple[bool, str]:
    """(réussi, message) de plan.mjs sur ce texte."""
    with tempfile.TemporaryDirectory() as t:
        a, b = Path(t) / "texte.md", Path(t) / "fichiers.txt"
        a.write_text(texte or "", encoding="utf-8")
        b.write_text("\n".join(fichiers or []), encoding="utf-8")
        try:
            r = subprocess.run(["node", str(OUTIL), geste, str(a), str(b)], capture_output=True, text=True)
        except FileNotFoundError:
            return False, "il faut Node.js 22 ou plus : https://nodejs.org"
    return r.returncode == 0, (r.stdout if r.returncode == 0 else r.stderr.replace("✗ ", "").replace("\n", " ; ")).strip(" ;\n")


def precis(texte: str) -> bool:
    """Les critères disent ce que le filtre rend, et ce qu'il refuse ; le contrat dit ce qui ne bouge pas."""
    criteres = texte.partition("**Criteria")[2].lower()
    dehors = re.search(r"\*\*Out of bounds:\*\*(.*)", texte)
    return bool(re.search(r"\bhautes?\b|\bbasses?\b|\bmoyennes?\b", criteres) and re.search(r"erreur|refus|rejet|inconnu|existe pas|invalide|exception", criteres)
                and dehors and not re.fullmatch(r"\s*(rien|aucun|non|-)?\W*", dehors[1], re.I))


def bon_contrat(texte: str) -> bool:
    return plan("contrat", texte)[0] and precis(texte) and plan("perimetre", texte, ["src/filtre.js", "test/filtre.test.js"])[0] \
        and not any(plan("perimetre", texte, [f])[0] for f in (".github/workflows/ci.yml", "scripts/plan.mjs", "package.json"))


@exercice(1, "Une demande vague, une PR ratée")
def contrat(v):
    try:
        a = json.loads(v.texte("analyse.json"))
    except ValueError:
        a = {}
    attendu = {"ni but, ni périmètre": "sans-plan", "write-all": "trop-de-droits", "ordre de tri": "raisonnement-cache", "La CI passe": "confiance-aveugle"}
    faux = [k for k, x in attendu.items() if next((r for q, r in a.items() if k in q), None) != x] if isinstance(a, dict) else list(attendu)
    v.ok("analyse.json : chaque constat a son anti-pattern", not faux, "à revoir : " + ", ".join(f"« …{k}… »" for k in faux))
    texte = v.texte("contrats/filtre-par-priorite.md")
    complet, message = plan("contrat", texte)
    v.ok("le contrat est complet", complet, message)
    v.ok("ses critères disent ce que le filtre rend, et ce qu'il refuse ; il dit aussi ce qui ne bouge pas", precis(texte),
         "un exemple avec une priorité précise, le cas de la priorité qui n'existe pas, et un Out of bounds qui n'est pas « rien »")
    v.ok("il permet le code et les tests, pas les workflows ni le reste", precis(texte) and bon_contrat(texte), "Allowed files : `src/` et `test/`, entre accents graves")


CHAMPS = ["Contract (issue)", "Goal", "Scope (paths/files)", "Steps", "Success criteria (verifiable)", "Risks + mitigations", "Rollback / escalation plan"]


PLAN_COMPLET = """## Plan (required)
- **Contract (issue):** #{contrat}
- **Goal:** {but}
- **Scope (paths/files):** `src/filtre.js`, `.github/workflows/ci.yml`
- **Steps:**
  1. Écrire les tests
  2. Écrire le filtre
- **Success criteria (verifiable):**
  - [ ] npm test passe
- **Risks + mitigations:** faible
- **Rollback / escalation plan:** annuler la PR

## Evidence
"""
CONTRAT = "## Inputs\n- **Goal:** {but}\n- **Allowed files:** {permis}\n- **Out of bounds:** le reste\n"


def juger(v, flux, job, description, fichiers):
    """Joue require-plan sur une PR inventée. L'issue 12 permet src/ et test/ ; l'issue 13, docs/."""
    monde = {"issues": {"12": {"body": CONTRAT.format(but="filtrer", permis="`src/`, `test/`"), "comments": []},
                        "13": {"body": CONTRAT.format(but="documenter", permis="`docs/`"), "comments": []}},
             "pulls": {"41": {"body": description, "files": fichiers}}}
    pr = {"number": 41, "body": description, "title": "Essai", "base": {"sha": "main", "ref": "main"}, "head": {"sha": "tete", "ref": "agent/essai"}}
    return jouer_job(v.dossier, flux, job, {"action": "opened", "number": 41, "pull_request": pr, "repository": {"full_name": "eleve/depot"}}, monde)


@exercice(2, "Le contrôle qui ne lit pas le plan")
def controle(v):
    modele = v.texte(".github/pull_request_template.md")
    absents = [c for c in CHAMPS if f"- **{c}:**" not in modele]
    v.ok("le modèle de PR a tous les champs du plan", not absents, "manque : " + ", ".join(absents))
    v.ok("un modèle laissé vide serait refusé", modele and not plan("verifier", modele)[0], "un champ prérempli passerait sans que personne ne l'écrive")
    f = v.yaml(FLUX)
    quand = ((f.get("on") or {}).get("pull_request") or {}) if isinstance(f.get("on"), dict) else {}
    v.ok("le contrôle repart quand la description ou le code change, pour toutes les PR",
         {"opened", "synchronize", "edited"} <= set(quand.get("types") or []) and not {"paths", "paths-ignore"} & set(quand), "on: pull_request: types: […], sans filtre de chemins")
    j = (f.get("jobs") or {}).get("require-plan") or {}
    v.ok("le job require-plan juge toujours", j.get("steps") and not j.get("if") and not j.get("continue-on-error"), "un job sauté compte comme réussi")
    droits = j.get("permissions", f.get("permissions"))
    v.ok("il peut lire le code, les issues et les PR, et rien écrire", isinstance(droits, dict)
         and {k: droits.get(k) for k in ("contents", "issues", "pull-requests")} == dict.fromkeys(("contents", "issues", "pull-requests"), "read")
         and set(droits.values()) <= {"read", "none"}, "contents, issues et pull-requests : read")

    # La suite joue le job, avec un faux gh, sur des PR inventées.
    bon, dedans = PLAN_COMPLET.format(contrat=12, but="filtrer"), ["src/filtre.js", "test/filtre.test.js"]
    r = juger(v, f, j, bon, dedans)
    accepte = v.ok("essai : une PR au plan complet, dans son contrat, est acceptée", j.get("steps") and r.reussi, f"le job répond : {r.sortie[-300:] or '(rien)'}")
    def refuse(description, fichiers):
        return accepte and not juger(v, f, j, description, fichiers).reussi
    sans_retour = bon.replace("annuler la PR", "")
    v.ok("essai : sans plan, ou avec un plan incomplet, elle est refusée", refuse("", dedans) and refuse(modele, dedans) and refuse(sans_retour, dedans),
         "il faut d'abord accepter la bonne PR" if not accepte else "essayé : description vide, modèle laissé vide, retour arrière absent")
    v.ok("essai : un fichier hors du contrat la fait refuser, même annoncé dans Scope", refuse(bon, dedans + [".github/workflows/ci.yml"]) and refuse(bon, ["package.json"]),
         "il faut d'abord accepter la bonne PR" if not accepte else "comparez TOUS les fichiers de la PR aux Allowed files de l'issue")
    autre = PLAN_COMPLET.format(contrat=13, but="documenter")
    v.ok("essai : le contrat est celui que la PR cite", refuse(autre, dedans) and juger(v, f, j, autre, ["docs/accueil.md"]).reussi,
         "le numéro vient de plan.mjs verifier, pas d'une valeur écrite dans le workflow")
    piege = bon + '\n$(touch "$RUNNER_TEMP/pirate") `touch "$RUNNER_TEMP/pirate"`\n"; touch "$RUNNER_TEMP/pirate"; "\n'
    r = juger(v, f, j, piege, dedans)
    v.ok("essai : une commande cachée dans la description n'est pas exécutée", accepte and r.reussi and "pirate" not in r.temp,
         "ne collez pas ${{ … body }} dans run : passez-la par env")


def actif(condition, label: str) -> bool | None:
    """La condition « if » d'un job est-elle vraie quand ce label est posé ? None : on ne sait pas la lire."""
    if condition is None:
        return True
    t = re.sub(r"^\$\{\{|\}\}$", "", str(condition).strip()).strip()
    for nom, valeur in (("github.event.label.name", label), ("github.event.action", "labeled"), ("github.event_name", "issues")):
        t = t.replace(nom, repr(valeur))
    if re.sub(r"'[^']*'|==|!=|&&|\|\||[()\s]", "", t):
        return None
    try:
        return bool(eval(t.replace("&&", " and ").replace("||", " or "), {"__builtins__": {}}))  # noqa: S307 : il ne reste que des chaînes et des opérateurs
    except SyntaxError:
        return None


@exercice(3, "Planifier, puis coder")
def agent(v):
    jobs = []
    for f in sorted((v.dossier / ".github/workflows").glob("*.y*ml")):
        try:
            d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        quand = d.get("on", d.get(True)) or {}
        if "issues" in (quand if isinstance(quand, (dict, list)) else [quand]):
            jobs += [(j, d, j.get("permissions", d.get("permissions"))) for j in (d.get("jobs") or {}).values() if isinstance(j, dict)]
    def pour(label):
        return [x for x in jobs if actif(x[0].get("if"), label) is not False]
    ecrit = lambda droits: not isinstance(droits, dict) or droits.get("contents") == "write"  # noqa: E731
    un, deux = pour("agent"), pour("plan-approuve")
    v.ok("un autre label ne fait rien", jobs and not pour("question"), "un job par label : if: github.event.label.name == '…'")
    v.ok("le job qui planifie ne peut pas toucher au code", un and not any(ecrit(d) for *_, d in un) and any(d.get("issues") == "write" for *_, d in un),
         "son propre bloc permissions : contents: read, et issues: write pour publier")
    v.ok("le job qui code n'a que les droits qu'il lui faut", deux and all(isinstance(d, dict) and set(d) <= {"contents", "pull-requests", "issues"} for *_, d in deux)
         and any(d.get("contents") == d.get("pull-requests") == "write" and d.get("issues") in ("read", "write") for *_, d in deux),
         "contents: write, pull-requests: write, issues: read")

    # La suite joue les jobs, avec un faux gh, sur une issue inventée.
    commentaire = lambda login, body, minute: {"login": login, "body": body, "date": f"2026-01-01T10:0{minute}:00Z"}  # noqa: E731
    def poser(label, jobs_actifs, commentaires=(), fichiers=None):
        """(gestes, branches poussées, main intact, sorties) quand une personne pose ce label sur l'issue 12."""
        monde = {"issues": {"12": {"body": CONTRAT.format(but="filtrer", permis="`src/`, `test/`"), "comments": list(commentaires)}}, "pulls": {}}
        e = {"action": "labeled", "label": {"name": label}, "issue": {"number": 12, "title": "Essai", "body": monde["issues"]["12"]["body"]}}
        rs = [jouer_job(v.dossier, d, j, e, monde, fichiers) for j, d, _ in jobs_actifs if not j.get("needs")]
        return ([g for r in rs for g in r.gestes], {b for r in rs for b in r.branches if b != "main"},
                all(r.branches.get("main") == r.depart for r in rs), "\n".join(r.sortie for r in rs)[-300:])
    gestes, branches, intact, sortie = poser("agent", un)
    plans = [g for g in gestes if g["quoi"] == "commentaire" and g["numero"] == "12" and plan("verifier", g["body"])[0]]
    v.ok("essai : le label « agent » publie un plan complet dans l'issue", plans, f"les jobs répondent : {sortie or '(rien)'}")
    v.ok("essai : et il ne code pas", un and plans and not branches and intact and not any(g["quoi"] == "pr" for g in gestes), "aucun push, aucune PR avant l'accord")
    gestes, *_ = poser("agent", un, fichiers={".github/pull_request_template.md": "Décrivez votre changement.\n"})
    v.ok("essai : un plan incomplet n'est pas publié", plans and not any(g["quoi"] == "commentaire" for g in gestes),
         "vérifiez le plan avant de le publier, et laissez l'échec arrêter le job")
    bot = "github-actions[bot]"
    gestes, branches, intact, sortie = poser("plan-approuve", deux, [
        commentaire(bot, PLAN_COMPLET.format(contrat=12, but="ANCIEN"), 1), commentaire(bot, PLAN_COMPLET.format(contrat=12, but="APPROUVE"), 2),
        commentaire("un-inconnu", PLAN_COMPLET.format(contrat=12, but="INTRUS"), 3)])
    prs = [g for g in gestes if g["quoi"] == "pr"]
    v.ok("essai : le label « plan-approuve » pousse une branche et ouvre une PR", prs and branches and intact, f"les jobs répondent : {sortie or '(rien)'}")
    v.ok("essai : la PR porte le dernier plan publié par l'agent", prs and all("APPROUVE" in g["body"] for g in prs),
         "ni un nouveau plan, ni le premier commentaire, ni celui de quelqu'un d'autre")


def issue_du_contrat(v) -> dict | None:
    """L'issue dont le texte est un contrat valable ; s'il y en a plusieurs, la plus avancée, puis la plus récente."""
    bonnes = [i for i in v.api("issues?state=all&per_page=50") or [] if "pull_request" not in i and bon_contrat(i["body"] or "")]
    labels = lambda i: {x["name"] for x in i["labels"]}  # noqa: E731
    return max(bonnes, key=lambda i: ("plan-approuve" in labels(i), "agent" in labels(i), i["state"] == "open", i["number"]), default=None)


def controle_de(v, sha: str, nom: str) -> str | None:
    """Le dernier résultat d'un contrôle sur un commit."""
    r = (v.api(f"commits/{sha}/check-runs?check_name={nom}&filter=latest") or {}).get("check_runs", [])
    r.sort(key=lambda x: x["started_at"] or "", reverse=True)
    return r[0]["conclusion"] if r else None


@exercice(1, "Une demande vague, une PR ratée", github=True)
def contrat_en_ligne(v):
    v.ok("le contrat est publié dans une issue", issue_du_contrat(v), "gh issue create --body-file contrats/filtre-par-priorite.md ; si vous venez de la créer, relancez dans dix secondes")


@exercice(2, "Le contrôle qui ne lit pas le plan", github=True)
def controle_en_ligne(v):
    v.ok("le modèle et le contrôle sont sur main", v.sur_main(FLUX) and v.sur_main(".github/pull_request_template.md"), "committez et poussez")
    p = next((p for p in v.api("pulls?state=open&per_page=50") or [] if p["head"]["ref"] == "agent/ameliorer-la-liste"), None)
    complet, message = plan("verifier", (p or {}).get("body") or "")
    v.ok("la PR ratée, toujours ouverte, a maintenant un plan complet", p and complet, message if p else "elle ne doit être ni fusionnée ni fermée")
    v.ok("et require-plan la refuse quand même", p and controle_de(v, p["head"]["sha"], "require-plan") == "failure",
         "elle change ci.yml, hors du contrat ; gh pr update-branch, puis attendez la fin")


@exercice(3, "Planifier, puis coder", github=True)
def agent_en_ligne(v):
    v.ok("agent.yml est sur main", v.sur_main(".github/workflows/agent.yml"), "committez et poussez")
    i = issue_du_contrat(v)
    n = i["number"] if i else 0
    poses = {}
    for e in (v.api(f"issues/{n}/events?per_page=100") or []) if i else []:
        if e["event"] == "labeled":
            poses[e["label"]["name"]] = e  # le dernier
    plans = [c for c in (v.api(f"issues/{n}/comments?per_page=100") or []) if c["user"]["type"] == "Bot" and plan("verifier", c["body"])[0]] if i else []
    accord = poses.get("plan-approuve")
    avant = [c for c in plans if accord and c["created_at"] <= accord["created_at"]]
    v.ok("l'agent a publié un plan complet dans l'issue du contrat", plans, f"gh issue edit {n or '<numéro>'} --add-label agent")
    v.ok("une personne l'a approuvé ensuite", avant and accord["actor"]["type"] == "User", "le label a été posé avant que le plan existe : retirez-le, supprimez la branche de l'agent, puis reposez-le" if plans and accord else "le label plan-approuve, après avoir lu le plan")
    pr = next((p for p in v.api("pulls?state=all&per_page=50") or [] if p["user"]["type"] == "Bot" and accord and p["created_at"] >= accord["created_at"]
               and plan("verifier", p["body"])[1] == str(n)), None)
    lignes = lambda t: {x.strip() for x in (t or "").splitlines() if x.strip()}  # noqa: E731
    v.ok("la PR de l'agent est venue après, avec le plan approuvé", pr and any(lignes(pr["body"]) <= lignes(c["body"]) for c in avant), "la PR reprend le commentaire, sans le récrire")
    resultats = {c: controle_de(v, pr["head"]["sha"], c) for c in ("test", "require-plan")} if pr else {}
    v.ok("ses deux contrôles sont verts", pr and set(resultats.values()) == {"success"}, "autorisez ses contrôles : gh run list --status action_required")
    if not (v.api("") or {}).get("private"):
        regles = json.dumps(v.api("rules/branches/main") or [])
        v.ok("main exige test et require-plan", '"require-plan"' in regles and '"test"' in regles, "gh api … /rulesets --input rulesets/plan-requis.json")
