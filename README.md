# Formation pratique « GitHub et IA agentique »

Pratiquer ce qu'enseigne la certification GH-600 (*Developing in Agentic AI Systems*) : de vrais workflows, de vraies PR, de vraies pannes, dans vos propres dépôts GitHub.

## Vous arrivez, ou vous reprenez ? Une seule commande

```bash
make
```

Elle dit où vous en êtes et ce qu'il y a à faire maintenant. `make suivant` valide l'étape et montre la suivante. Toutes les commandes `make` se tapent ici, à la racine.

Chaque atelier suit les mêmes étapes : **lire** ce que l'examen attend, **créer** votre dépôt, **faire** les exercices un par un, **réviser** avec le quiz. Un exercice ne passe que si son contrôle est vert.

Deux façons de faire les exercices, à changer quand vous voulez :

| Mode | Ce que vous recevez |
|---|---|
| `make mode M=autonome` | L'énoncé et ses indices : vous cherchez |
| `make mode M=pas-a-pas` | Chaque geste, avec sa raison : vous le faites |

Bloqué sur un seul exercice ? `make pas-a-pas` donne ses gestes. Le pas à pas existe pour l'atelier `actions-socle` ; les autres suivent.

**Il faut** : un compte GitHub gratuit, [GitHub CLI](https://cli.github.com) connecté (`gh auth login`), git, jq et Python 3.11 ; Node.js 22 pour quelques ateliers, qui le disent. Ni abonnement Copilot, ni carte bancaire.

## Les ateliers

Chacun se joue seul, sans avoir fait les autres. Il crée son propre dépôt, avec tout son contenu.

<!-- sommaire : généré par make briques -->
| Atelier | Sujet | Durée | Dépôt |
|---|---|---|---|
| [`actions-socle`](ateliers/actions-socle/README.md) | Déclencheurs, jobs, logs, artefacts, outputs, contextes, et un contrôle qu'on ne contourne pas | 1 h 30 | public |
| [`plan-avant-code`](ateliers/plan-avant-code/README.md) | Contrat de tâche, modèle de PR, contrôle qui lit vraiment le plan, agent qui attend l'accord avant de coder | 1 h 30 | public |
| [`plan-et-approbation`](ateliers/plan-et-approbation/README.md) | Classer le risque, valider un plan d'agent, n'exécuter le haut risque qu'après l'accord d'une personne | 1 h 30 | public |
| [`agents-personnalises`](ateliers/agents-personnalises/README.md) | Fichier .agent.md, choix des outils, règles par chemin, limites à l'écriture, préparation de l'environnement, skill | 1 h 50 | public |
| [`mcp`](ateliers/mcp/README.md) | Serveur MCP local et serveur distant de GitHub, registre, liste des serveurs permis | 1 h 30 | public |
| [`agent-dans-la-ci`](ateliers/agent-dans-la-ci/README.md) | Copilot CLI dans un workflow : l'assembler, contrôler son travail, lui faire proposer une PR, et le protéger des PR venues d'un fork | 2 h 45 | public |
| [`jetons-et-perimetres`](ateliers/jetons-et-perimetres/README.md) | Limiter ce qu'un agent peut lire et écrire : GITHUB_TOKEN, jeton à périmètre fin, secret d'environnement | 1 h 30 | privé |
| `echouer-proprement` | Erreurs, retries bornés, retour arrière, escalade, traçabilité | | *à écrire* |
| `memoire-et-derive` | Mémoire, état durable, reprise, dérive, rétention | | *à écrire* |
| `evaluer-et-regler` | Scans, signaux d'évaluation, diagnostic, réglage | | *à écrire* |
| `multi-agent` | Orchestration, fan-out et fan-in, handoffs, isolation | | *à écrire* |
| `conflits-et-cycle-de-vie` | Conflits, exécutions bloquées, ajout et retrait d'agents | | *à écrire* |
| [`garde-fous`](ateliers/garde-fous/README.md) | CODEOWNERS, contrôle d'approbation humaine exigé par un ruleset, hook qui bloque une commande | 1 h 30 | public |
| [`projet-final`](ateliers/projet-final/README.md) | Un changement complet, avec un modèle Claude réglable par rôle : tri, plan approuvé, code, contrôles et relecture exigés, production et son secret | 3 h 30 | public |
<!-- fin du sommaire -->

Dans un atelier : `README.md` est l'énoncé, `corrige/` la solution expliquée.

## GitHub workflow ou GitHub Agentic Workflow ?

Deux noms proches, deux choses différentes :

| | Ce que c'est | Dans cette formation |
|---|---|---|
| **GitHub workflow** | Un fichier YAML que GitHub Actions exécute : vous écrivez chaque étape | Pratiqué dans les ateliers, à partir d'[`actions-socle`](ateliers/actions-socle/README.md) |
| **GitHub workflow qui lance un agent** | Le même fichier YAML, dont une étape appelle un agent, ici Copilot CLI | Pratiqué dans [`agent-dans-la-ci`](ateliers/agent-dans-la-ci/README.md) et `projet-final` |
| **GitHub Agentic Workflow** (`gh aw`) | Un fichier Markdown : vous écrivez l'objectif et les limites, et `gh aw compile` en tire un workflow | À lire, pas à lancer : [la comparaison et un exemple](ateliers/agent-dans-la-ci/README.md#pour-aller-plus-loin--github-agentic-workflows-lecture) |

**Le piège est la ligne du milieu** : un workflow YAML qui appelle Copilot CLI n'est pas un « GitHub Agentic Workflow », même si un agent y travaille. Ce nom désigne l'outil `gh aw`. Pour les reconnaître : une source `.yml` écrite à la main, ou une source `.md` avec son `.lock.yml`.

## Le quiz pratique

Le quiz pratique et ses mini-cours sont remis par le formateur, avec l'application **Quiz Content Manager** pour les jouer.

## Sans crédit ni forfait

Les jobs sont gratuits sur un dépôt public. En privé, GitHub offre 2 000 minutes par mois. Pour ne dépendre d'aucun quota, votre machine peut exécuter les jobs, dans des conteneurs Docker jetables :

```
make runner A=<atelier> N=2
make modele
```

`make runner` se lance dans un terminal à part ; Ctrl-C l'arrête. `make modele` installe un petit modèle local pour Copilot CLI, sans compte Copilot.

Les workflows ne changent pas. Sur un dépôt public, `make runner` refuse de démarrer si une PR extérieure pouvait lancer du code chez vous.

Les autres raisons d'avoir son propre runner, comme un serveur joignable seulement depuis le réseau de l'entreprise : [quand faut-il ses propres runners ?](ateliers/agent-dans-la-ci/README.md#pour-aller-plus-loin--quand-faut-il-ses-propres-runners--lecture)

## Pour aller plus loin

Réviser la théorie : le parcours de Microsoft Learn qui prépare la certification GH-600.
