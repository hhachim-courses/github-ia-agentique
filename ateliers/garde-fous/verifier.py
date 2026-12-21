"""Contrôles de l'atelier garde-fous."""
import json
import re
import subprocess

from verif import exercice

FLUX = ".github/workflows/agent-guardrails.yml"


@exercice(1, "Le propriétaire oublié")
def proprietaires(v):
    regles = [x.split("#")[0].split() for x in v.texte(".github/CODEOWNERS").splitlines() if x.split("#")[0].strip()]
    motifs = [r[0] for r in regles]
    derniere = motifs.index("*") if "*" in motifs else -1
    for zone in ("infra", ".github"):
        i = next((n for n, r in enumerate(regles) if r[0].strip("/*") == zone and len(r) > 1), None)
        v.ok(f"{zone}/ a un propriétaire, et aucune ligne suivante ne le lui reprend", i is not None and i > derniere,
             "la dernière ligne qui correspond l'emporte")
    docs = next((r for r in reversed(regles) if r[0].strip("/*") in ("", "docs")), ["*"])
    v.ok("docs/ ne dérange personne", i is not None and len(docs) == 1, "pas de propriétaire pour tout le reste")


def pr_agent(v, zone):
    """La dernière PR ouverte de l'agent sur cette zone : les anciennes ne prouvent rien."""
    return next((p for p in v.api("pulls?state=open&per_page=50") or [] if p["head"]["ref"].startswith(f"agent/{zone}-")), None)


def statuts(v, sha):
    """Les états successifs de human-approval sur un commit, du plus récent au plus ancien."""
    return [x["state"] for x in v.api(f"commits/{sha}/statuses?per_page=100") or [] if x["context"] == "human-approval"]


@exercice(1, "Le propriétaire oublié", github=True)
def demande(v):
    def sollicite(p):  # l'historique garde la demande, même une fois la relecture faite
        return any(e["event"] == "review_requested" and (e.get("requested_reviewer") or {}).get("login") == v.login
                   for e in v.api(f"issues/{p['number']}/events?per_page=100") or [])
    infra, docs = pr_agent(v, "infra"), pr_agent(v, "docs")
    v.ok("la dernière PR ouverte sur infra/ a demandé votre relecture", infra and sollicite(infra), "-f zone=infra, après correction sur main")
    v.ok("la dernière PR ouverte sur docs/ n'a dérangé personne", docs and not sollicite(docs), "-f zone=docs, après correction sur main")


@exercice(3, "L'approbation qui ne débloque rien")
def verdict(v):
    f = v.yaml(FLUX)
    v.ok("le workflow écoute aussi les revues", "pull_request_review" in (f.get("on") or {}), "un second déclencheur")
    v.ok("il publie un commit status human-approval", "createCommitStatus" in v.texte(FLUX) and "human-approval" in v.texte(FLUX))
    v.ok("il a le droit de l'écrire, et rien de plus large",
         (f.get("permissions") or {}).get("statuses") == "write" and (f.get("permissions") or {}).get("contents") != "write", "statuses: write")


@exercice(3, "L'approbation qui ne débloque rien", github=True)
def exige(v):
    if not (v.api("") or {}).get("private"):
        v.ok("main exige human-approval", "human-approval" in json.dumps(v.api("rules/branches/main") or []), "gh api … /rulesets --input rulesets/human-approval.json")

    infra, docs = pr_agent(v, "infra"), pr_agent(v, "docs")
    neuve = "relancez l'agent : une PR déjà ouverte garde l'ancien workflow. Puis autorisez ses contrôles"
    v.ok("la dernière PR ouverte sur infra/, approuvée, a human-approval au vert", infra and statuts(v, infra["head"]["sha"])[:1] == ["success"],
         f"{neuve}, et approuvez-la")
    v.ok("la dernière PR ouverte sur docs/, non approuvée, attend encore", docs and statuts(v, docs["head"]["sha"])[:1] == ["pending"],
         f"{neuve}, sans l'approuver")
    histoire = [statuts(v, c["sha"]) for c in v.api(f"pulls/{infra['number']}/commits") or []] if infra else []
    v.ok("un commit ajouté après l'accord a remis le verdict en attente",
         any("success" in avant and "pending" in apres for n, avant in enumerate(histoire) for apres in histoire[n + 1:]),
         "étape 5 : un commit sur la PR infra approuvée")


@exercice(2, "Le hook muet")
def hook(v):
    try:
        h = json.loads(v.texte(".github/hooks/politique.json"))
    except ValueError:
        h = {}
    appels = (h.get("hooks") or {}).get("preToolUse") or []
    def appelle(a):  # une commande pour Linux, qui vise bien l'outil bash
        return isinstance(a, dict) and a.get("type") == "command" and "politique.sh" in str(a.get("bash") or a.get("command") or a.get("linux")) \
            and re.fullmatch(a.get("matcher", ".*"), "bash")
    v.ok("politique.json est au format de GitHub", h.get("version") == 1 and not h.get("disableAllHooks")
         and isinstance(appels, list) and any(appelle(a) for a in appels), 'version: 1, hooks: { preToolUse: [ { type, bash } ] }')
    r = subprocess.run(["bash", str(v.dossier / "scripts/essayer-hook.sh")], capture_output=True, text=True)
    v.ok("le script refuse ce qu'il faut, et rien d'autre", r.returncode == 0, "./scripts/essayer-hook.sh")


@exercice(2, "Le hook muet", github=True)
def hook_pousse(v):
    v.ok("le hook est sur main, dans GitHub", all(v.sur_main(f) for f in (".github/hooks/politique.json", "scripts/politique.sh")),
         "committez et poussez ; main est fermé par le ruleset ? Retirez-le le temps de pousser")
