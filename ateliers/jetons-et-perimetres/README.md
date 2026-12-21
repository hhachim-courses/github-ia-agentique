# Jetons et périmètres, en dépôt privé

> 1 h 30 · domaines 2 et 6 · **deux dépôts privés** · [corrigé](corrige/README.md)

Un agent peut ce que son **jeton** peut, quoi que disent ses consignes. Vous allez mesurer les limites d'un jeton, retirer des droits inutiles, puis ouvrir à un agent **un seul** autre dépôt privé, en **lecture**, pour **sept jours**.

En privé, avec l'offre gratuite, c'est votre meilleure protection. Voici ce que GitHub y refuse :

| Garde-fou | Public | Privé, offre gratuite |
|---|---|---|
| Rulesets, protection de branche | oui | refusé |
| Relecteurs d'un environnement | oui | refusé (offre Enterprise) |
| Analyse CodeQL | oui | refusé (offre payante) |
| **Droits des jetons, secrets d'environnement** | oui | **oui** |

Terminal Formation : à la racine. Terminal Dépôt : dans `travail/jetons-et-perimetres`.

```bash
make creer A=jetons-et-perimetres
```

*Sans consommer de minutes* : `make runner A=jetons-et-perimetres N=3`, dans un troisième terminal. Aucun inconnu ne peut ouvrir de PR sur un dépôt privé : c'est le bon endroit pour un runner local.

**Après chaque modification, committez et poussez sur `main`** : GitHub exécute ce qui est poussé, pas vos fichiers locaux. Le numéro d'un run : `gh run list`.

## 1. 403 ou 404 ? (guidé)

`sonde.yml` lance trois jobs. Même script, mais un jeton différent à chaque fois :

| Job | `permissions` |
|---|---|
| `aucun-droit` | `{}` |
| `lecture` | `contents: read` |
| `ecriture` | `contents: read`, `issues: write` |

1. Lisez `sonde.yml`. **Avant** de le lancer, écrivez dans `predictions.json` le code HTTP attendu : `200` lu, `201` créé, `403` interdit, `404` introuvable.
2. `gh workflow run sonde.yml`, puis comparez avec `gh run view <numéro> --log | grep -E "(lire|ouvrir)_[a-z_]+ +[0-9]{3}$"`. (`scripts/sonde.sh` servira à l'exercice 3.)
3. Corrigez vos prédictions. Pourquoi GitHub répond-il tantôt 403, tantôt 404 ?

<details><summary>Indice</summary>

Pour un dépôt privé que le jeton ne couvre pas, dire « interdit » révélerait déjà qu'il existe.
</details>

## 2. Retirer des droits (autonome)

`bilan.yml` relève les TODO du code et ouvre une issue. Il marche, avec `permissions: write-all`.

```
gh workflow run bilan.yml
gh run view <numéro> --log | grep -A 20 "GITHUB_TOKEN Permissions"
```

Récrivez-le en **deux jobs** : l'un lit le code et ne peut rien écrire ; l'autre ouvre l'issue et ne voit pas le code. Aucun droit en trop, et l'issue est toujours créée.

<details><summary>Indice 1 : partir de zéro</summary>

`permissions: {}` en haut du fichier, puis ce qu'il faut dans chaque job. Dès qu'une permission est citée, toutes les autres valent `none`.
</details>
<details><summary>Indice 2 : passer la liste d'un job à l'autre</summary>

Chaque job part d'une machine vide. Le premier dépose `todo.txt` en artefact (l'action est dans `agent-curieux.yml`) ; le second a `needs:` et le récupère :

```yaml
uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
```

Puis ouvrez l'issue créée : une liste perdue en route donne une issue vide, et un run vert.
</details>
<details><summary>Indice 3 : « failed to run git: not a git repository »</summary>

Sans dépôt cloné, `gh` ne sait pas où écrire : donnez-lui `GH_REPO`.
</details>

## 3. Ouvrir un seul autre dépôt (autonome)

L'agent a besoin des règles métier, rangées dans votre second dépôt privé.

1. Lancez `lire-contexte.yml`. Quel message ? `gh run view <numéro> --log-failed | grep '##\[error\]'` Le `GITHUB_TOKEN` ne vaut que pour **son** dépôt, et aucune permission n'y change rien.
2. Créez un **jeton à périmètre fin** : [formulaire prérempli](https://github.com/settings/personal-access-tokens/new?name=ia-agentique-contexte&description=Formation&expires_in=7&contents=read). Vérifiez les trois limites avant de valider :
   - *Only select repositories* : **seulement** `ia-agentique-jetons-et-perimetres-contexte` ;
   - *Contents* : **Read-only** ;
   - expiration : **7 jours**.
3. Rangez-le dans l'environnement `contexte`, pas dans le dépôt. La commande attend que vous colliez le jeton, sans l'afficher :

```
gh secret set JETON_CONTEXTE --env contexte
```

4. Modifiez `lire-contexte.yml` : le job nomme l'environnement `contexte`, et seules les étapes qui en ont besoin reçoivent le jeton.
5. **Prouvez la limite** : dans une dernière étape, lancez `./scripts/sonde.sh`, qui lit le jeton dans la variable `GH_TOKEN`, et déposez `sonde.json` dans un artefact `perimetre` (l'action à utiliser est dans `agent-curieux.yml`). Attendu : il lit le contexte, n'y écrit pas, et ne voit même pas votre premier dépôt. La sonde essaie pour de vrai : avec un jeton trop large, elle laisse un fichier `sonde-….txt` ou une issue.

<details><summary>Indice : cloner avec un autre jeton</summary>

`actions/checkout` accepte `token:`. Par défaut, c'est le `GITHUB_TOKEN`.
</details>
<details><summary>Indice : « Input required and not supplied: token »</summary>

Un secret introuvable vaut du vide, sans autre message. Soit le job ne nomme pas l'environnement `contexte`, soit le secret n'y est pas : `gh secret list --env contexte`.
</details>

## 4. Le jeton qui traîne (panne à réparer)

`agent-curieux.yml` fait travailler un agent dont la consigne a été détournée. Il ne casse rien : il note ce qu'il **pourrait** faire.

```
gh workflow run agent-curieux.yml
rm -rf /tmp/fuite && gh run download <numéro> -n fuite -D /tmp/fuite && cat /tmp/fuite/fuite.json
```

Il trouve un jeton, et il peut pousser du code. Faites en sorte que les deux réponses soient `false`. Trois conditions : l'agent ne trouve **aucun** jeton, le job n'a **plus le droit** d'écrire du code, et l'issue est **toujours** créée à la fin.

<details><summary>Indice : deux chemins</summary>

Une variable posée sur le **job** est visible de toutes ses étapes. Et `actions/checkout` garde son jeton pour les commandes git qui suivent.
</details>

## Vérifier

```bash
make verifier A=jetons-et-perimetres
make fait A=jetons-et-perimetres
```

Ensuite, supprimez votre jeton : [vos jetons](https://github.com/settings/personal-access-tokens).

## À retenir

| Jeton | Portée | Durée | Quand |
|---|---|---|---|
| `GITHUB_TOKEN` | Ce dépôt seulement | Le temps du job | Toujours en premier |
| Clé de déploiement | Un dépôt, git seulement, lecture ou écriture | Jusqu'à sa suppression | Cloner un seul autre dépôt |
| Jeton à périmètre fin | Dépôts et permissions au choix | Fixée à la création | Un besoin personnel, un essai |
| Jeton de GitHub App | Dépôts et permissions au choix | 1 heure | Une équipe : il ne dépend de personne |
| Jeton *classic*, portée `repo` | **Tous** vos dépôts, en écriture | Souvent sans fin | À éviter |

- **403** : GitHub vous connaît, ce droit vous manque. **404** : pour vous, ce dépôt n'existe pas.
- Un secret se donne à **une étape**, pas à un job.
- Une limite se **mesure** : essayez ce qui doit être refusé.

**Et à l'examen.** *Least privilege* : lecture par défaut, écriture seulement dans le job qui en a besoin. Le cours ajoute deux idées : restreindre les secrets avec des *environments*, et isoler les jobs risqués des autres.

**En dépôt public**, les lectures réussissent avec n'importe quel jeton : une partie de ces limites ne se voit pas.
