# Corrigé : du plan à l'action

Les fichiers complets sont dans [`fichiers/`](fichiers/). Pour comparer : `make corrige A=plan-et-approbation`.

## 1. Classer le risque

Le piège est la **taille du diff**. Une ligne dans `infra/` ou dans un workflow est à haut risque, alors qu'un gros remaniement de `src/` couvert par des tests reste moyen. Lire un secret de production est critique : une fuite ne se rattrape pas.

## 2. Le workflow du cours

| Ce qui manquait | Symptôme |
|---|---|
| Un job qui dépose l'artefact `plan` | `Artifact not found` |
| `checkout` dans `apply` et `apply_auto` | `./scripts/apply.sh` introuvable, code 127 |
| Le téléchargement du plan dans ces deux jobs | Plan introuvable |
| Une validation | `Low` avec une majuscule, ou un risque absent, changent de chemin sans erreur |

`understated.json` modifie `.github/workflows/ci.yml` en se disant `low`. `validate-plan.sh` recalcule un **plancher** d'après les chemins touchés, et garde le plus élevé des deux. L'agent ne fixe pas seul son niveau d'autonomie.

Deux choix de sécurité : `propose` n'a aucun droit d'écriture, et la validation tourne dans un **autre** job, sur une machine que l'agent n'a pas touchée.

## 3. L'approbation

`environment: approval-required` ne crée aucune protection. Si l'environnement n'existe pas, GitHub le crée, avec zéro règle. Une faute de frappe dans le nom a le même effet.

La défense tient en trois contrôles, dans `apply` :

1. **l'empreinte** : le plan est celui que le job `plan` a validé ;
2. **l'approbation** : l'API du run dit qui a approuvé ; sans approbation, refus, même si l'environnement est mal réglé ;
3. **la fraîcheur** : si la branche a avancé pendant l'attente, il faut un nouveau plan.

Les trois passent **avant** `apply.sh`. Placés après, ils donnent un run rouge et un plan déjà appliqué. Et l'empreinte attendue vient du job `plan` : recalculée dans `apply`, elle serait toujours égale à elle-même.

Et une **liste fermée** : `contains(fromJSON('["medium", "high", "critical"]'), …)`.

## 4. Les déploiements

Le premier déploiement est tué à l'étape 1/3 ou 2/3 : la base de données est à jour, pas le trafic. Avec `cancel-in-progress: false`, le deuxième attend. Par défaut, GitHub ne garde qu'**un** run en attente : un troisième annulerait le deuxième. `queue: max` les garde tous.

## En dépôt privé, hors GitHub Enterprise

GitHub répond : *« Please ensure the billing plan supports the required reviewers protection rule »*. La [variante](variante-privee/.github/workflows/agent-apply.yml) remplace l'attente par un geste. On copie ce fichier dans `.github/workflows/`, et on supprime le job `apply` d'`agent-plan-apply.yml`. La personne relit le plan, puis lance `agent-apply` avec le numéro du run et l'empreinte.

```
gh workflow run agent-apply.yml -f run_id=<numéro> -f sha256=<empreinte>
```

Le workflow refuse un plan d'un autre workflow, d'un autre commit, en échec, déjà appliqué, ou dont l'empreinte diffère. `make verifier` reconnaît cette variante dans un dépôt privé.

Limite à dire : toute personne qui a le droit d'écriture peut lancer ce workflow, l'auteur du plan compris.

Sources : [Deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), [concurrency](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency). Essayé sur GitHub le 2026-12-17, et la variante sur un dépôt privé le 2026-12-20.
