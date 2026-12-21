"""Contrôles de l'atelier actions-socle."""
import json

from verif import exercice

CI, CONTEXTES = ".github/workflows/ci.yml", ".github/workflows/contextes.yml"


def job(v, fichier, nom):
    return (v.yaml(fichier).get("jobs") or {}).get(nom) or {}


def etape_artefact(j, nom):
    return next((s for s in j.get("steps", []) if "upload-artifact" in str(s.get("uses")) and (s.get("with") or {}).get("name") == nom), None)


def bilan_juste(texte):
    try:
        b = json.loads(texte)
        tests, echecs = int(b["tests"]), int(b["echecs"])
    except (ValueError, KeyError, TypeError):
        return False
    return tests > 0 and {"success": echecs == 0, "failure": echecs > 0}.get(b.get("resultat"), False)


@exercice(1, "Suivre un run")
def contextes(v):
    v.ok("relire-pr ne tourne que pour une PR", "github.event_name" in str(job(v, CONTEXTES, "relire-pr").get("if", "")),
         "une condition if: sur le job, avec github.event_name")
    v.ok("le lancement à la main est conservé", "workflow_dispatch" in (v.yaml(CONTEXTES).get("on") or {}))


@exercice(1, "Suivre un run", github=True)
def runs_contextes(v):
    v.ok("un run déclenché par une PR est vert", any(r["conclusion"] == "success" and not r["head_branch"].startswith("agent/") for r in v.runs("contextes.yml", event="pull_request")),
         "ouvrez une PR depuis votre branche")
    v.ok("un run lancé à la main est vert, avec relire-pr sauté",
         any(r["conclusion"] == "success" and v.jobs(r).get("relire-pr", {}).get("conclusion") == "skipped"
             for r in v.runs("contextes.yml", event="workflow_dispatch")),
         "gh workflow run contextes.yml --ref ma-ci")


@exercice(2, "Une CI qui laisse des preuves")
def preuves(v):
    j = job(v, CI, "tests")
    depot = etape_artefact(j, "resultats-tests")
    v.ok("les tests écrivent junit.xml", "test:ci" in v.texte(CI), "npm run test:ci")
    v.ok("l'artefact resultats-tests est déposé, même si un test échoue",
         depot and any(x in str(depot.get("if", "")) for x in ("cancelled()", "always()", "failure()")),
         "une étape upload-artifact, avec if:")
    v.ok("il est gardé 7 jours", depot and (depot.get("with") or {}).get("retention-days") == 7, "retention-days")
    v.ok("une exécution sans test est refusée", "testcase" in v.texte(CI), "comptez les balises <testcase de junit.xml")


@exercice(2, "Une CI qui laisse des preuves", github=True)
def preuve_rouge(v):
    rouges = [r for r in v.runs("ci.yml") if r["conclusion"] == "failure"]
    v.ok("un run rouge a déposé son artefact", any("resultats-tests" in v.artefacts(r) for r in rouges[:10]),
         "cassez un test exprès, poussez, puis réparez")


@exercice(3, "Passer une donnée à un autre job")
def passage(v):
    tests, bilan = job(v, CI, "tests"), job(v, CI, "bilan")
    v.ok("le job tests déclare un output", tests.get("outputs"), "outputs: au niveau du job")
    v.ok("bilan dépend de tests et lit son output", "tests" in str(bilan.get("needs")) and "needs.tests.outputs." in str(bilan),
         "needs: [tests], puis needs.tests.outputs.<nom>")
    v.ok("bilan récupère junit.xml par l'artefact", "download-artifact" in str(bilan))
    v.ok("bilan tourne aussi quand les tests sont rouges", any(x in str(bilan.get("if", "")) for x in ("cancelled()", "always()")))


@exercice(3, "Passer une donnée à un autre job", github=True)
def bilan_produit(v):
    lus = {}  # conclusion du run → ce que valent ses bilans
    for r in v.runs("ci.yml")[:10]:
        if texte := v.contenu_artefact(r, "bilan", "bilan.json"):
            lus.setdefault(r["conclusion"], []).append((texte, bilan_juste(texte)))
    for conclusion, quoi, piste in (
            ("success", "le bilan d'un run vert donne résultat, tests et échecs", "poussez ci.yml, puis gh run view"),
            ("failure", "le bilan d'un run rouge les donne aussi", "cassez un test avec bilan en place, poussez, et lisez bilan.json")):
        bilans = lus.get(conclusion, [])
        if bilans and not any(juste for _, juste in bilans):
            piste = f"bilan.json est invalide, ou une valeur y manque : {' '.join(bilans[0][0].split())}"
        v.ok(quoi, any(juste for _, juste in bilans), piste)


@exercice(4, "La porte qui ne ferme pas")
def porte(v):
    j = job(v, CI, "ci-requise")
    v.ok("ci-requise tourne toujours", "always()" in str(j.get("if", "")), "un job sauté compte comme réussi")
    v.ok("ci-requise juge le résultat de tests", "needs.tests.result" in str(j), "needs.tests.result doit valoir success")


@exercice(4, "La porte qui ne ferme pas", github=True)
def porte_fermee(v):
    if not (v.api("") or {}).get("private"):
        regles = v.api("rules/branches/main") or []
        v.ok("main exige ci-requise", "ci-requise" in json.dumps(regles), "gh api … /rulesets --input rulesets/ci-requise.json")
    pr = next(iter(v.api(f"pulls?state=open&head={v.login}:agent/tri-des-tickets") or []), None)
    if not v.ok("la PR de l'agent est toujours ouverte", pr, "elle ne devait pas être fusionnée"):
        return
    checks = (v.api(f"commits/{pr['head']['sha']}/check-runs?check_name=ci-requise") or {}).get("check_runs", [])
    v.ok("ci-requise y est rouge", checks and checks[0]["conclusion"] == "failure", "gh pr update-branch <numéro>, puis attendez la CI")
