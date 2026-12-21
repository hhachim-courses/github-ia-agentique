# Corrigé : lire et fiabiliser un workflow

Les fichiers complets sont dans [`fichiers/`](fichiers/). Pour comparer : `make corrige A=actions-socle`.

## 1. Suivre un run

`relire-pr` lit `github.event.pull_request.number`. Cette valeur n'existe que dans un événement `pull_request` ; ailleurs elle est **vide**, sans erreur. La condition se pose sur le job :

```yaml
relire-pr:
  if: github.event_name == 'pull_request'
```

| | À la main | PR |
|---|---|---|
| `github.event_name` | `workflow_dispatch` | `pull_request` |
| `github.ref` | `refs/heads/ma-ci` | `refs/pull/<numéro>/merge` |

Sur une PR, le code testé est donc la **fusion** de la branche avec `main`, pas la branche seule.

## 2. Des preuves

`if: ${{ !cancelled() && steps.tests.outcome != 'skipped' }}` : on dépose le rapport si les tests ont tourné, verts ou rouges. `always()` marcherait aussi, mais tournerait même après une annulation. `if-no-files-found: error` évite un artefact manquant en silence.

## 3. D'un job à l'autre

`steps.compter.outputs.nombre` → `outputs.nombre` du job → `needs.tests.outputs.nombre`. Le job rouge transmet quand même ses outputs, à condition que l'étape qui les écrit ait tourné. D'où le `if:` sur `compter` : sans lui, un test rouge fait sauter le comptage, et `bilan.json` contient `"tests": ,`. Le job `bilan` reste vert : seul le fichier est faux. Écrire le JSON avec `jq --argjson`, plutôt qu'avec `echo`, transforme cette perte en erreur visible.

Le nombre de tests passe par un output parce que c'est une valeur courte. Le rapport passe par un artefact parce que c'est un fichier, et qu'une personne voudra le lire.

## 4. La porte

Quand `tests` échoue, `ci-requise` est **sauté**, et un job sauté compte comme réussi pour un contrôle requis. Il faut deux choses :

```yaml
ci-requise:
  needs: [tests]
  if: ${{ always() }}              # il tourne toujours
  steps:
    - env: { RESULTAT: "${{ needs.tests.result }}" }
      run: test "$RESULTAT" = "success"   # et il juge
```

Avec `always()` seul, le job serait vert dans tous les cas : pire qu'avant.

**Pourquoi ne pas exiger `tests` directement ?** C'est possible, et plus simple avec un seul job. Le job final devient utile quand il y en a plusieurs (une matrice de versions, par exemple) : un seul nom à exiger, qui ne change jamais.

Source : [Troubleshooting required status checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks). Essayé sur GitHub le 2026-12-17.
