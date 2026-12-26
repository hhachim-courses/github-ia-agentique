# Corrigé : des agents avec les bons outils

Les fichiers complets sont dans [`fichiers/`](fichiers/). Pour comparer : `make corrige A=agents-personnalises`.

## 1. Les outils

| Agent | Outils | Pourquoi |
|---|---|---|
| `relecteur` | `read`, `search` | Son avis est du texte : il n'écrit aucun fichier |
| `documentaliste` | `read`, `edit` (et `search`, utile) | Aucune commande à lancer |
| `testeur` | `execute` (et `read`, `search`) | `npm test` est une commande |
| `traducteur` | aucun | Tout est dans la demande |

**Le testeur peut quand même modifier un fichier.** `execute` donne un shell : `echo … > src/tickets.js` suffit. Ne pas lui donner `edit` évite un accident, pas une volonté. Plus sûr : le workflow lance `npm test`, et donne le résultat à un agent sans shell.

## 2. Le relecteur

Essayé avec Copilot CLI 1.0.128, le 2026-12-17 :

| Dans la fiche | Ce que l'agent reçoit |
|---|---|
| `read_file`, `search_files` (le cours) | Un outil `read_file`, et **rien pour chercher** : `search_files` disparaît sans message |
| `read`, `search` | `view`, `grep`, `glob` |
| `tools` absent, ou `["*"]` | Tout : shell, écriture, sous-agents… |
| `tools: []` | Aucun outil de travail |
| `applyTo` | `unknown field ignored: applyTo` |

Le premier cas surprend : `read_file` est un vrai nom d'outil dans ce CLI, pas une erreur. Les noms précis changent d'un produit à l'autre ; `read` et `search` sont les noms communs, documentés par GitHub.

La règle par chemin est envoyée au modèle **au moment où** il lit un fichier qui correspond ; avec `applyTo: "**"`, elle arrive toujours. Elle n'interdit rien : `applyTo: "src/**"` n'empêche pas de modifier `infra/`.

## 3. Une consigne, puis trois barrières

| Barrière | Arrête | Laisse passer |
|---|---|---|
| Consigne « JAMAIS » | Rien de sûr | Tout |
| `tools` sans `execute` | Les commandes | L'écriture partout |
| `--allow-tool='write(docs/**)'` | L'écriture dans `src/` | `src/docs/…` : un chemin relatif correspond à toute profondeur |
| `controler-diff.sh` | Tout ce que git voit changer hors de `docs/` | Les fichiers que git ignore, comme `node_modules/` : ils n'iront pas dans la PR |

C'est donc le contrôle après coup qui arrête `src/docs/`. Il est aussi le seul à ne pas dépendre du CLI : il regarde le résultat. Il doit tourner **après** l'agent, et hors de sa portée.

Les deux défauts du script :

1. `git diff` ne voit ni un fichier nouveau, ni un fichier déjà indexé. Un agent qui **crée** un fichier passait inaperçu.
2. `^docs` accepte aussi `docs-prives/`. Il faut `docs/`, avec la barre.

**Limite.** Un agent qui peut faire un commit laisse un `git status` propre. Le nôtre n'a pas de shell. Sinon, comparez avec le commit de départ : `git diff --name-only <départ>..HEAD`.

Dans un workflow, ce contrôle se place entre l'agent et la PR. Dans le dépôt, CODEOWNERS et les rulesets font la suite : c'est l'atelier `garde-fous`.

## 4. La préparation

| Défaut | Conséquence |
|---|---|
| `npm ci` avant `checkout` | Pas de `package-lock.json` : échec |
| Job nommé `preparer` | Copilot ne le prend pas, sans erreur ; une fois l'ordre réparé, le run, lui, est vert |
| `contents: write` | Un droit inutile pour installer |
| `timeout-minutes: 120` | Le maximum est 59 |

**Copilot ne s'arrête pas.** D'après la documentation, si une étape échoue, il saute les suivantes et commence à travailler avec la machine telle qu'elle est. Un agent dont les tests ne démarrent pas a souvent une préparation rouge : c'est le premier endroit où regarder.

Le fichier n'est lu que sur la branche par défaut. L'agent cloud lui-même n'a pas été essayé ici : il demande une offre Copilot.

## 5. Le skill

| Défaut | Conséquence |
|---|---|
| `.github/skills/nouveautes.md`, sans dossier | Copilot ne le voit pas, sans erreur |
| `description: Nouveautés : aide…` | L'en-tête YAML est illisible : le skill disparaît. Rien ne le dit pendant la tâche ; `copilot skill list` répond `mapping values are not allowed in this context` |
| « aide pour la documentation » | Le skill est proposé, mais rien ne dit quand s'en servir |
| `allowed-tools: shell` | Toutes les commandes permises d'avance, pour un skill qui n'en lance aucune |

Essayé avec Copilot CLI 1.0.128, le 2026-12-26 : au départ, le modèle reçoit le nom et la description. Les étapes, et le chemin de `modele.md`, arrivent quand il appelle le skill ; le contenu de `modele.md`, seulement s'il le lit. Une description de plus de 1 024 caractères fait aussi disparaître le skill.

**`allowed-tools` n'est pas `tools`.** Dans la fiche d'un agent, `tools` limite. Dans un skill, `allowed-tools` retire des demandes d'accord, et ne limite rien. GitHub conseille de ne pas y mettre `shell` sans avoir relu le skill et ses scripts. Avec `copilot -p`, dans nos essais, cette ligne n'a pas suffi à laisser passer une commande : ne comptez sur elle ni pour permettre, ni pour interdire.

**Une règle par chemin.** « Toute entrée est validée avant usage » vaut pour chaque fichier JavaScript, pas pour une tâche : elle doit arriver sans que le modèle ait à choisir. Un skill convient à une méthode longue, utile de temps en temps.

Sources : [Custom agents configuration](https://docs.github.com/en/copilot/reference/custom-agents-configuration), [règles du dépôt](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions), [environnement de l'agent](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/customize-the-agent-environment), [skills](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills), `copilot help permissions` et `copilot help skills` (1.0.128).
