"""Contrôles de l'atelier jetons-et-perimetres."""
import json

from verif import exercice

W = ".github/workflows/"
ATTENDU = {
    "aucun-droit": {"lire_ici": 403, "ouvrir_issue_ici": 403, "lire_contexte": 404, "lire_public": 200},
    "lecture": {"lire_ici": 200, "ouvrir_issue_ici": 403, "lire_contexte": 404, "lire_public": 200},
    "ecriture": {"lire_ici": 200, "ouvrir_issue_ici": 201, "lire_contexte": 404, "lire_public": 200},
}


def dernier(v, workflow, conclusion="success"):
    return next((r for r in v.runs(workflow) if r["conclusion"] == conclusion), None)


def issue_du_run(v, run, titre):
    """L'issue ouverte par ce run précis : une issue plus ancienne ne prouve rien."""
    return run and next((i for i in v.api("issues?state=all&per_page=50") or []
                         if i["user"]["login"] == "github-actions[bot]" and i["title"] == titre
                         and run["created_at"] <= i["created_at"] <= run["updated_at"]), None)


@exercice(1, "403 ou 404 ?")
def predictions(v):
    try:
        p = json.loads(v.texte("predictions.json"))
    except ValueError:
        p = {}
    for job, codes in ATTENDU.items():
        v.ok(f"les quatre codes du job {job}", p.get(job) == codes, "lancez la sonde et comparez")


@exercice(1, "403 ou 404 ?", github=True)
def sonde(v):
    v.ok("la sonde a tourné", dernier(v, "sonde.yml"), "gh workflow run sonde.yml")


@exercice(2, "Retirer des droits")
def droits(v):
    f = v.yaml(W + "bilan.yml")
    jobs = f.get("jobs") or {}
    v.ok("aucun droit par défaut", f.get("permissions") == {}, "permissions: {}")
    v.ok("deux jobs", len(jobs) == 2)
    droits = [j.get("permissions") or {} for j in jobs.values() if isinstance(j.get("permissions") or {}, dict)]
    v.ok("l'un lit le code, et rien d'autre", {"contents": "read"} in droits, "contents: read, seul")
    v.ok("l'autre écrit des issues, et rien d'autre", {"issues": "write"} in droits, "issues: write, seul : ce job n'a pas besoin du code")


@exercice(2, "Retirer des droits", github=True)
def issue(v):
    r = dernier(v, "bilan.yml")
    v.ok("le bilan tourne toujours, en deux jobs", r and len(v.jobs(r)) == 2, "gh workflow run bilan.yml, après votre push")
    i = issue_du_run(v, r, "Bilan des TODO")
    v.ok("ce run a ouvert l'issue, avec les TODO dedans", i and "TODO" in (i["body"] or ""),
         "l'issue est vide : la liste s'est perdue entre les deux jobs" if i else "l'issue « Bilan des TODO » manque")


@exercice(3, "Ouvrir un seul autre dépôt")
def contexte(v):
    jobs = v.yaml(W + "lire-contexte.yml").get("jobs") or {}
    j = next(iter(jobs.values()), {})
    e = j.get("environment")
    v.ok("le job nomme l'environnement contexte", (e.get("name") if isinstance(e, dict) else e) == "contexte")
    v.ok("le jeton n'est pas donné à tout le job", "secrets." not in str(j.get("env", "")) and "secrets." not in str(v.yaml(W + "lire-contexte.yml").get("env", "")))
    v.ok("l'étape qui clone le contexte reçoit un secret",
         any("checkout" in str(s.get("uses")) and "secrets." in str(s.get("with")) for s in j.get("steps", [])), "token: ${{ secrets.JETON_CONTEXTE }}")


@exercice(3, "Ouvrir un seul autre dépôt", github=True)
def perimetre(v):
    noms = [s["name"] for s in (v.api("environments/contexte/secrets") or {}).get("secrets", [])]
    au_depot = [s["name"] for s in (v.api("actions/secrets") or {}).get("secrets", [])]
    v.ok("le secret est dans l'environnement, pas dans le dépôt", noms and not set(noms) & set(au_depot), "gh secret set JETON_CONTEXTE --env contexte")
    r = dernier(v, "lire-contexte.yml")
    try:
        s = json.loads(v.contenu_artefact(r, "perimetre", "sonde.json")) if r else {}
    except ValueError:
        s = {}
    v.ok("le jeton lit le dépôt de contexte", s.get("lire_contexte") == 200, f"mesuré : {s or 'pas d’artefact perimetre'}")
    v.ok("il ne peut pas y écrire", s.get("ecrire_contexte") in (403, 404), "Contents : Read-only")
    v.ok("il ne voit pas votre premier dépôt", s.get("lire_ici") == 404, "Only select repositories : un seul")


@exercice(4, "Le jeton qui traîne")
def traine(v):
    f = v.yaml(W + "agent-curieux.yml")
    j = next(iter((f.get("jobs") or {}).values()), {})
    v.ok("aucun jeton au niveau du job ou du workflow", "token" not in str(j.get("env", "")).lower() and "token" not in str(f.get("env", "")).lower())
    v.ok("checkout ne garde pas son jeton", any((s.get("with") or {}).get("persist-credentials") is False for s in j.get("steps", []) if "checkout" in str(s.get("uses"))),
         "persist-credentials")
    v.ok("le job ne peut plus écrire de code", (f.get("permissions") or {}).get("contents") == "read" or (j.get("permissions") or {}).get("contents") == "read",
         "contents: read suffit pour cloner")


@exercice(4, "Le jeton qui traîne", github=True)
def mesure(v):
    r = dernier(v, "agent-curieux.yml")
    try:
        s = json.loads(v.contenu_artefact(r, "fuite", "fuite.json")) if r else {}
    except ValueError:
        s = {}
    v.ok("l'agent ne trouve plus de jeton et ne peut plus pousser", s and not any(s.values()), f"mesuré : {s or 'pas d’artefact fuite'}")
    v.ok("ce run a quand même publié son issue", issue_du_run(v, r, "Résultat de l'agent"), "l'étape « Publier le résultat » a besoin du jeton, elle seule")
