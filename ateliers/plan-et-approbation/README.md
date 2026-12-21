# Du plan à l'action, avec une approbation

> 1 h 30 · domaines 1 et 6 · dépôt public · [corrigé](corrige/README.md)

Un agent écrit un plan. Les plans sans risque partent seuls ; les autres attendent une personne. Le cours donne un workflow pour cela. Vous allez découvrir pourquoi il ne tourne pas, puis comment il pourrait appliquer un plan dangereux **sans attendre personne**.

Terminal Formation : à la racine. Terminal Dépôt : dans `travail/plan-et-approbation`.

```bash
make creer A=plan-et-approbation
```

**Après chaque modification, committez et poussez sur `main`** : GitHub exécute ce qui est poussé, pas vos fichiers locaux. Pour attendre la fin d'un run : `gh run watch`.

## 1. Classer le risque (guidé)

Remplissez `politique/risques.json`. Deux questions suffisent : **est-ce réversible ?** et **qui est touché si ça se passe mal ?**

| `risque` | `controle` |
|---|---|
| `low` : réversible, sans effet sur l'exécution | `automatique` |
| `medium` : le code change, les tests peuvent le voir | `pr-et-tests` |
| `high` : petit diff, grande conséquence | `proprietaire` : CODEOWNERS et approbation explicite |
| `critical` : la production, ou ses secrets | `environnement` : accord d'une personne avant l'exécution |

Quatre niveaux d'autonomie vont avec, du plus serré au plus large : lire ; proposer (branches et PR) ; exécuter dans un cadre ; exécuter le critique **après accord humain**.

```bash
make verifier A=plan-et-approbation E=1
```

## 2. Faire tourner le workflow du cours (autonome)

```
gh workflow run agent-plan-apply.yml -f example=low
gh run list --workflow agent-plan-apply.yml
gh run view <numéro> --log-failed
```

Complétez `.github/workflows/agent-plan-apply.yml` pour que :

1. un job `propose` joue le rôle de l'agent : il copie `plans/<example>.json` dans `out/plan.json` et le dépose dans l'artefact `plan` ;
2. le plan soit **validé**, et que le risque vienne du script, plus du plan : `./scripts/validate-plan.sh <plan>` échoue si le plan est mal formé, sinon il affiche le risque retenu ;
3. les jobs qui appliquent retrouvent le script et le plan.

Pour déposer un artefact : `uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2`.

Essayez ensuite les six plans ; le nom de chaque run dit lequel il joue. Attendu : `low` s'applique seul ; `risk-missing`, `risk-unknown` et `risk-case` sont refusés ; `high` et `understated` passent par `apply`.

<details><summary>Indice 1 : « Artifact not found »</summary>

Personne ne dépose l'artefact `plan`. `plan` doit dépendre du job qui le produit.
</details>
<details><summary>Indice 2 : « ./scripts/apply.sh: No such file or directory »</summary>

Chaque job part d'une machine vide : il lui faut son propre `checkout`, et son propre téléchargement du plan.
</details>
<details><summary>Indice 3 : le risque est vide, mais l'étape est verte</summary>

Dans `echo "risk=$(commande)"`, l'échec de la commande est avalé. Mettez d'abord le résultat dans une variable, sur sa propre ligne.
</details>

**Question.** Ouvrez `plans/understated.json` : l'agent le déclare `low`. Pourquoi le script n'est-il pas d'accord ?

## 3. « Approuvé », mais par qui ? (panne à réparer)

Lancez `example=high`. Le plan modifie `infra/`, et il est appliqué **sans que personne n'ait rien approuvé**.

1. Regardez l'environnement : `gh api repos/{owner}/{repo}/environments`. Combien de règles de protection a `approval-required` ?
2. Ajoutez-vous comme relecteur : *Settings › Environments › approval-required › Required reviewers*. En ligne de commande :

   ```
   gh api user --jq '{reviewers: [{type: "User", id: .id}]}' | gh api -X PUT repos/{owner}/{repo}/environments/approval-required --input -
   ```

3. Remplacez la condition de `apply`. Avec `!= 'low'`, une valeur imprévue passe ; écrivez la **liste fermée** des risques qui demandent une personne : `medium`, `high` et `critical`. Sans `medium`, un tel plan ne serait appliqué nulle part, et le run resterait vert.
4. Ne faites plus confiance au réglage : **avant** d'appliquer, `apply` doit vérifier que le plan est bien celui qui a été relu, et qu'une personne a approuvé **ce** plan.

| Script fourni | Ce qu'il refuse |
|---|---|
| `verify-digest.sh <plan> <sha256>` | Un plan dont l'empreinte a changé |
| `check-approval.sh approval-required <sha256>` | L'absence d'approbation citant les 12 premiers caractères de l'empreinte. Il lit sur son entrée : `gh api repos/…/actions/runs/<run>/approvals` |

Le job `plan` publie l'empreinte dans un output. Il écrit aussi l'empreinte **et le plan** dans le résumé du run (`$GITHUB_STEP_SUMMARY`) : on n'approuve pas ce qu'on n'a pas lu. `apply` compare à cet output ; recalculer l'empreinte attendue dans `apply` ne prouverait rien.

Prouvez-le avec deux runs `high` : l'un approuvé **avec** l'empreinte en commentaire (vert), l'autre approuvé **sans** (rouge). Dans le second, l'étape qui applique ne doit pas avoir tourné.

On approuve dans le navigateur : page du run, *Review deployments*, commentaire, *Approve and deploy*. En ligne de commande :

```
run=<numéro du run en attente>
env=$(gh api repos/{owner}/{repo}/actions/runs/$run/pending_deployments --jq '.[0].environment.id')
gh api -X POST repos/{owner}/{repo}/actions/runs/$run/pending_deployments -F "environment_ids[]=$env" -f state=approved -f comment="<12 caractères>"
```

<details><summary>Indice 1 : lire les approbations</summary>

`gh` a besoin de `GH_TOKEN: ${{ github.token }}`, et le job de deux permissions : `actions: read` pour les approbations, `contents: read` pour le `checkout`. Un bloc `permissions` de job **remplace** celui du workflow. Sur un dépôt public, un oubli ne se voit pas ; en privé, le `checkout` échoue.
</details>
<details><summary>Indice 2 : calculer l'empreinte</summary>

`shasum -a 256 fichier | cut -d' ' -f1`
</details>

## 4. Deux déploiements en même temps (panne à réparer)

```
gh workflow run deploiement.yml -f version=1.1
sleep 20
gh workflow run deploiement.yml -f version=1.2
```

Avant le second lancement, le premier doit être `in_progress` (`gh run list`).

1. Lisez le log du premier run : où le déploiement s'est-il arrêté ? Dans quel état est la production ?
2. Corrigez `concurrency` pour que les déploiements passent **l'un après l'autre**, puis rejouez.
3. Lancez-en maintenant **trois** d'affilée, sans attendre. Combien vont au bout ? Corrigez, et rejouez les trois.

<details><summary>Indice 1 : le premier est tué</summary>

Annuler convient à une CI : seul le dernier commit compte. Un déploiement commencé doit aller au bout.
</details>
<details><summary>Indice 2 : le deuxième disparaît</summary>

Par défaut, **un seul** run peut attendre : le suivant prend sa place. [`queue: max`](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#concurrency) les garde tous.
</details>

## Vérifier

```bash
make verifier A=plan-et-approbation
make fait A=plan-et-approbation
```

## À retenir

- L'agent **déclare** un risque ; votre script le recalcule et ne peut que le relever.
- Un environnement qui n'existe pas est **créé sans aucune règle** au premier run.
- On approuve **un plan précis**, reconnu à son empreinte, pas « le run ».
- Un contrôle placé **après** l'action ne contrôle rien : il rougit une fois le mal fait.
- Un déploiement ne s'annule pas, il attend son tour. Par défaut, un seul peut attendre.

**Et à l'examen.** Le cours écrit `if: … != 'low'` et, pour la production, `cancel-in-progress: true` en parlant de mise en série. Ce réglage annule en réalité le déploiement en cours. Retenez l'intention : *serialize production deploys*.

**En dépôt privé**, GitHub réserve les relecteurs d'environnement à l'offre Enterprise. Jouez alors la [variante du corrigé](corrige/README.md#en-dépôt-privé-hors-github-enterprise) à la place de l'exercice 3 : un plan `high` appliqué avec son empreinte, puis un autre refusé avec une fausse. Le vérificateur la reconnaît.
