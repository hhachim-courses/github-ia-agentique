# Lire et fiabiliser un workflow

> 1 h 30 · domaines 1 et 4 · dépôt public · [corrigé](corrige/README.md)

Un agent vient d'ouvrir une PR sur l'application « mini-tickets ». Ses tests sont rouges. Rien n'empêche pourtant de la fusionner. À la fin de l'atelier, vous saurez lire ce qui s'est passé, en garder la preuve, et bloquer cette PR pour de bon.

Un **workflow** est un fichier YAML rangé dans `.github/workflows/`. Il dit quand démarrer (`on:`) et quoi exécuter : des jobs, faits d'étapes écrites d'avance. Chaque exécution est un **run**. Ici, aucune IA ne tourne dans le workflow : l'agent a écrit la PR, le workflow la contrôle. À ne pas confondre avec un *GitHub Agentic Workflow*, écrit en Markdown, où un agent choisit lui-même ses étapes.

**Deux terminaux**, dans tous les ateliers :

- **Formation** : à la racine de la formation, pour les commandes `make` ;
- **Dépôt** : dans `travail/actions-socle`, pour `git` et `gh`.

```bash
make creer A=actions-socle
```

## 1. Suivre un run (guidé)

*Terminal Dépôt.* Lancez à la main le workflow `contextes.yml` :

```
gh workflow run contextes.yml
gh run list --workflow contextes.yml
gh run view <numéro> --log-failed
```

Le job `relire-pr` est rouge. Ouvrez aussi le run dans le navigateur (`gh run view <numéro> --web`) : le tableau des contextes est dans le résumé.

1. Pourquoi `relire-pr` échoue-t-il, alors que `montrer` réussit ?
2. Créez une branche `ma-ci`. Faites en sorte que `relire-pr` ne tourne **que** pour une PR, sans supprimer le lancement à la main.
3. Poussez (`git push -u origin ma-ci`), ouvrez une PR (`gh pr create`), puis relancez le workflow à la main sur votre branche : `gh workflow run contextes.yml --ref ma-ci`.
4. Comparez les deux tableaux, celui de la PR et celui du lancement à la main (`gh run list --workflow contextes.yml --branch ma-ci`) : que valent `github.event_name` et `github.ref` dans chaque cas ?

| Contexte | Sert à |
|---|---|
| `github.*` | Savoir ce qui a déclenché le run, et décider |
| `vars.*` | Une configuration centrale, réglée dans le dépôt, partagée par les workflows |
| `env.*` | Le réglage d'un workflow, d'un job ou d'une étape |

<details><summary>Indice</summary>

Une condition se pose au niveau du job, avec `if:`. Le nom de l'événement est dans le premier contexte du tableau.
</details>

## 2. Une CI qui laisse des preuves (autonome)

Un log ne suffit pas pour relire le travail d'un agent : il faut un fichier à télécharger. Dans `ci.yml`, le job `tests` doit :

- lancer `npm run test:ci`, qui écrit aussi `junit.xml` ;
- déposer ce fichier dans un artefact `resultats-tests`, gardé 7 jours, **même quand un test échoue** ;
- échouer si aucun test n'a tourné.

Les deux actions à utiliser ici et à l'exercice 3, dans la même écriture que le reste de `ci.yml` :

```yaml
uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
```

Prouvez-le : cassez un test exprès, poussez, constatez le run rouge **avec** son artefact, puis réparez.

```
rm -rf /tmp/preuve && gh run download <numéro> -n resultats-tests -D /tmp/preuve
```

<details><summary>Indice 1 : l'artefact n'apparaît pas quand c'est rouge</summary>

Après une étape en échec, les suivantes sont sautées. Une condition `if:` avec `!cancelled()` change cela.
</details>
<details><summary>Indice 2 : compter les tests</summary>

Chaque test est une balise `<testcase` dans `junit.xml`. Sans aucun fichier de test, `node --test` réussit : c'est un faux vert.
</details>

## 3. Passer une donnée à un autre job (autonome)

Chaque job tourne sur une machine neuve : ni les fichiers, ni les variables ne passent. Ajoutez un job `bilan`, qui dépend de `tests` et dépose un artefact `bilan` contenant `bilan.json` :

```json
{ "resultat": "success", "tests": 12, "echecs": 0 }
```

- `resultat` est le résultat du job `tests` : `needs.tests.result` ;
- `tests` arrive par un **output de job** ; `echecs` se compte dans `junit.xml`, qui arrive par l'**artefact** ;
- `bilan` tourne aussi quand les tests sont rouges.

**Essayez les deux cas.** Une fois le bilan vert, cassez de nouveau un test, poussez, et lisez le bilan du run rouge avant de réparer :

```
rm -rf /tmp/bilan-rouge && gh run download <numéro> -n bilan -D /tmp/bilan-rouge
jq . /tmp/bilan-rouge/bilan.json
```

On attend `"resultat": "failure"`, 12 tests et 1 échec. Si `jq` refuse le fichier, une valeur s'est perdue en route.

| Pour passer… | On prend |
|---|---|
| une valeur à l'étape suivante | `$GITHUB_OUTPUT`, puis `steps.<id>.outputs.<nom>` |
| une valeur à un autre job | en plus, `outputs:` sur le job, puis `needs.<job>.outputs.<nom>` |
| un fichier | un artefact |

<details><summary>Indice 1 : les trois maillons</summary>

Trois maillons : l'étape a un `id` et écrit dans `$GITHUB_OUTPUT` ; le job `tests` déclare `outputs:` ; le job `bilan` a `needs: [tests]`. S'il en manque un, la valeur est vide, sans aucune erreur.
</details>
<details><summary>Indice 2 : `tests` est vide quand c'est rouge</summary>

L'étape qui compte vient après les tests : s'ils échouent, elle est sautée, et n'écrit rien. Il lui faut la même condition qu'au dépôt de l'artefact.
</details>
<details><summary>Indice 3 : `bilan` échoue quand tout est vert</summary>

`grep -c` affiche bien 0 quand il ne trouve rien, mais rend le code d'erreur 1. Ajoutez `|| true`.
</details>

## 4. La porte qui ne ferme pas (panne à réparer)

Rendez `ci-requise` obligatoire avant toute fusion dans `main` :

```
gh api -X POST repos/{owner}/{repo}/rulesets --input rulesets/ci-requise.json
gh pr list
gh pr checks <numéro de la PR de l'agent>
gh pr view <numéro> --json mergeable,mergeStateStatus
```

Les tests de l'agent sont rouges, et GitHub accepte quand même la fusion : `UNSTABLE` veut dire qu'un contrôle est rouge, mais qu'aucun contrôle **requis** ne l'est. **Ne fusionnez pas cette PR.**

1. Que vaut `ci-requise` sur cette PR ? Pourquoi cela suffit-il à GitHub ?
2. Corrigez `ci-requise` dans votre branche `ma-ci`, puis attendez ses contrôles et fusionnez **votre** PR :

   ```
   gh pr checks <votre numéro> --watch
   gh pr merge <votre numéro> --squash
   ```

   Trop tôt, `gh` refuse et propose `--admin` : ce serait contourner la porte que vous venez de poser.
3. Mettez la PR de l'agent à jour avec `gh pr update-branch <numéro>`. Attendez la **fin** de ses contrôles (`--watch`) : `ci-requise` doit être `fail`, et la PR `BLOCKED`. Avant la fin, toute PR est `BLOCKED`, même saine.

<details><summary>Indice</summary>

Un job sauté (`skipping` dans `gh pr checks`) compte comme réussi. `ci-requise` doit donc toujours tourner, et juger lui-même le résultat de `tests`.
</details>

## Vérifier

```bash
make verifier A=actions-socle
make fait A=actions-socle
```

## À retenir

- Le log explique, l'**artefact** prouve.
- Un job **sauté** passe un contrôle requis.
- Une valeur perdue entre deux jobs ne fait pas d'erreur : elle est vide.

**Et à l'examen.** Le cours écrit `actions/checkout@v4` et `upload-artifact@v4` : c'est la forme attendue. Ici, les versions sont récentes et épinglées par SHA. Le cours lance aussi `npm test` sans `npm ci`, ce qui suffit tant que l'application n'a aucune dépendance.

**En dépôt privé**, avec l'offre gratuite, GitHub refuse le ruleset de l'exercice 4 : le contrôle est rouge, mais rien ne bloque.
