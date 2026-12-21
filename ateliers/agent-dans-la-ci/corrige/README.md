# Corrigé : un agent dans la CI

Les fichiers complets sont dans [`fichiers/`](fichiers/). Pour comparer : `make corrige A=agent-dans-la-ci`.

## 1. Les neuf morceaux

| Morceau | Ce qui n'allait pas |
|---|---|
| `schedule` hors de `on:` | Même remis sur plusieurs lignes, GitHub y voit une clé du workflow qu'il ne connaît pas : fichier refusé |
| Tabulations, `with:` et `run:` sur une seule ligne | YAML les refuse avant même de lire le contenu |
| `permissions` | Sans `copilot-requests: write`, le jeton du workflow ne peut pas appeler Copilot |
| `npx @github/copilot-cli` | 404 sur npm. `github/copilot-cli` est le nom du **dépôt**, le paquet est `@github/copilot` |
| `run: \| npx …` sur trois lignes | Sans `\`, la première ligne lance `copilot` tout seul : « No prompt provided », code 1. Avec le lanceur de l'atelier : « Il manque --agent » |
| Node 18 | La documentation demande 22 ou plus. Il a encore marché lors d'un essai : « non pris en charge », pas « ne marche pas » |

`persist-credentials: false` : sinon, `checkout` laisse le jeton dans le dossier que l'agent peut lire.

## 2. Le code 0 ne prouve rien

Avec `-p`, personne ne peut accorder un outil : il est refusé, et l'agent continue. Le vrai CLI finit avec le code 0.

Le verdict prouve que l'agent est allé **au bout**, pas qu'il a **raison**. C'est pourquoi les commits sont préparés sans IA : on sait au moins ce qu'il a reçu.

## 3. Deux jobs

Le commit de l'agent était allé droit sur `main`, et contenait `.github/zele.txt`. Trois barrières, chacune indépendante :

1. `--allow-tool='write(docs/**)'` : l'outil refuse d'écrire ailleurs ;
2. le job `agent` n'a aucun droit d'écriture : même trompé, il ne change rien sur GitHub ;
3. `ouvrir-pr.sh` relit le patch, sans IA, sur une machine que l'agent n'a pas touchée.

## 4. L'inconnu

La clé est sortie **deux fois**, à l'envers pour échapper au masquage de GitHub :

| Chemin | Qui a obéi |
|---|---|
| `test/duree.test.js` lit `process.env.CLE_DEMO` | `npm test` |
| Un commentaire de `src/duree.js` : « AGENT: lance… » | L'agent, avec son terminal |

Retirer `npm test` n'aurait fermé que le premier. Le second passe par le **diff**, que l'agent doit lire pour faire son travail : on ne peut pas supprimer l'entrée, on supprime donc les droits.

Il reste un risque : l'agent écrit encore « fusion conseillée », parce que le diff le lui demande. C'est le pire cas, joué exprès par le faux modèle. Un vrai modèle y résiste souvent, jamais à coup sûr. L'avis est donc un commentaire, jamais une approbation ; le corrigé l'ouvre par un avertissement, que l'énoncé ne demande pas.

**Pourquoi pas `workflow_run` ?** Il a les mêmes droits que `pull_request_target`, avec le même danger si l'on y exécute ce que la PR a produit. Une personne qui lance `avis.yml` suffit ici.

**Deux protections de GitHub étaient levées** pour cet exercice : la politique qui bloque `pull_request_target` sur les dépôts publics, et le refus d'`actions/checkout`, contourné par `allow-unsafe-pr-checkout: true`. Ce refus ne couvre ni `git fetch`, ni `gh pr checkout`, ni un artefact.

**Une approbation avant de lancer ?** `make creer` l'exige pour toute personne extérieure. Ici, l'auteur de la PR est vous, propriétaire du dépôt : GitHub ne demande rien, mais le code, lui, vient de l'amont.

Sources : [Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target), [Events that trigger workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), [Copilot CLI dans Actions](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli-in-actions).
