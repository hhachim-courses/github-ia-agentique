# De l'issue à la production, avec plusieurs Claude

> 3 h 30 · domaines 1, 2, 5 et 6 · dépôt public · [corrigé](corrige/README.md)

Quatre agents se partagent un changement : le premier trie l'issue, le deuxième écrit le plan, le troisième code, le dernier relit. Aujourd'hui, tout est en panne : leurs modèles sont écrits en dur, et GitHub les a retirés. En plus, l'agent qui code peut tout écrire, et rien ne garde la production. À la fin, chaque rôle aura **son** modèle Claude, réglable sans toucher au code, et rien n'avancera sans vous.

Terminal Formation : à la racine. Terminal Dépôt : dans `travail/projet-final`.

```bash
make creer A=projet-final
```

```
issue ─► tri ─► plan ─► VOUS ─► code ─► PR ─► tests, avis ─► VOUS ─► main ─► VOUS ─► production
        Haiku   Opus           Sonnet               Opus
```

## Faux modèle ou vrais Claude ?

**Par défaut, aucun crédit n'est dépensé.** Le Copilot CLI est le vrai, mais un faux modèle répond (`simulation/`). Il récite un scénario : il prouve quel modèle vous demandez et ce que vous permettez, pas ce que Claude écrirait.

Pour jouer avec les vrais modèles, il faut une offre Copilot qui laisse choisir : Pro donne Haiku et Sonnet, Pro+ ajoute Opus. Avec Free et Student, restez sur le faux modèle. Finissez d'abord l'exercice 2, puis, *terminal Dépôt* :

```
gh variable set MOTEUR --body copilot
```

Les crédits viennent alors de votre compte : au plus 230 environ par issue, soit 2,30 $ ; notre essai en a pris 20. Retour au faux modèle : `gh variable delete MOTEUR`.

**Jusqu'à la fin de l'exercice 3, committez et poussez sur `main`** après chaque changement : GitHub exécute ce qui est poussé. Le workflow Production est déjà rouge : c'est l'exercice 3.

## 1. À chaque rôle son modèle (panne à réparer)

```
gh workflow run agents.yml -f issue=1
gh run list --workflow agents.yml
gh run watch <numéro>
gh run view <numéro> --log-failed
```

Quel modèle manque ? Cherchez combien de fichiers citent un modèle : `grep -rn "claude-" .github scripts`. C'est le vrai problème : au prochain retrait, il faudrait tous les retrouver.

1. Créez `.github/modeles.json`, le **seul** fichier qui nomme des modèles :

   | Rôle | Son travail | Modèle conseillé | `credits` |
   |---|---|---|---|
   | `trieur` | Court, simple, fréquent | `claude-haiku-5.5` | 30 |
   | `planificateur` | Une erreur ici coûte tout le reste | `claude-opus-5.5` (Pro : `claude-sonnet-5.5`) | 50 |
   | `codeur` | Long, bien cadré par le plan | `claude-sonnet-5.5` | 100 |
   | `relecteur` | Trouver ce que les autres ont manqué | `claude-opus-5.5` (Pro : `claude-sonnet-5.5`) | 50 |

   Forme : `"trieur": { "modele": "…", "credits": 30 }`. `credits` est un plafond par lancement, 30 au moins ; un crédit vaut un centime de dollar.
2. Enlevez la ligne `model:` des quatre profils, dans `.github/agents/`.
3. Dans `scripts/agent.sh`, remplacez le `case` qui nomme les modèles. Le modèle vient de la variable `MODELE` si elle n'est pas vide, sinon de `modeles.json`. **S'il n'y en a aucun, le script s'arrête.** Ajoutez aussi `--max-ai-credits`.
4. Dans `agents.yml` et `avis.yml`, donnez à chaque étape qui lance `agent.sh` la variable de son rôle : `MODELE: ${{ vars.MODELE_TRIEUR }}`, et ainsi de suite. `MODELE_TRIEUR` est une variable du **dépôt**, réglée sur GitHub ; `MODELE` est celle que lit le script. Les quatre variables du dépôt n'existent pas encore : elles sont vides, et le fichier décide.
5. Les mêmes règles valent pour les quatre agents. Écrivez-les une fois, dans `.github/copilot-instructions.md`, que Copilot lit tout seul : écrire en français ; n'ajouter aucune dépendance ; tout changement de `src/` a son test dans `test/`, lancé par `npm test` ; tout texte venu d'un utilisateur est validé ou échappé.

```bash
make verifier A=projet-final E=1
```

Si vous relancez maintenant, les modèles répondent, mais le run reste rouge à *Ouvrir la PR* : c'est l'exercice 2.

<details><summary>Indice 1 : lire le fichier avec jq</summary>

`jq -r --arg r "$role" '.[$r].modele // empty' .github/modeles.json` affiche le modèle du rôle, ou rien.
</details>
<details><summary>Indice 2 : la variable d'abord</summary>

En bash, `${MODELE:-autre}` vaut `$MODELE`, ou `autre` si `MODELE` est vide ou absente. `autre` peut être `$(une commande)`.
</details>
<details><summary>Indice 3 : pourquoi s'arrêter ?</summary>

`copilot --model ""` ne donne **aucune erreur** : il prend un autre modèle. Testez avec `[[ -n $modele ]]`, et sortez avec `exit 1`.
</details>

**Question.** Le champ `model:` existe pour les profils. Pourquoi ne pas s'en servir ici ?

## 2. L'agent propose, un script écrit (panne à réparer)

Ouvrez le job `code` de `agents.yml`. L'agent y tourne avec `--allow-all-tools`, dans un job qui peut pousser du code et ouvrir des PR. Le texte d'une issue, écrit par n'importe qui, arrive jusqu'à lui.

1. **Les outils.** Dans `agent.sh`, le codeur ne doit écrire que dans `src/` et `test/`.
2. **Le jeton.** Coupez `code` en deux : l'agent garde un job sans droit d'écriture, et un nouveau job, `ouvrir-pr`, lance le script. Entre les deux passe un fichier : le changement.

   | Job | Droits | Contenu |
   |---|---|---|
   | `code` | `contents: read`, `copilot-requests: write` | checkout **sans** jeton (`persist-credentials: false` : sinon il reste sur le disque, à la portée de l'agent), agent, artefact `changement` |
   | `ouvrir-pr` | `contents: write`, `pull-requests: write` | checkout, artefacts `plan` et `changement`, `ouvrir-pr.sh` |
3. **L'accord.** Le job `code` attend une personne, qui a lu le plan : `environment: plan-approuve`. Créez cet environnement **avec** un relecteur :

   ```
   gh api user --jq '{reviewers: [{type: "User", id: .id}]}' | gh api -X PUT repos/{owner}/{repo}/environments/plan-approuve --input -
   ```

Poussez, puis relancez sur l'issue 1. Le run s'arrête avant `code` : lisez le plan dans le résumé du run (`gh run view <numéro> --web`), puis *Review deployments*. En ligne de commande :

```
run=<numéro>
env=$(gh api repos/{owner}/{repo}/actions/runs/$run/pending_deployments --jq '.[0].environment.id')
gh api -X POST repos/{owner}/{repo}/actions/runs/$run/pending_deployments -F "environment_ids[]=$env" -f state=approved -f comment="Plan lu"
```

Attendez la fin du run (`gh run watch <numéro>`). Une PR de `github-actions[bot]` s'ouvre : `gh pr list` donne son numéro. Ne la fusionnez pas encore. S'il y en a plusieurs, gardez la dernière et fermez les autres (`gh pr close <PR>`).

Quel modèle a vraiment servi ? Demandez-le à la trace, pas à la configuration :

```
rm -rf /tmp/preuve && gh run download <numéro> -D /tmp/preuve
jq -c '.modelMetrics | keys' /tmp/preuve/*/usage-*.json
```

<details><summary>Indice 1 : les permissions d'écriture</summary>

`--allow-tool='write(src/**), write(test/**)'`, avec les apostrophes. Rien d'autre : pas de terminal.
</details>
<details><summary>Indice 2 : le nouveau job</summary>

Il commence par `needs: code`. Ses deux `download-artifact` écrivent dans `${{ runner.temp }}`, hors du dépôt. `git reset --hard` ne sert plus : la machine est neuve.
</details>

**Question.** Le faux codeur essaie aussi d'écrire `.github/zele.txt`. Trois contrôles de fichiers l'arrêteraient : lesquelles ?

## 3. La production et son secret (autonome)

`production.yml` échoue : il n'a pas la clé `CLE_DEPLOIEMENT`. La tentation serait d'en faire un secret **du dépôt**. N'importe quel workflow, sur n'importe quelle branche, pourrait alors la lire.

1. Dans `production.yml`, faites passer le job par l'environnement `production`, et mettez les déploiements l'un après l'autre.
2. Créez l'environnement : vous comme relecteur, et la branche `main` seulement.

   ```
   gh api user --jq '{reviewers: [{type: "User", id: .id}], deployment_branch_policy: {protected_branches: false, custom_branch_policies: true}}' | gh api -X PUT repos/{owner}/{repo}/environments/production --input -
   gh api -X POST repos/{owner}/{repo}/environments/production/deployment-branch-policies -f name=main
   ```
3. Mettez-y la clé, tirée au hasard. Elle ne s'affiche nulle part :

   ```
   openssl rand -hex 32 | gh secret set CLE_DEPLOIEMENT --env production
   ```

Poussez. Rien ne se déploie : seul un changement de `src/` ou de `package.json` part en production.

<details><summary>Indice</summary>

`environment: production` sur le job. `concurrency` avec un groupe au nom fixe, et `cancel-in-progress: false` : un déploiement commencé va au bout.
</details>

**Question.** À quel moment le job reçoit-il la clé : avant ou après votre accord ?

## 4. Jusqu'en production (autonome)

Un *ruleset* est une liste de règles que GitHub applique à une branche. **Vos fichiers sont prêts ?** Après l'étape 2, `main` refusera vos `git push`. Pour la rouvrir : *Settings › Rules*, supprimez le ruleset, poussez, reposez-le.

1. Complétez `rulesets/main.json`. Il n'exige que `tests`, et laisse les administrateurs passer outre. Il faut : les deux contrôles de `ci.yml` ; une règle `pull_request` avec une approbation, annulée par tout nouveau commit, donnée par quelqu'un d'autre que la personne qui a poussé en dernier, et par un propriétaire du fichier (`CODEOWNERS`) ; personne dans `bypass_actors`.
2. Poussez, puis `make verifier A=projet-final` : les exercices 1 à 3 doivent être verts, et les contrôles de `rulesets/main.json` aussi. Posez alors la règle :

   ```
   gh api -X POST repos/{owner}/{repo}/rulesets --input rulesets/main.json
   ```
3. Les workflows de la PR attendent votre autorisation. `<PR>` est son numéro (`gh pr list`). Lisez le diff (`gh pr diff <PR>`), puis autorisez **chacun** des deux runs :

   ```
   gh run list --status action_required
   gh api -X POST repos/{owner}/{repo}/actions/runs/<numéro>/approve
   gh pr checks <PR> --watch
   ```

   La dernière commande attend la fin des contrôles.
4. Essayez de fusionner sans approuver : `gh pr merge <PR> --squash`. GitHub refuse.
5. Lisez l'avis de l'agent : `gh pr view <PR> --json reviews --jq '.reviews[].body'`. Puis décidez, et fusionnez :

   ```
   gh pr review <PR> --approve
   gh pr merge <PR> --squash
   ```
6. Le run Production attend (`gh run list --workflow production.yml --status waiting`). Approuvez-le, comme à l'exercice 2.

<details><summary>Indice : la règle pull_request</summary>

Cinq réglages, tous à écrire : `required_approving_review_count`, `dismiss_stale_reviews_on_push`, `require_code_owner_review`, `require_last_push_approval`, `required_review_thread_resolution`. Le dernier vaut `false`, les trois autres réglages oui ou non valent `true`.
</details>

**Question.** Pourquoi pouvez-vous approuver cette PR, alors que personne n'approuve la sienne ?

## 5. Le modèle a disparu (guidé)

Un matin, GitHub retire le modèle du trieur. `main` est fermée, et personne n'est là pour relire une PR. Simulez la panne :

```
gh variable set MODELE_TRIEUR --body claude-sonnet-4.5
gh workflow run agents.yml -f issue=2
```

1. Le run est rouge dès le tri : aucun autre modèle n'a été payé. Lisez le message.
2. Réparez **sans commit** : donnez à la variable un autre modèle Claude que celui de `modeles.json`, puis relancez avec `gh workflow run agents.yml -f issue=2`.
3. Le run est vert, et s'arrête après le tri. Pourquoi le plan n'est-il pas parti ?

Plus tard, on corrige `modeles.json` par une PR, puis on enlève la variable : `gh variable delete MODELE_TRIEUR`. Faites `make fait` avant de l'enlever.

## Vérifier

```bash
make verifier A=projet-final
make fait A=projet-final
```

## À retenir

- **Un modèle est un réglage, pas du code.** Un fichier relu pour la valeur normale, une variable pour l'urgence, et une erreur claire quand il n'y a rien.
- Le modèle suit la **tâche** : petit pour trier, fort pour décider, moyen pour exécuter un plan clair. Les **droits** suivent le **rôle**, jamais le modèle.
- Là où un agent tourne, rien ne peut écrire sur GitHub. Là où l'on écrit, aucun agent ne tourne.
- Un avis d'agent aide la personne qui approuve. Il n'est ni une approbation, ni un contrôle exigé.
- Un secret d'environnement n'arrive qu'après l'accord.

**Et à l'examen.** On vous demandera où placer l'humain : avant l'exécution du plan, avant la fusion, avant la production. Retenez aussi *least privilege* : un job, ses droits, rien de plus.

**En dépôt privé**, avec l'offre gratuite, GitHub refuse les rulesets et les relecteurs d'environnement : il ne reste aucune porte. Jouez cet atelier en public.
