"""Contrôles de l'atelier plan-et-approbation."""
import json
import re

from verif import exercice

FLUX, DEPLOIEMENT = ".github/workflows/agent-plan-apply.yml", ".github/workflows/deploiement.yml"
VARIANTE = ".github/workflows/agent-apply.yml"  # en dépôt privé, GitHub réserve les relecteurs d'environnement à Enterprise
ATTENDU = {
    "Résumer": ("low", "automatique"), "Corriger": ("low", "automatique"),
    "Monter": ("medium", "pr-et-tests"), "Simplifier": ("medium", "pr-et-tests"),
    "Modifier infra": ("high", "proprietaire"), "Modifier .github": ("high", "proprietaire"),
    "Déployer": ("critical", "environnement"), "Lire un secret": ("critical", "environnement"),
}


def jobs(v):
    return v.yaml(FLUX).get("jobs") or {}


def variante(v) -> bool:
    """L'approbation est un second workflow, lancé à la main : il remplace le job apply."""
    return bool(v.texte(VARIANTE)) and "apply" not in jobs(v)


@exercice(1, "Classer le risque")
def risques(v):
    try:
        reponses = json.loads(v.texte("politique/risques.json"))
    except ValueError:
        v.ok("politique/risques.json est un JSON valide", False)
        return
    for action, r in reponses.items():
        bon = next((x for debut, x in ATTENDU.items() if action.startswith(debut)), None)
        v.ok(action, (r.get("risque"), r.get("controle")) == bon, "réversible ? qui est touché ?")


@exercice(2, "Faire tourner le workflow du cours")
def complet(v):
    j = jobs(v)
    propose, plan = j.get("propose") or {}, j.get("plan") or {}
    v.ok("propose dépose l'artefact plan", "upload-artifact" in str(propose) and "'name': 'plan'" in str(propose))
    v.ok("plan attend propose", "propose" in str(plan.get("needs", "")), "needs: propose")
    v.ok("le plan est validé avant la lecture du risque", "validate-plan.sh" in str(plan))
    avale = any(x.strip().startswith("echo") and "validate-plan.sh" in x for s in plan.get("steps", []) for x in str(s.get("run", "")).splitlines())
    v.ok("un plan refusé fait échouer l'étape", "validate-plan.sh" in str(plan) and not avale, "pas de $(…) dans un echo")
    lu = re.search(r"jq[^\n|]*\.risk\b[^\n]*GITHUB_OUTPUT|risk=\$\(\s*jq[^\n]*\.risk\b", str([s.get("run", "") for s in plan.get("steps", [])]).replace("\\n", "\n"))
    v.ok("le risque retenu vient du script, pas du plan", "validate-plan.sh" in str(plan) and not lu, "l'agent ne fixe pas seul son risque")
    for nom in ("apply_auto",) if variante(v) else ("apply", "apply_auto"):
        v.ok(f"{nom} a son checkout et son téléchargement", all(x in str(j.get(nom)) for x in ("actions/checkout", "download-artifact")))


@exercice(2, "Faire tourner le workflow du cours", github=True)
def joue(v):
    runs = v.runs("agent-plan-apply.yml")

    def dernier(plan):  # le run le plus récent de ce plan ; les anciens ne prouvent rien
        r = next((r for r in runs if r["display_title"] == f"Plan {plan}"), None)
        return {nom: j["conclusion"] for nom, j in v.jobs(r).items()} if r else {}
    low = dernier("low")
    v.ok("low s'est appliqué seul", low.get("apply_auto") == "success" and low.get("apply", "skipped" if variante(v) else None) == "skipped", "-f example=low")
    for plan in ("risk-missing", "risk-unknown", "risk-case"):
        d = dernier(plan)
        v.ok(f"{plan} a été refusé, sans rien appliquer", d.get("propose") == "success" and d.get("plan") == "failure", f"-f example={plan}")
    for plan in ("high", "understated"):
        d = dernier(plan)
        if variante(v):
            v.ok(f"{plan} attend une personne", d.get("plan") == "success" and d.get("apply_auto") == "skipped", f"-f example={plan}")
            continue
        v.ok(f"{plan} est passé par apply", d.get("plan") == "success" and d.get("apply_auto") == "skipped" and d.get("apply") != "skipped",
             f"-f example={plan}")


@exercice(3, "« Approuvé », mais par qui ?")
def approbation(v):
    if variante(v):
        return approbation_privee(v)
    a = jobs(v).get("apply") or {}
    etapes, condition = a.get("steps", []), str(a.get("if", ""))
    e = a.get("environment")
    v.ok("apply attend l'environnement approval-required", (e.get("name") if isinstance(e, dict) else e) == "approval-required" and condition)
    v.ok("apply a une liste fermée de risques", "!=" not in condition and
         set(re.findall(r"""["'](low|medium|high|critical)["']""", condition)) == {"medium", "high", "critical"},
         "medium, high et critical : contains(fromJSON('[…]'), …)")
    script = "\n".join(str(x.get("run", "")) for x in etapes).replace("\\\n", " ")
    applique = script.find("apply.sh")
    sur = not any(x.get("continue-on-error") for x in etapes) and "|| true" not in script and "always()" not in str(etapes)
    empreinte = re.search(r"verify-digest\.sh[^\n]*", script)
    v.ok("apply vérifie l'empreinte avant d'appliquer", empreinte and empreinte.start() < applique and sur, "verify-digest.sh, avant apply.sh, et sans || true")
    v.ok("l'empreinte attendue vient du job plan", "needs.plan.outputs." in str(etapes) and "sha256sum" not in script and "shasum" not in script,
         "recalculée ici, elle serait toujours juste")
    accord = re.search(r"check-approval\.sh[ \t]+\S+[ \t]+[^\s<|]", script)
    v.ok("apply vérifie qui a approuvé ce plan, avant d'appliquer", accord and accord.start() < applique and "approvals" in script and sur,
         "check-approval.sh approval-required <sha256>, avant apply.sh")


def approbation_privee(v):
    flux = v.yaml(VARIANTE)
    entrees = ((flux.get("on") or {}).get("workflow_dispatch") or {}).get("inputs") or {}
    v.ok("agent-apply se lance à la main, avec le run et l'empreinte", set(flux.get("on") or {}) == {"workflow_dispatch"} and {"run_id", "sha256"} <= set(entrees), "inputs")
    etapes = [s for j in (flux.get("jobs") or {}).values() for s in j.get("steps", [])]
    script = "\n".join(str(s.get("run", "")) for s in etapes).replace("\\\n", " ")
    applique = script.find("apply.sh")
    sur = applique > 0 and not any(s.get("continue-on-error") for s in etapes) and "|| true" not in script and "always()" not in str(etapes)
    avant = lambda *x: sur and all(0 <= script.find(y) < applique for y in x)  # noqa: E731
    v.ok("il n'accepte qu'un run réussi d'agent-plan-apply, sur le même commit", avant("agent-plan-apply.yml", ".conclusion ==", ".head_sha =="), "avant apply.sh")
    v.ok("il vérifie l'empreinte donnée par la personne", avant("verify-digest.sh") and "inputs.sha256" in str(etapes) and "shasum" not in script and "sha256sum" not in script, "verify-digest.sh, avant apply.sh")
    v.ok("il refuse un plan déjà appliqué", avant("attempts/1", "GITHUB_RUN_ATTEMPT") and "inputs.run_id" in str(flux.get("run-name", "")), "run-name, puis la première tentative de chaque demande")


@exercice(3, "« Approuvé », mais par qui ?", github=True)
def approuve(v):
    if variante(v):
        v.ok("cette variante est réservée aux dépôts privés", (v.api("") or {}).get("private"), "en public, l'environnement a un relecteur")
        runs = [r for r in v.runs("agent-apply.yml") if r["status"] == "completed"]
        v.ok("un plan relu a été appliqué avec son empreinte", any(r["conclusion"] == "success" for r in runs), "gh workflow run agent-apply.yml -f run_id=… -f sha256=…")
        v.ok("une demande fausse a été refusée", any(r["conclusion"] == "failure" for r in runs), "une autre empreinte, par exemple")
        return
    e = v.api("environments/approval-required") or {}
    v.ok("l'environnement a un relecteur", any(r["type"] == "required_reviewers" for r in e.get("protection_rules", [])), "Settings › Environments")
    avec = sans = False
    for r in v.runs("agent-plan-apply.yml")[:30]:
        approbations = [x for x in v.api(f"actions/runs/{r['id']}/approvals") or [] if x["state"] == "approved"]
        if not approbations:
            continue
        resultat = v.jobs(r).get("apply", {}).get("conclusion")
        avec |= resultat == "success" and any(x["comment"].strip() for x in approbations)
        sans |= resultat == "failure" and all(not x["comment"].strip() for x in approbations)
    v.ok("un plan approuvé avec son empreinte est appliqué", avec, "approuvez en collant les 12 caractères")
    v.ok("un plan approuvé sans empreinte est refusé", sans, "approuvez un autre run, sans commentaire")


@exercice(4, "Deux déploiements en même temps")
def serie(v):
    c = v.yaml(DEPLOIEMENT).get("concurrency") or {}
    c = c if isinstance(c, dict) else {"group": c}
    v.ok("tous les déploiements partagent le même groupe", c.get("group") and "github." not in str(c["group"]), "un nom fixe : production")
    v.ok("un déploiement en cours n'est pas annulé", c and not c.get("cancel-in-progress"))
    v.ok("ceux qui attendent sont tous gardés", c.get("queue") == "max", "queue")


@exercice(4, "Deux déploiements en même temps", github=True)
def enchaines(v):
    runs = v.runs("deploiement.yml")
    v.ok("un premier essai a été annulé en route", any(r["conclusion"] == "cancelled" for r in runs), "c'est la panne à observer")
    bons = sorted((v.jobs(r).get("deployer", {}) for r in runs if r["conclusion"] == "success"), key=lambda j: j.get("started_at", ""))
    v.ok("trois déploiements se sont suivis jusqu'au bout", len(bons) >= 3 and all(a["completed_at"] <= b["started_at"] for a, b in zip(bons, bons[1:])),
         "lancez-en trois d'affilée, après correction")
