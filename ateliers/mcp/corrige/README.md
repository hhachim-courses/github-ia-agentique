# Corrigé : brancher un serveur MCP

Les fichiers complets sont dans [`fichiers/`](fichiers/). Pour comparer : `make corrige A=mcp`.

## 1. Le serveur local

| Défaut | Effet |
|---|---|
| `servers` au lieu de `mcpServers` | `Skipping workspace MCP config … malformed: mcpServers: Required`. L'agent travaille sans l'outil, et le run est vert |
| Jeton en clair | Public, et dans l'historique pour toujours |
| `"tools": ["*"]` | `ajouter_note` écrit dans le dépôt |

**`http://localhost:3000`** suppose un serveur **déjà démarré**, par vous, à chaque fois. Avec `command`, Copilot le lance et l'arrête. Essayé : sans serveur démarré, l'adresse du cours donne « 1 failed ».

Si la variable n'existe pas, le serveur reçoit le texte `${TACHES_JETON}`, tel quel. D'où l'outil `verifier_jeton`.

## 2. Le serveur distant

Relevé le 2026-12-17, avec un jeton `gh` ordinaire, sans abonnement Copilot :

| Demande | Outils |
|---|---|
| rien | 47, dont `merge_pull_request`, `push_files`, `delete_file` |
| `X-MCP-Readonly: true` | 28 |
| et `X-MCP-Toolsets: issues` | 6 |

Ces nombres changent avec le service. Un nom de groupe inconnu donne **0 outil, sans erreur**.

**Qui empêche la fusion ?** Les trois, mais ils ne se valent pas. `tools` et la lecture seule sont écrits dans `.mcp.json` : qui modifie le fichier les retire. Le **jeton** tient encore : celui du workflow n'a que `issues: read`. Sur votre poste, `gh auth token` a tous vos droits ; pour un usage durable, créez un jeton à périmètre fin (atelier `jetons-et-perimetres`).

Adresses équivalentes : `…/mcp/readonly` et `…/mcp/x/issues/readonly`.

## 3. Le registre

Deux oublis : `latest`, et les en-têtes CORS. Sans eux, un client qui tourne dans une page web reçoit la réponse mais n'a pas le droit de la lire.

Trois réponses fausses, et plausibles, pour `latest` : la première du fichier (1.2.0), la dernière (1.9.0), la dernière par ordre alphabétique (1.9.0). Les versions se comparent nombre par nombre, sur les trois nombres.

Les en-têtes valent aussi pour les erreurs : sans eux, le client voit « refusé » au lieu de « introuvable ».

Une version plus ancienne reste servie : qui l'a épinglée en a besoin.

## 4. La liste

Essayé avec Copilot CLI 1.0.128, dans un conteneur et sur GitHub :

| Réglage | `taches` | Imposteur nommé `taches` |
|---|---|---|
| aucun | passe | **passe** |
| `serverName: taches` | passe | **passe** |
| `serverCommand: [node, outils-mcp/serveur-taches.mjs]` | passe | bloqué |
| `allowedMcpServers: []` | bloqué | bloqué |

- Un refus (`deniedMcpServers`) l'emporte toujours.
- Rien ne s'affiche quand un serveur est bloqué en mode `-p` : l'agent n'a pas l'outil, c'est tout.
- Un fichier invalide, ou une entrée à deux clés, empêche Copilot de **démarrer** : il échoue fermé.
- Une **clé mal écrite** (`allowedMcpServer`) échoue **ouverte** : elle est ignorée, et l'imposteur passe. D'où l'intérêt de voir la liste refuser quelque chose avant d'y croire.
- `https://api.githubcopilot.com*` accepte aussi `https://api.githubcopilot.com.pirate.example`. Gardez la barre oblique.

**Le fichier modifié.** La liste compare la commande, pas le contenu : elle laisse passer. Il faut en plus un propriétaire sur `outils-mcp/` et `.mcp.json` dans CODEOWNERS, avec relecture exigée (atelier `garde-fous`). Pour un serveur installé par `npx` ou Docker, épinglez la version.

La documentation dit que cette liste ne couvre pas les serveurs déclarés dans un `.agent.md`. Le CLI essayé les bloque pourtant : ne comptez pas dessus.

Sources : [allow list](https://docs.github.com/en/copilot/how-tos/administer-copilot/manage-mcp-usage/configure-enterprise-allowlist), [registre](https://docs.github.com/en/copilot/how-tos/administer-copilot/manage-mcp-usage/configure-mcp-registry), [MCP dans Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers).
