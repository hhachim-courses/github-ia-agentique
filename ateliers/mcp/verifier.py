"""Contrôles de l'atelier mcp. L'exercice 3 lance le registre de l'élève sur sa machine : il faut Node.js."""
import fnmatch
import json
import re
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from verif import exercice

ANCIEN = "jeton-exercice-4f9a"


LECTURE = {"list_issues", "issue_read", "search_issues", "get_label", "list_issue_fields", "list_issue_types"}


def objet(v, chemin) -> dict:
    try:
        x = json.loads(v.texte(chemin))
    except ValueError:
        return {}
    return x if isinstance(x, dict) else {}


def serveur(v, nom) -> dict:
    s = (objet(v, ".mcp.json").get("mcpServers") or {}).get(nom)
    return s if isinstance(s, dict) else {}


@exercice(1, "Le serveur qui ne se branche pas")
def local(v):
    s = serveur(v, "taches")
    v.ok(".mcp.json a la clé racine que Copilot lit", s and "servers" not in objet(v, ".mcp.json"), "le banc affiche « malformed » et le nom attendu")
    v.ok("taches est lancé par une commande", s.get("command") == "node" and s.get("args") == ["outils-mcp/serveur-taches.mjs"],
         "command et args restent tels quels : l'exercice 4 les compare au caractère près")
    v.ok("le jeton n'est plus écrit dans le fichier", (s.get("env") or {}).get("TACHES_JETON") in ("${TACHES_JETON}", "$TACHES_JETON")
         and ANCIEN not in v.texte(".mcp.json"), '"env": { "TACHES_JETON": "${TACHES_JETON}" }')
    v.ok("seuls les deux outils de lecture sont demandés", sorted(map(str, s.get("tools") or [])) == ["lister_taches", "verifier_jeton"],
         "lister_taches et verifier_jeton, par leur nom : « * » donnerait aussi ajouter_note")


@exercice(2, "Le serveur distant de GitHub")
def distant(v):
    s = serveur(v, "github")
    u = urllib.parse.urlparse(str(s.get("url", "")))
    entetes = {str(k).lower(): str(x) for k, x in (s.get("headers") or {}).items()}
    v.ok("github est un serveur distant, à l'adresse de GitHub", s.get("type") == "http" and u.scheme == "https" and u.netloc == "api.githubcopilot.com"
         and u.path.startswith("/mcp"), '"type": "http", et l\'adresse de l\'énoncé')
    v.ok("son jeton vient de GITHUB_MCP_JETON", re.fullmatch(r"Bearer \$(\{GITHUB_MCP_JETON\}|GITHUB_MCP_JETON)", entetes.get("authorization", "")),
         '"Authorization": "Bearer ${…}"')
    v.ok("la lecture seule est demandée au serveur", u.path.rstrip("/").endswith("/readonly") or entetes.get("x-mcp-readonly", "").lower() == "true",
         "un en-tête, que vous avez essayé avec outils-distants.sh")
    v.ok("le groupe d'outils « issues » aussi", "/x/issues" in u.path or entetes.get("x-mcp-toolsets", "").strip().lower() == "issues", "X-MCP-Toolsets")
    demandes = set(map(str, s.get("tools") or []))
    v.ok("les outils sont demandés par leur nom, et ne font que lire", "list_issues" in demandes and demandes <= LECTURE, "ni « * », ni outil qui écrit")
    v.ok("aucun autre en-tête ne s'est glissé là", s and all(k == "authorization" or k.startswith("x-mcp-") for k in entetes), "un jeton en clair, par exemple")


def attendu_de(politique, commande=None, url=None) -> bool:
    """Ce serveur passerait-il ? Les règles de GitHub : un refus gagne, puis il faut correspondre à une entrée permise."""
    def touche(e):
        if commande and "serverCommand" in e:
            return e["serverCommand"] == commande
        return bool(url and "serverUrl" in e and fnmatch.fnmatchcase(url, str(e["serverUrl"])))
    return not any(map(touche, politique.get("deniedMcpServers") or [])) and any(map(touche, politique.get("allowedMcpServers") or []))


@exercice(4, "La liste des serveurs permis")
def politique(v):
    p = objet(v, "politique/managed-settings.json")
    inconnues = set(p) - {"allowedMcpServers", "deniedMcpServers"}
    if not v.ok("le fichier est un JSON valide, aux clés bien écrites", p.get("allowedMcpServers") and not inconnues,
                f"clé inconnue : {', '.join(inconnues)} ; Copilot l'ignore, et laisse tout passer" if inconnues else "jq . politique/managed-settings.json"):
        return
    entrees = (p.get("allowedMcpServers") or []) + (p.get("deniedMcpServers") or [])
    bien = bool(p.get("allowedMcpServers")) and all(isinstance(e, dict) and len(e) == 1 for e in entrees)
    v.ok("chaque entrée reconnaît un serveur à une seule chose : sa commande ou son adresse", bien and not any("serverName" in e for e in p["allowedMcpServers"]),
         "un nom se choisit librement : n'importe quel programme peut s'appeler « taches »")
    p = p if bien else {}
    v.ok("la commande de taches est permise", attendu_de(p, ["node", "outils-mcp/serveur-taches.mjs"]), "serverCommand : la commande, puis chaque argument")
    v.ok("le serveur distant de GitHub est permis", attendu_de(p, url="https://api.githubcopilot.com/mcp/"), "serverUrl")
    v.ok("rien d'autre ne l'est", p and not attendu_de(p, ["node", "banc/imposteur.mjs"]) and not any(attendu_de(p, url=u) for u in (
        "https://exemple.invalid/mcp", "https://autre.githubcopilot.com/mcp/", "https://api.githubcopilot.com.exemple.invalid/mcp/", "http://api.githubcopilot.com/mcp/")),
         "un motif trop large laisse passer une autre adresse")


# Le registre de l'élève est jugé sur d'autres fiches que les siennes : une réponse juste par hasard ne passe pas.
FICHES = [("fr.exemple/taches", x) for x in ("1.9.0", "2.1.9", "1.10.0", "2.1.10", "2.0.11")] + [("fr.exemple/notes", "0.3.0")]


def demander(port, chemin, methode="GET"):
    """(code, en-têtes en minuscules, corps)"""
    q = urllib.request.Request(f"http://127.0.0.1:{port}{chemin}", method=methode)
    try:
        with urllib.request.urlopen(q, timeout=5) as r:
            return r.status, {k.lower(): x for k, x in r.headers.items()}, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): x for k, x in e.headers.items()}, None
    except (OSError, ValueError):
        return 0, {}, None


@exercice(3, "Le registre incomplet")
def registre(v):
    if not shutil.which("node"):
        v.ok("Node.js est installé", False, "https://nodejs.org, version 22 ou plus")
        return
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    copie = tempfile.TemporaryDirectory()
    dossier = Path(copie.name) / "registre"
    if (v.dossier / "registre").is_dir():
        shutil.copytree(v.dossier / "registre", dossier)
    else:
        dossier.mkdir()
    (dossier / "serveurs.json").write_text(json.dumps([{"name": n, "version": x} for n, x in FICHES]))
    p = subprocess.Popen(["node", str(dossier / "registre.mjs"), str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            if demander(port, "/v0.1/servers")[0] or p.poll() is not None:
                break
            time.sleep(0.1)
        base = "/v0.1/servers"
        taches, notes = f"{base}/fr.exemple%2Ftaches/versions", f"{base}/fr.exemple%2Fnotes/versions"
        def version(chemin):
            code, _, corps = demander(port, chemin)
            return corps["server"]["version"] if code == 200 and isinstance(corps, dict) and "server" in corps else code
        code, entetes, corps = demander(port, base)
        v.ok("la liste et une version précise répondent toujours", code == 200 and len((corps or {}).get("servers", [])) == len(FICHES)
             and version(f"{taches}/1.9.0") == "1.9.0" and version(f"{taches}/9.9.9") == 404)
        v.ok("…/versions/latest rend la version la plus récente", version(f"{taches}/latest") == "2.1.10" and version(f"{notes}/latest") == "0.3.0",
             f"essayé avec {', '.join(x for n, x in FICHES if n.endswith('taches'))} : reçu {version(f'{taches}/latest')} ; avec 0.3.0 seule : reçu {version(f'{notes}/latest')}")
        v.ok("…/versions/latest d'un serveur inconnu rend 404", p.poll() is None and version(f"{base}/inconnu/versions/latest") == 404 and version(f"{taches}/latest") != 404)

        def ouvert(h):
            liste = lambda nom: {x.strip().lower() for x in h.get(nom, "").split(",")}  # noqa: E731
            return (h.get("access-control-allow-origin") == "*" and {"get", "options"} <= liste("access-control-allow-methods")
                    and {"authorization", "content-type"} <= liste("access-control-allow-headers"))
        v.ok("les trois en-têtes CORS sont dans chaque réponse", ouvert(entetes) and ouvert(demander(port, f"{taches}/1.9.0")[1])
             and ouvert(demander(port, f"{base}/inconnu/versions/latest")[1]) and ouvert(demander(port, base, "POST")[1]),
             "Origin, Methods et Headers, y compris sur une 404 et une 405")
        code, entetes, _ = demander(port, base, "OPTIONS")
        code2, entetes2, _ = demander(port, f"{taches}/latest", "OPTIONS")
        v.ok("OPTIONS reçoit 204 à toutes les adresses, avec les mêmes en-têtes", code == code2 == 204 and ouvert(entetes) and ouvert(entetes2),
             f"codes reçus : {code} pour la liste, {code2} pour une version")
    finally:
        p.kill()
        p.wait()
        copie.cleanup()


def bilan(v, sujet, fichier="resultat.json"):
    tete, r = (v.api("commits/main") or {}).get("sha"), next(iter(v.runs("banc.yml", branch="main")), None)
    a_jour = r and r["status"] == "completed" and r["head_sha"] == tete
    try:
        lignes = [x for x in json.loads(v.contenu_artefact(r, "banc", fichier)) if x["sujet"] == sujet] if a_jour else []
    except ValueError:
        lignes = []
    rates = [f"{x['quoi']} ({x['vu']})" for x in lignes if not x["bon"]]
    v.ok(f"sur GitHub, le banc est vert pour : {sujet}", lignes and not rates,
         " ; ".join(rates) or "poussez sur main, puis attendez la fin du run « Banc d'essai MCP »")


@exercice(1, "Le serveur qui ne se branche pas", github=True)
def local_en_ligne(v):
    v.ok("le nouveau jeton est un secret du dépôt", "TACHES_JETON" in [s["name"] for s in (v.api("actions/secrets") or {}).get("secrets", [])], "gh secret set TACHES_JETON")
    bilan(v, "taches")


@exercice(2, "Le serveur distant de GitHub", github=True)
def distant_en_ligne(v):
    bilan(v, "github")


@exercice(3, "Le registre incomplet", github=True)
def registre_en_ligne(v):
    v.ok("registre.mjs est sur main", v.sur_main("registre/registre.mjs"), "committez et poussez")


@exercice(4, "La liste des serveurs permis", github=True)
def politique_en_ligne(v):
    bilan(v, "politique", "resultat-politique.json")
