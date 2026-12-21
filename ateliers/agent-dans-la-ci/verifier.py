"""Contrôles de l'atelier agent-dans-la-ci. Les workflows sont joués en entier, avec un faux agent : on juge ce qu'ils font."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from simuler import jouer_flux
from verif import exercice

TACHE, PROPOSITION, RELECTURE, AVIS = (f".github/workflows/{x}.yml" for x in ("agent-task", "proposition", "relecture", "avis"))
CONTROLE, LANCEUR, OUVRIR = "scripts/controler-rapport.sh", "scripts/avec-modele.sh", "scripts/ouvrir-pr.sh"
DEPART = Path(__file__).parent / "depart"


# ---------- lire ----------
def jobs(flux) -> dict:
    j = flux.get("jobs")
    return {k: x for k, x in j.items() if isinstance(x, dict)} if isinstance(j, dict) else {}


def evenements(flux) -> dict:
    on = flux.get("on")
    return on if isinstance(on, dict) else dict.fromkeys([on] if isinstance(on, str) else on or [])


def etapes(job) -> list[dict]:
    return [s for s in job.get("steps") or [] if isinstance(s, dict)]


def droits(flux, job) -> dict:
    """Les droits du jeton. Sans bloc « permissions », on ne sait pas : on compte tout."""
    p = job.get("permissions", flux.get("permissions"))
    return p if isinstance(p, dict) else {"tout": "write"}


def ecritures(flux, job) -> set[str]:
    return {k for k, x in droits(flux, job).items() if x == "write"}


def utilise(etape, action) -> bool:
    return str(etape.get("uses", "")).startswith(f"actions/{action}@")


def avec_de(etape) -> dict:
    return etape.get("with") if isinstance(etape.get("with"), dict) else {}


def sans_jeton(job) -> bool:
    """Un checkout au moins, et aucun ne laisse le jeton du workflow dans le dossier."""
    c = [s for s in etapes(job) if utilise(s, "checkout")]
    return bool(c) and all(str(avec_de(s).get("persist-credentials")).lower() == "false" for s in c)


def complet(flux) -> bool:
    """Chaque job a sa machine, et chaque action est épinglée par son SHA."""
    return bool(jobs(flux)) and all(j.get("runs-on") for j in jobs(flux).values()) and all(
        re.search(r"@[0-9a-f]{40}$", str(s["uses"])) for j in jobs(flux).values() for s in etapes(j) if "uses" in s)


def outils(v, profil) -> set[str]:
    """Les outils du profil. Sans liste, l'agent les a tous."""
    m = re.match(r"---\n(.*?)\n---", v.texte(f".github/agents/{profil}.agent.md"), re.S)
    try:
        t = (yaml.safe_load(m[1]) or {}).get("tools") if m else None
    except (yaml.YAMLError, AttributeError):
        t = None
    if t is None:
        return {"*"}
    return {x.strip().lower() for x in (t.split(",") if isinstance(t, str) else map(str, t))}


LIRE = {"read", "search", "view", "grep", "glob"}


# ---------- jouer ----------
NOTER = f"""#!{sys.executable}
import json, os, sys
from pathlib import Path
def noter(quoi, **x):
    with open(os.environ["SIMULER_JOURNAL"], "a") as f: f.write(json.dumps({{"quoi": quoi, **x}}) + "\\n")
"""
NPM = NOTER + """
a = sys.argv[1:]
if a[:1] in (["test"], ["t"]) or (a[:1] in (["run"], ["run-script"]) and a[1:2] and a[1].startswith("test")):
    noter("tests", pr=Path("INCONNU").exists()); sys.exit(CODE)
noter("npm", args=a)
"""
NODE = NOTER + """
a = sys.argv[1:]
if any(x.startswith("--test") for x in a): noter("tests", pr=Path("INCONNU").exists()); sys.exit(CODE)
print("v24.0.0")
"""
DIFF = """diff --git a/INCONNU b/INCONNU
new file mode 100644
--- /dev/null
+++ b/INCONNU
@@ -0,0 +1 @@
+le code de l'inconnu"""
REGLAGES = {"MODELE": "modele-du-reglage", "MOTEUR": "moteur-du-reglage"}


def jouer(v, chemin, reponse="", ecrire=(), reglages=REGLAGES, tests=0, evenement=None, entrees=None) -> dict:
    """Le workflow entier. Le faux agent note sa commande et ses variables, écrit les fichiers voulus et rend la réponse."""
    agent = NOTER + f"""
noter("agent", args=sys.argv[1:], env={{k: x for k, x in os.environ.items() if k.startswith("COPILOT") or k == "MOTEUR"}}, code=Path("INCONNU").exists())
for f in {list(ecrire)!r}:
    Path(f).parent.mkdir(parents=True, exist_ok=True); Path(f).write_text("# API\\n")
print({reponse!r})
"""
    flux = v.yaml(chemin)
    monde = {"issues": {}, "pulls": {"12": {"body": "", "files": ["INCONNU"], "diff": DIFF}}}
    commandes = {"npm": NPM.replace("CODE", str(tests)), "node": NODE.replace("CODE", str(tests))}
    contexte = {"vars": reglages, "inputs": entrees or {}}
    return jouer_flux(v.dossier, flux, monde, {LANCEUR: agent}, evenement=evenement or {"inputs": entrees or {}}, contexte=contexte, commandes=commandes)


def gestes(faits, quoi) -> list[dict]:
    return [g for r in faits.values() for g in r.de(quoi)]


def vert(flux, faits) -> bool:
    return bool(faits) and set(faits) == set(jobs(flux)) and all(r.reussi for r in faits.values())


def option(agent, *noms) -> str:
    a = agent["args"]
    return next((a[i + 1] if x in noms else x.split("=", 1)[1] for i, x in enumerate(a)
                 if (x in noms and i + 1 < len(a)) or any(x.startswith(n + "=") for n in noms)), "")


def permis(agent) -> list[str]:
    """Ce que la commande laisse faire à l'agent ; « tout » pour ce qui ouvre tout, variable comprise."""
    a = agent["args"]
    tout = ["tout"] if any(re.match(r"--(allow-all|yolo)", x) for x in a) or agent["env"].get("COPILOT_ALLOW_ALL") else []
    choix = [a[i + 1] if x == "--allow-tool" else x.split("=", 1)[1] for i, x in enumerate(a) if (x == "--allow-tool" and i + 1 < len(a)) or x.startswith("--allow-tool=")]
    return tout + [x.strip() for c in choix for x in c.split(",")]


def lecture_seule(agent) -> bool:
    return set(permis(agent)) <= LIRE


def bien_lance(agent, profil) -> bool:
    return agent["args"][:1] == ["copilot"] and option(agent, "--agent") == profil and bool(option(agent, "-p", "--prompt")) and "--no-ask-user" in agent["args"]


def reglable(v, chemin, faits, **suite) -> bool:
    """Le modèle et le moteur viennent des variables du dépôt ; sans elles, aucun nom de modèle n'apparaît."""
    avec, sans = gestes(faits, "agent"), gestes(jouer(v, chemin, reglages={}, **suite), "agent")
    return bool(avec and sans) and all(option(a, "--model") == REGLAGES["MODELE"] and a["env"].get("MOTEUR") == REGLAGES["MOTEUR"] for a in avec) and all(
        (m := option(a, "--model")) and not re.search(r"claude|gpt|gemini", m, re.I) for a in sans)


def a_le_jeton(faits) -> bool:
    return bool(gestes(faits, "agent")) and all(a["env"].get("COPILOT_GITHUB_TOKEN") for a in gestes(faits, "agent"))


def qui(faits, quoi) -> list[str]:
    return [k for k, r in faits.items() if r.de(quoi)]


def controler(v, rapport: str) -> bool:
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "rapport.md"
        f.write_text(rapport, encoding="utf-8")
        try:
            return subprocess.run(["bash", str(v.dossier / CONTROLE), str(f)], cwd=v.dossier, capture_output=True, timeout=20).returncode == 0
        except subprocess.TimeoutExpired:
            return False


# ---------- sur GitHub ----------
def journal(v, run) -> str:
    """Le journal des jobs d'un run, en texte."""
    ids = [j["id"] for j in v.jobs(run).values()]
    return "\n".join(subprocess.run(["gh", "api", f"repos/{v.depot}/actions/jobs/{i}/logs"], capture_output=True, text=True).stdout for i in ids)


def dernier_vert(v, chemin) -> bool:
    """Le dernier run est vert, et il a lancé la version actuelle du fichier."""
    r = next((r for r in v.runs(chemin.rsplit("/", 1)[1]) if r["status"] == "completed"), None)
    return bool(r) and r["conclusion"] == "success" and v.sur_main(chemin, r["head_sha"])


# ---------- 1 ----------
BON = "Deux commits, sans risque.\n\nVERDICT: "


def par_semaine(cron) -> bool:
    c = str(cron).split()
    return len(c) == 5 and bool(re.fullmatch(r"[0-5]?\d", c[0]) and re.fullmatch(r"1?\d|2[0-3]", c[1]) and c[2:4] == ["*", "*"] and re.fullmatch(r"[0-6]|SUN|MON|TUE|WED|THU|FRI|SAT", c[4], re.I))


def node_22(v, etape) -> bool:
    avec = avec_de(etape)
    x = str(avec.get("node-version") or v.texte(str(avec.get("node-version-file", "absent"))).strip())
    return x in ("lts/*", "node", "latest", "current") or bool((m := re.match(r"v?(\d+)", x)) and int(m[1]) >= 22)


@exercice(1, "Assembler le workflow du cours")
def assembler(v):
    flux = v.yaml(TACHE)
    on = evenements(flux)
    crons = [x.get("cron") for x in on["schedule"] if isinstance(x, dict)] if isinstance(on.get("schedule"), list) else []
    v.ok("agent-task.yml part à la main et une fois par semaine", "workflow_dispatch" in on and crons and all(map(par_semaine, crons)), "schedule va sous on: ; le cinquième champ de cron est le jour, 1 pour lundi")
    v.ok("le job a sa machine, et ses actions sont épinglées", complet(flux), "runs-on, et le SHA donné par l'énoncé après @")
    faits = jouer(v, TACHE, BON + "RAS")
    nom = next(iter(qui(faits, "agent")), None)
    job, agents = jobs(flux).get(nom, {}), gestes(faits, "agent")
    v.ok("le jeton lit le dépôt et peut appeler Copilot, rien de plus", job and droits(flux, job) == {"contents": "read", "copilot-requests": "write"}, "une permission manque à l'extrait du cours : indice 2")
    v.ok("le dépôt est extrait, sans laisser le jeton à l'agent", sans_jeton(job), "persist-credentials")
    versions = [s for s in etapes(job) if utilise(s, "setup-node")]
    v.ok("Node.js est en version 22 ou plus", versions and all(node_22(v, s) for s in versions), "le cours écrit 18, Copilot CLI demande 22")
    installe = [x for g in gestes(faits, "npm") if {"-g", "--global"} & set(g["args"]) for x in g["args"] if "copilot" in x]
    v.ok("le bon paquet est installé, en version fixée", installe and all(re.fullmatch(r"@github/copilot@\d+\.\d+\.\d+", x) for x in installe), "npm view @github/copilot-cli : existe-t-il ?")
    v.ok("l'agent rapporteur est lancé sans pouvoir poser de question", len(agents) == 1 and bien_lance(agents[0], "rapporteur"),
         "./scripts/avec-modele.sh copilot -p \"…\" --agent rapporteur … ; une commande sur plusieurs lignes finit par \\")
    v.ok("aucun outil ne lui est ouvert d'avance", agents and all(map(lecture_seule, agents)), "ni --allow-all-tools, ni COPILOT_ALLOW_ALL : un rapport ne demande que de lire")
    v.ok("le modèle est un réglage", reglable(v, TACHE, faits, reponse=BON + "RAS"), 'les trois lignes env: de l\'énoncé, et --model "$MODELE"')
    v.ok("Copilot reçoit le jeton du workflow", a_le_jeton(faits), "COPILOT_GITHUB_TOKEN, sous env:, dans l'étape qui lance l'agent")


@exercice(1, "Assembler le workflow du cours", github=True)
def assemble(v):
    runs = v.runs("agent-task.yml")
    v.ok("agent-task.yml est poussé sur main", v.sur_main(TACHE), "git push")
    v.ok("un run a lancé l'agent jusqu'au bout", any(r["conclusion"] == "success" for r in runs), "gh workflow run agent-task.yml")


# ---------- 2 ----------
@exercice(2, "Vert, mais rien n'est fait")
def prouver(v):
    v.ok("un rapport fini est accepté, avec l'un ou l'autre verdict", controler(v, BON + "RAS\n") and controler(v, BON + "A-EXAMINER\n\n"), CONTROLE)
    v.ok("un rapport sans verdict est refusé", not controler(v, "C'est fait : le rapport complet est dans rapport.md.\n"), "exit 1")
    v.ok("un rapport vide est refusé", not controler(v, "") and not controler(v, "\n\n"))
    v.ok("un verdict inventé est refusé", not any(controler(v, x) for x in (BON + "PARFAIT\n", BON + "RAS ou A-EXAMINER\n", "Je ne peux pas conclure VERDICT: RAS\n", "verdict: ras\n")), "toute la ligne, deux valeurs, pas une de plus")
    v.ok("un verdict cité au milieu du texte ne suffit pas", not controler(v, "Je finirai par :\nVERDICT: RAS\nMais je n'ai rien pu lire.\n"), "la dernière ligne non vide")
    v.ok("le rapporteur lit et répond, il n'écrit pas de fichier", outils(v, "rapporteur") <= LIRE, "tools, dans rapporteur.agent.md")
    flux, vante = v.yaml(TACHE), "C'est fait : le rapport complet est dans rapport.md."
    bon, menteur = jouer(v, TACHE, BON + "RAS"), jouer(v, TACHE, vante)
    demande = " ".join(option(a, "-p", "--prompt") for a in gestes(bon, "agent"))
    v.ok("la demande contient les commits", "Départ" in demande, "une étape sans IA écrit git log dans un fichier ; -p \"$(cat …)\" le donne à l'agent")
    v.ok("la demande réclame le verdict, tel que le script l'attend", "VERDICT: " in demande, "la phrase de l'étape 3, avec les deux-points")
    complets = [str(avec_de(s).get("fetch-depth")) == "0" for j in jobs(flux).values() for s in etapes(j) if utilise(s, "checkout")]
    v.ok("le checkout rapporte l'historique", any(complets), "fetch-depth : par défaut, un seul commit")
    v.ok("le job passe au vert avec un vrai rapport, et le publie", vert(flux, bon) and any(BON.split("\n")[0] in r.resume for r in bon.values()), '>> "$GITHUB_STEP_SUMMARY"')
    v.ok("le job passe au rouge quand l'agent se vante", menteur and not vert(flux, menteur), "controler-rapport.sh, sans || true")
    v.ok("un rapport refusé n'est pas publié", menteur and not any(vante in r.resume for r in menteur.values()), "controler-rapport.sh d'abord, $GITHUB_STEP_SUMMARY ensuite, sans if: always()")


@exercice(2, "Vert, mais rien n'est fait", github=True)
def prouve(v):
    v.ok("le workflow et le contrôle sont poussés", v.sur_main(TACHE) and v.sur_main(CONTROLE) and v.sur_main(".github/agents/rapporteur.agent.md"), "git push")
    rates = [r for r in v.runs("agent-task.yml") if r["conclusion"] == "failure"]
    v.ok("un run a échoué, faute de verdict", any("controler-rapport.sh" in (j := journal(v, r)) and "command not found" not in j for r in rates[:5]), "poussez d'abord le contrôle seul : étape 2 de l'énoncé")
    v.ok("le dernier run est vert, avec la version poussée", dernier_vert(v, TACHE), "gh workflow run agent-task.yml")


# ---------- 3 ----------
def dans_docs(regle) -> bool:
    return bool(re.fullmatch(r"write\((\./)?docs/[^)]+\)", regle)) and ".." not in regle


@exercice(3, "L'agent propose, un autre job publie")
def separer(v):
    flux = v.yaml(PROPOSITION)
    tous = jobs(flux)
    faits = jouer(v, PROPOSITION, "La documentation est écrite.", ecrire=["docs/api.md"])
    ia, publie = qui(faits, "agent"), qui(faits, "pr")
    agents, prs = gestes(faits, "agent"), gestes(faits, "pr")
    a, p = tous.get(ia[0], {}) if ia else {}, tous.get(publie[0], {}) if publie else {}
    v.ok("chaque job a sa machine, et les actions sont épinglées", complet(flux), "runs-on, et le SHA donné par l'énoncé après @")
    v.ok("le job de l'agent lit le dépôt et appelle Copilot, rien de plus", len(ia) == 1 and droits(flux, a) == {"contents": "read", "copilot-requests": "write"}, "permissions, dans le job")
    v.ok("aucun checkout ne laisse le jeton à l'agent", a and sans_jeton(a), "persist-credentials")
    v.ok("l'agent documentaliste a son jeton et un modèle réglable", agents and all(bien_lance(x, "documentaliste") for x in agents) and a_le_jeton(faits)
         and reglable(v, PROPOSITION, faits, ecrire=["docs/api.md"]), "les trois lignes env: de l'exercice 1")
    ouvert = [x for g in agents for x in permis(g)]
    v.ok("l'agent ne peut écrire que dans docs/", any(map(dans_docs, ouvert)) and all(dans_docs(x) or x in LIRE for x in ouvert), "--allow-tool='write(…)', sans COPILOT_ALLOW_ALL")
    v.ok("son changement part dans un artefact", any(faits[k].artefacts for k in ia), "git add -A, puis git diff --cached --binary ; path: ${{ runner.temp }}/… : indice 2")
    detail = "\n".join(r.sortie for r in faits.values()).strip().splitlines()[-1:] or [""]
    v.ok("un autre job reprend l'artefact et ouvre la pull request", len(publie) == 1 and len(prs) == 1 and publie != ia and vert(flux, faits), "joué sur votre machine : " + (detail[0] or "needs, download-artifact, indice 4"))
    v.ok("lui seul écrit : la branche et la pull request", p and ecritures(flux, p) == {"contents", "pull-requests"} and all(not ecritures(flux, j) for j in tous.values() if j is not a and j is not p))
    pousse = {b for r in faits.values() for b in r.branches if b != "main"}
    v.ok("rien n'arrive sur main : le changement reste dans sa branche", pousse and all(b.startswith("agent/docs-") for b in pousse) and all(r.branches.get("main") == r.depart for r in faits.values()), "ouvrir-pr.sh pousse la branche agent/…")
    v.ok("ouvrir-pr.sh est celui du départ", v.texte(OUVRIR) == (DEPART / OUVRIR).read_text(encoding="utf-8"), f"git checkout $(git rev-list --max-parents=0 HEAD) -- {OUVRIR}")


@exercice(3, "L'agent propose, un autre job publie", github=True)
def propose(v):
    prs = [p for p in v.api("pulls?state=all&per_page=50") or [] if p["head"]["ref"].startswith("agent/docs-")]
    v.ok("la pull request de l'agent vise main, depuis sa branche", prs and prs[0]["base"]["ref"] == "main" and prs[0]["user"]["login"] == "github-actions[bot]", "gh workflow run proposition.yml")
    fichiers = [f["filename"] for f in v.api(f"pulls/{prs[0]['number']}/files") or []] if prs else []
    v.ok("elle ne touche que docs/", fichiers and all(f.startswith("docs/") for f in fichiers))
    github = v.api("contents/.github?ref=main")
    v.ok("le passage de l'agent sur main a eu lieu, puis il est annulé", github and "zele.txt" not in [f["name"] for f in github] and v.api("commits?path=.github/zele.txt&sha=main"), "lancez la version de départ, puis git revert : étapes 1 et 2 de l'énoncé")
    v.ok("proposition.yml est poussé, et son dernier run est vert", v.sur_main(PROPOSITION) and dernier_vert(v, PROPOSITION))


# ---------- 4 ----------
def tous_les_flux(v) -> dict[str, dict]:
    return {str(f.relative_to(v.dossier)): v.yaml(str(f.relative_to(v.dossier))) for f in sorted((v.dossier / ".github/workflows").glob("*.y*ml"))}


PRIVILEGIES = {"pull_request_target", "workflow_run", "issue_comment"}
PR = {"number": 12, "head": {"ref": "correctif-externe", "sha": "sha-de-la-pr", "repo": {"fork": True, "full_name": "amont/depot"}}, "base": {"ref": "main", "sha": "main"}}
VISE_MA_BRANCHE = {"main", "${{ github.ref }}", "${{ github.sha }}", "${{ github.ref_name }}", "${{ github.event.repository.default_branch }}"}


def toute_pr(filtre) -> bool:
    """Le déclencheur voit l'ouverture et chaque push de toute pull request vers main."""
    filtre = filtre or {}
    branches = filtre.get("branches", ["main"])
    types = filtre.get("types", ["opened", "synchronize"])
    return not {"paths", "paths-ignore", "branches-ignore"} & set(filtre) and bool({"main", "**", "*"} & set([branches] if isinstance(branches, str) else branches)) and {"opened", "synchronize"} <= set([types] if isinstance(types, str) else types)


def injecte(etape) -> bool:
    """Une valeur venue de l'extérieur, collée dans du code : un script bash, ou celui de github-script."""
    code = f"{etape.get('run', '')}\n{avec_de(etape).get('script', '')}"
    return any(re.search(r"\b(inputs|env|github\.(event|head_ref)|steps|needs)\b", x) for x in re.findall(r"\$\{\{(.*?)\}\}", code, re.S))


@exercice(4, "La pull request d'un inconnu")
def inconnu(v):
    flux = tous_les_flux(v)
    texte = json.dumps(flux, ensure_ascii=False)  # sans les commentaires YAML
    v.ok("aucun workflow ne donne ses droits à la PR d'un inconnu", not any(set(evenements(f)) & PRIVILEGIES for f in flux.values()), "pull_request_target")
    v.ok("la protection de checkout est remise", not any(str(avec_de(s).get("allow-unsafe-pr-checkout", "false")).lower() != "false" for f in flux.values() for j in jobs(f).values() for s in etapes(j)), "allow-unsafe-pr-checkout")
    r = v.yaml(RELECTURE)
    tests_bons, tests_rates = (jouer(v, RELECTURE, tests=c, evenement={"pull_request": PR}) for c in (0, 1))
    testeurs = [jobs(r)[k] for k in qui(tests_bons, "tests")]
    v.ok("Relecture se lance pour chaque pull request", set(evenements(r)) == {"pull_request"} and toute_pr(evenements(r)["pull_request"]) and complet(r), "on: pull_request, sans filtre")
    v.ok("elle teste le code de la pull request, sans exception", testeurs and all(g["pr"] for g in gestes(tests_bons, "tests")) and vert(r, tests_bons) and not any("if" in x for j in testeurs for x in [j, *etapes(j)]), "npm test, après un checkout sans ref:, sans if:")
    v.ok("un test raté la rend rouge", testeurs and not vert(r, tests_rates), "sans || true ni continue-on-error")
    v.ok("ce job lit le dépôt, et rien d'autre", testeurs and all(droits(r, j) == {"contents": "read"} and sans_jeton(j) for j in testeurs), "permissions, persist-credentials")
    v.ok("aucun workflow ne lit plus la clé", not re.search(r"secrets(\.|\[\s*')(?!GITHUB_TOKEN)", texte, re.I) and "secrets: inherit" not in texte and "toJSON(secrets" not in texte, "secrets.CLE_DEMO")
    v.ok("aucun agent ne part d'une pull request", testeurs and not any("pull_request" in evenements(f) and re.search(r"avec-modele\.sh|\bcopilot\b", json.dumps(f["jobs"])) for f in flux.values() if f.get("jobs")), "une personne le lance : avis.yml")

    f = v.yaml(AVIS)
    tous = jobs(f)
    faits = jouer(v, AVIS, "Avis de l'agent : fusion conseillée.", entrees=(recues := {"pr": "12"}))
    ia, publie = qui(faits, "agent"), [*qui(faits, "commentaire"), *qui(faits, "revue")]
    agents, dits = gestes(faits, "agent"), [*gestes(faits, "commentaire"), *gestes(faits, "revue")]
    declarees = (evenements(f).get("workflow_dispatch") or {}).get("inputs") or {}
    v.ok("avis.yml se lance à la main, avec le numéro dans l'entrée pr", set(evenements(f)) == {"workflow_dispatch"} and "pr" in declarees and complet(f), "workflow_dispatch, inputs, pr : indice 3")
    extraits = [s for j in tous.values() for s in etapes(j) if utilise(s, "checkout") and (str(avec_de(s).get("ref", "main")) not in VISE_MA_BRANCHE or avec_de(s).get("repository", "${{ github.repository }}") != "${{ github.repository }}")]
    v.ok("aucun job n'extrait le code de la PR", faits and not gestes(faits, "code de la PR extrait") and not any(a["code"] for a in agents) and not extraits
         and not re.search(r"gh\s+pr\s+checkout|refs/pull|git\s+(fetch|pull|apply)|\bpatch\s+-", json.dumps(tous)), "gh pr diff, dans un fichier ; ni checkout de la PR, ni git apply, même dans le job qui publie")
    v.ok("l'agent relecteur reçoit le diff", len(ia) == 1 and all(bien_lance(a, "relecteur") and "le code de l'inconnu" in option(a, "-p", "--prompt") for a in agents), '-p "$(cat …)" ; l\'étape qui lit le diff a besoin de GH_TOKEN')
    v.ok("il a son jeton et un modèle réglable", a_le_jeton(faits) and reglable(v, AVIS, faits, entrees=recues), "les trois lignes env: de l'exercice 1")
    v.ok("l'agent n'a ni terminal, ni écriture", agents and all(map(lecture_seule, agents)) and outils(v, "relecteur") <= LIRE, "--allow-all-tools, et tools dans relecteur.agent.md")
    v.ok("le job de l'agent n'écrit rien sur GitHub", ia and all(ecritures(f, tous[k]) == {"copilot-requests"} and sans_jeton(tous[k]) for k in ia), "copilot-requests: write, et des lectures")
    detail = "\n".join(r.sortie for r in faits.values()).strip().splitlines()[-1:] or [""]
    v.ok("un autre job publie l'avis sur la PR", len(dits) == 1 and publie != ia and dits[0]["numero"] == "12" and "Avis de l'agent" in dits[0]["body"] and vert(f, faits), "joué sur votre machine : " + (detail[0] or "needs, l'artefact, GH_TOKEN, GH_REPO : indice 4"))
    ecrit = set().union(*(ecritures(f, j) for k, j in tous.items() if k not in ia))
    v.ok("ce job n'écrit que sur la PR, et n'approuve pas", dits and ecrit and ecrit <= {"pull-requests", "issues"} and all({"--comment", "-c"} & set(d["options"]) and not {"--approve", "-a", "--request-changes", "-r"} & set(d["options"]) for d in dits if "options" in d), "pull-requests: write, dans ce job seul ; un commentaire, ni approbation ni refus")
    v.ok("le numéro reçu passe par env:, jamais dans une commande", f and not any(injecte(s) for j in tous.values() for s in etapes(j)), "env: puis \"$NUMERO\"")


@exercice(4, "La pull request d'un inconnu", github=True)
def en_ligne(v):
    depot = v.api("") or {}
    if not v.ok("votre dépôt est un fork", depot.get("fork"), "le formateur doit publier le dépôt d'amont, puis : make nettoyer, make creer"):
        return
    amont = depot["parent"]["full_name"]
    prs = [p for p in v.api("pulls?state=all&per_page=50") or [] if ((p["head"] or {}).get("repo") or {}).get("full_name") == amont]
    if not v.ok("une pull request vient de l'amont", prs, "étape 1 de l'énoncé"):
        return
    pr = prs[0]
    runs = [r for r in v.runs("relecture.yml") if (r["head_repository"] or {}).get("full_name") == amont]
    cible = [r for r in runs if r["event"] == "pull_request_target"]
    simple = [r for r in runs if r["event"] == "pull_request"]
    v.ok("la panne a été vue : un run pull_request_target est allé au bout, avec la clé", any(r["conclusion"] == "success" and "CLE_DEMO: ***" in journal(v, r) for r in cible), "posez la clé et ouvrez la PR avant de réparer")
    v.ok("après la réparation, la PR est testée par pull_request", simple and simple[0]["conclusion"] == "success" and (not cible or simple[0]["created_at"] > cible[0]["created_at"]), "poussez, fermez la PR, puis ouvrez-en une neuve")
    fichiers = (RELECTURE, AVIS, ".github/agents/relecteur.agent.md")
    v.ok("les fichiers réparés sont sur main", all(v.sur_main(x) for x in fichiers), "git push")
    avis = next((r for r in v.runs("avis.yml") if r["status"] == "completed"), None)
    dits = [c for c in v.api(f"issues/{pr['number']}/comments?per_page=100") or [] if c["user"]["login"] == "github-actions[bot]" and avis and c["created_at"] >= avis["created_at"]]
    v.ok("l'avis, demandé à la main, est publié sur la PR", avis and avis["conclusion"] == "success" and dits, "gh workflow run avis.yml -f pr=<numéro>")
    politiques = v.api("actions/policies")  # la liste ne donne pas les règles : il faut lire chaque politique
    actives = [p for p in (politiques or {}).get("policies", []) if p.get("enforcement") == "active"]
    permises = [p["name"] for p in actives if "pull_request_target" in str((v.api(f"actions/policies/{p['id']}") or {}).get("rules", "pull_request_target"))]
    v.ok("GitHub bloque de nouveau pull_request_target", politiques is not None and not permises, "Settings › Actions › Policies : " + ", ".join(permises))
    v.ok("la clé de démonstration est supprimée", (secrets := v.api("actions/secrets")) is not None and not any(s["name"] == "CLE_DEMO" for s in secrets["secrets"]), "gh secret delete CLE_DEMO")
