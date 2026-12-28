# Brancher un serveur MCP, et garder la main

> 1 h 30 · domaine 2 · dépôt public · [corrigé](corrige/README.md)

Un **serveur MCP** donne des outils à un agent : lire vos tâches, ouvrir une issue, interroger une base. Celui de ce dépôt ne se branche pas, et son jeton est publié avec le code. Vous allez le réparer, ajouter le serveur de GitHub en lecture seule, terminer un **registre** (le catalogue des serveurs), puis écrire la **liste des serveurs permis**.

**Il faut** Node.js 22 ou plus, jq, et `gh` connecté.

Terminal Formation : à la racine. Terminal Dépôt : dans `travail/mcp`.

```bash
make creer A=mcp
```

**Le banc d'essai.** `node banc/essais.mjs` lance le vrai Copilot CLI avec un faux modèle, qui demande des outils dans un ordre fixé. Les serveurs MCP sont les vrais. Ni abonnement, ni crédit. La première fois, npm télécharge Copilot CLI (220 Mo une fois installé). Chaque ligne dit ce qu'on attend et, entre crochets, ce qu'on observe.

## 1. Le serveur qui ne se branche pas (panne à réparer)

`outils-mcp/serveur-taches.mjs` est un serveur **local** : Copilot le lance lui-même, par une commande, et lui parle par son entrée standard. Il a trois outils : `lister_taches`, `verifier_jeton` et `ajouter_note`, qui écrit dans un fichier.

*Terminal Dépôt* :

```
node banc/essais.mjs
```

Réparez `.mcp.json` :

1. Le banc dit `malformed`, et donne le nom de la clé racine attendue. `servers` est l'ancien format de VS Code.
2. Le jeton est écrit en clair. Remplacez sa valeur par `${TACHES_JETON}` : Copilot la lira dans l'environnement.
3. Ne demandez que les deux outils qui ne modifient rien.

Le jeton est dans l'historique de git : l'effacer du fichier ne suffit pas, il faut en **changer**. Choisissez-en un nouveau, pour votre terminal et pour GitHub :

```
export TACHES_JETON=$(openssl rand -hex 16)
gh secret set TACHES_JETON --body "$TACHES_JETON"
node banc/essais.mjs
```

Les trois lignes `taches` doivent être vertes. Une virgule de trop, et Copilot ignore le fichier sans rien dire : `jq . .mcp.json` la trouve. `export` ne vaut que dans ce terminal.

Vous pousserez à la fin de l'exercice 2 : jusque-là, les contrôles « sur GitHub » restent rouges.

<details><summary>Indice</summary>

`"tools"` prend une liste de noms. `["*"]` donne tout, y compris les outils que le serveur ajoutera demain.
</details>

**Question.** Le cours ajoute un serveur local avec l'adresse `http://localhost:3000`. Que faut-il avoir fait avant, dont `command` vous dispense ?

## 2. Le serveur distant de GitHub (autonome)

GitHub héberge son propre serveur MCP : `https://api.githubcopilot.com/mcp/`. Demandez-lui ce qu'il propose :

```
./scripts/outils-distants.sh
./scripts/outils-distants.sh 'X-MCP-Readonly: true'
./scripts/outils-distants.sh 'X-MCP-Readonly: true' 'X-MCP-Toolsets: issues'
```

Combien d'outils à chaque fois ? Lesquels, dans la première liste, ne donneriez-vous jamais à un agent sans surveillance ?

Votre agent doit seulement **lire les issues**. Ajoutez un serveur `github` dans `.mcp.json` :

[La forme d'un serveur distant](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers) :

- `"type": "http"`, et l'adresse dans `"url"` ;
- dans `"headers"` : l'autorisation `Bearer ${GITHUB_MCP_JETON}`, la lecture seule, et le groupe d'outils ;
- dans `"tools"` : les noms de ceux dont il a besoin, dont `list_issues`.

```
export GITHUB_MCP_JETON=$(gh auth token)
node banc/essais.mjs
```

Committez et poussez sur `main`. Sur GitHub, le même banc utilise le jeton du workflow, limité à `issues: read`.

<details><summary>Indice : la forme d'un en-tête</summary>

`"headers": { "Authorization": "Bearer ${…}", "X-MCP-Readonly": "true" }`
</details>

**Question.** Votre jeton `gh` peut fusionner une PR. Qu'est-ce qui empêche l'agent de le faire : `tools`, la lecture seule, ou le jeton ? Lequel tient encore si quelqu'un modifie `.mcp.json` ?

## 3. Le registre incomplet (panne à réparer)

Un registre est un catalogue : des fiches JSON, à des adresses imposées. Une entreprise y met ses serveurs approuvés, et VS Code ou Copilot y choisissent. Lancez celui du dépôt dans un troisième terminal, dans `travail/mcp` :

```
node registre/registre.mjs
```

« `EADDRINUSE` » : le port 8080 est pris. Essayez `node registre/registre.mjs 8090`, et changez le port dans les commandes.

Puis, terminal Dépôt :

```
curl -s http://127.0.0.1:8080/v0.1/servers | jq '.servers[].server | {name, version}'
curl -i http://127.0.0.1:8080/v0.1/servers/fr.exemple%2Ftaches/versions/1.9.0
curl -i http://127.0.0.1:8080/v0.1/servers/fr.exemple%2Ftaches/versions/latest
curl -i -X OPTIONS http://127.0.0.1:8080/v0.1/servers
```

[GitHub exige](https://docs.github.com/en/copilot/how-tos/administer-copilot/manage-mcp-usage/configure-mcp-registry) trois adresses et trois en-têtes. Complétez `registre/registre.mjs` :

| Adresse | Rend |
|---|---|
| `GET /v0.1/servers` | toutes les fiches |
| `GET /v0.1/servers/{nom}/versions/{version}` | une version précise |
| `GET /v0.1/servers/{nom}/versions/latest` | **la plus récente**, ou 404 si le serveur est inconnu |

| En-tête, dans **toutes** les réponses | Valeur |
|---|---|
| `Access-Control-Allow-Origin` | `*` |
| `Access-Control-Allow-Methods` | `GET, OPTIONS` |
| `Access-Control-Allow-Headers` | `Authorization, Content-Type` |

Avant de lire, un navigateur demande la permission avec une requête `OPTIONS` : répondez-y 204, avec les mêmes en-têtes.

Après chaque modification, arrêtez le registre (Ctrl-C) et relancez-le. Le vérificateur l'essaie avec **d'autres fiches** que celles du dépôt. Committez, poussez, puis :

```bash
make verifier A=mcp E=3
```

<details><summary>Indice 1 : la plus récente</summary>

Ni la première du fichier, ni la dernière, ni la dernière par ordre alphabétique : `1.10.0` vient après `1.9.0`. `a.localeCompare(b, "en", { numeric: true })` compare les nombres.
</details>
<details><summary>Indice 2 : les en-têtes</summary>

`reponse.setHeader(nom, valeur)`, tout en haut de la fonction, avant le premier `return`.
</details>

**Ce qu'on ne fait pas ici.** Brancher un registre demande une organisation avec Copilot Business ou Enterprise, et une adresse HTTPS. Le réglage : *Settings › Copilot › Policies*, champ **MCP Registry URL**, puis **Restrict MCP access to registry servers** : *Allow all* ou *Registry only*.

## 4. La liste des serveurs permis (panne à réparer)

Une entreprise peut poser sur chaque machine un fichier `managed-settings.json`. Copilot ne lance alors que [les serveurs de la liste](https://docs.github.com/en/copilot/how-tos/administer-copilot/manage-mcp-usage/configure-enterprise-allowlist). Le workflow « Banc d'essai MCP » pose le vôtre pour de vrai, puis essaie trois configurations.

1. Regardez le dernier run : `gh run view --web`, tableau « politique ». L'imposteur, `banc/imposteur.mjs`, se présente sous le nom `taches`. Passe-t-il ?
2. Corrigez `politique/managed-settings.json`. Une entrée reconnaît un serveur à **une** chose :

   | Clé | Reconnaît |
   |---|---|
   | `serverName` | le nom écrit dans `.mcp.json` |
   | `serverCommand` | la commande et ses arguments, exactement : `["node", "…"]` |
   | `serverUrl` | l'adresse, où `*` remplace n'importe quoi |

3. Vos deux serveurs doivent passer, et rien d'autre. Poussez, puis relisez le tableau.
4. Recopiez les noms de clés avec soin : si vous écrivez `allowedMcpServer`, sans « s », Copilot ignore la clé et **laisse tout passer**, sans un mot.

<details><summary>Indice</summary>

Qui choisit le nom d'un serveur ? Celui qui écrit `.mcp.json`. Et une adresse comme `https://api.githubcopilot.com*`, que laisse-t-elle passer ?
</details>

**Dans une vraie entreprise**, ce fichier peut aussi vivre une seule fois sur GitHub, dans le dépôt `.github-private` : [ce qu'on y range](../agents-personnalises/README.md#pour-aller-plus-loin--partager-avec-toute-lorganisation-lecture). Si les deux existent, un serveur doit être permis par les deux listes.

**Question.** Un agent modifie `outils-mcp/serveur-taches.mjs` lui-même. La commande n'a pas changé. La liste l'arrête-t-elle ? Que faut-il en plus ?

## Pour aller plus loin : les réglages de VS Code (lecture)

VS Code a deux niveaux de réglages. Des modèles commentés sont dans `cours/vscode/`, dans votre dépôt.

| Niveau | Vraie place | Vaut pour | Modèle |
|---|---|---|---|
| Projet | le dossier `.vscode/` du dépôt | toute l'équipe, dans ce projet | `cours/vscode/depot/` |
| Global | `settings.json` de l'utilisateur, hors du dépôt | vous, dans tous vos projets | `cours/vscode/utilisateur/` |

- **Le projet gagne** sur le global, clé par clé. Sauf pour les approbations de commandes d'une session Copilot : seul le global compte, sinon un dépôt cloné déciderait de ce que l'agent lance chez vous.
- **`.vscode/mcp.json`** garde l'ancien format, avec la clé `servers`, et Copilot CLI ne le lit pas. Pour un nouveau projet, écrivez `.mcp.json`.
- **Relisez `.vscode/` dans une PR** : une tâche peut démarrer à l'ouverture du dossier, si vous l'avez approuvé.

Sources : [Settings](https://code.visualstudio.com/docs/configure/settings), [Approvals](https://code.visualstudio.com/docs/agents/run/approvals), [Workspace Trust](https://code.visualstudio.com/docs/editing/workspaces/workspace-trust).

## Vérifier

```bash
make verifier A=mcp
make fait A=mcp
```

## À retenir

- **Serveur** : donne des outils. **Registre** : les fait connaître. **Liste des serveurs permis** : décide.
- Un serveur local est un programme qui a **vos** droits.
- Un secret publié se change, il ne s'efface pas.
- On demande les outils **un par un**, et la lecture seule au serveur lui-même.
- Un nom ne prouve rien : on autorise une commande ou une adresse.

**Et à l'examen.** Attendez-vous à la voie du cours : dans VS Code, *Configure tools › Add MCP server*, type HTTP, l'adresse de GitHub ; pour un serveur local, `http://localhost:3000` ; pour la liste, *Registry only*, où l'identifiant du serveur doit correspondre **exactement**. La documentation de GitHub conseille aujourd'hui `managed-settings.json`, et `.mcp.json` à la racine remplace `.vscode/mcp.json`.

**En dépôt privé**, rien ne change : les jobs comptent dans vos 2 000 minutes gratuites.
