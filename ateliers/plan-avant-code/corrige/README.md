# Corrigé : un plan avant le code

Les fichiers complets sont dans [`fichiers/`](fichiers/). Pour comparer : `make corrige A=plan-avant-code`.

## 1. La demande

| Constat | Anti-pattern |
|---|---|
| Ni but, ni périmètre, ni étapes | `sans-plan` |
| `permissions: write-all` | `trop-de-droits` |
| « C'est mieux » : d'après quoi ? | `raisonnement-cache` |
| « La CI passe, on peut fusionner » | `confiance-aveugle` |

La CI est verte **parce que** l'agent a supprimé le test qui surveillait l'ordre de tri. Elle ne mesure que ce qu'on lui fait mesurer.

Un bon contrat n'est pas long. Il dit surtout ce qui **ne doit pas bouger** : sans *Out of bounds*, changer le tri paraît une bonne idée.

## 2. Le contrôle

| Version | Sur la PR ratée |
|---|---|
| Cours : le modèle existe-t-il ? | Vert, pour toutes les PR, pour toujours |
| La description a-t-elle un plan complet ? | Rouge, puis vert dès qu'on écrit un beau plan |
| Et les fichiers changés sont-ils dans le contrat ? | Rouge : `hors du contrat : .github/workflows/ci.yml` |

**Pourquoi le contrat, et pas *Scope* ?** C'est l'agent qui écrit *Scope*. S'il veut toucher à `ci.yml`, il lui suffit de l'y ajouter. La demande, elle, vient de vous.

Quatre détails qui comptent. Les deux derniers vont plus loin que l'énoncé, et le vérificateur ne les exige pas :

- `edited` dans `types` : sinon, une description corrigée ne relance rien, et une description **vidée** après coup reste verte.
- La description passe par `env`. Collée dans `run:`, une description contenant `$(…)` s'exécuterait sur la machine du workflow.
- Le `checkout` prend `base.sha` : le `plan.mjs` utilisé est celui de `main`, pas celui que la PR aurait modifié.
- `gh pr diff --name-only` ne montre que le nouveau nom d'un fichier déplacé. Le corrigé demande aussi l'ancien à l'API : sortir un fichier de `.github/` est un changement dans `.github/`.

**Limites.** Une PR peut modifier `plan-gate.yml` lui-même : essayé le 2026-12-17, `require-plan` devient vert et la PR peut être fusionnée, règle active. Il faut un propriétaire sur `.github/`, avec relecture exigée : atelier `garde-fous`. Et sur un dépôt public, n'importe qui peut ouvrir une issue : une équipe n'accepterait comme contrat qu'une issue portant le label `plan-approuve`, que seules les personnes du projet peuvent poser.

## 3. Les deux temps

Avant : **aucune** décision humaine. Le plan existait, mais il arrivait en même temps que le code.

| | `planifier` | `executer` |
|---|---|---|
| Déclenché par | label `agent` | label `plan-approuve`, posé par une personne |
| `contents` | `read` | `write` |
| Plan | l'écrit, le vérifie, le publie | reprend celui qui a été lu |

« N'écris pas de code » serait une consigne. `contents: read` est une limite : même un agent qui se trompe ne peut rien pousser.

Le plan est structuré parce que l'agent **remplit un modèle**. Avec l'ancien modèle, « Décrivez votre changement », il rend une phrase vague, et le contrôle la refuse.

**L'agent peut-il s'approuver lui-même ?** Il a `issues: write` : il peut poser le label `plan-approuve`. Essayé le 2026-12-17 : le label apparaît, mais aucun run ne part, car GitHub ignore les événements créés avec le `GITHUB_TOKEN`. Avec un jeton personnel ou celui d'une application, le run partirait. Ne donnez donc jamais un tel jeton au job qui planifie.

Un commentaire peut être modifié après l'accord. Pour un plan à haut risque, on approuve une **empreinte** : c'est l'atelier `plan-et-approbation`.

**Le renommage dans la documentation** : non. C'est l'option B du cours, plan et code dans la même PR. Attendre un accord avant chaque petite chose fait perdre l'attention de ceux qui approuvent.

Sources : [événements qui déclenchent un workflow](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request), [injection dans les workflows](https://docs.github.com/en/actions/concepts/security/script-injections), [modèles de PR](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/creating-a-pull-request-template-for-your-repository).
