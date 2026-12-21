# Corrigé : jetons et périmètres

Les fichiers complets sont dans [`fichiers/`](fichiers/). Pour comparer : `make corrige A=jetons-et-perimetres`.

## 1. 403 ou 404

| | `lire_ici` | `ouvrir_issue_ici` | `lire_contexte` | `lire_public` |
|---|---|---|---|---|
| `aucun-droit` | 403 | 403 | 404 | 200 |
| `lecture` | 200 | 403 | 404 | 200 |
| `ecriture` | 200 | 201 | 404 | 200 |

**403** : le jeton appartient à ce dépôt, il lui manque une permission. **404** : le jeton n'a aucun lien avec l'autre dépôt, et GitHub ne dit pas s'il existe. Un vrai dépôt absent donne la même réponse. Quand un agent annonce « ce dépôt n'existe pas », pensez d'abord à son jeton.

Aucune permission ne fera lire un autre dépôt privé au `GITHUB_TOKEN`.

## 2. Deux jobs

Le job qui lit du contenu non fiable (le code, une issue) n'a **aucun** droit d'écriture ; celui qui écrit ne lit que l'artefact. Une consigne cachée dans le code ne peut donc pas, à elle seule, écrire dans le dépôt. Le contenu de l'artefact, lui, reste à relire : il vient du premier job.

`publier` n'a pas `contents: read` : il n'en a pas besoin.

## 3. Le jeton à périmètre fin

Attendu dans `sonde.json` : `lire_contexte` 200, `ecrire_contexte` 403, `lire_ici` 404.

| Limite | Ce qu'elle évite |
|---|---|
| Un seul dépôt | Que l'agent lise vos autres dépôts privés |
| Lecture seule | Qu'il modifie les règles métier |
| 7 jours | Un jeton oublié qui marche encore dans un an |
| Secret **d'environnement** | Qu'un autre workflow du dépôt s'en serve sans nommer l'environnement |

Un environnement n'arrête pas, seul, quelqu'un qui a le droit d'écriture : il peut écrire un workflow qui le nomme.

**Variante sans jeton personnel, la clé de déploiement** : elle ne vaut que pour un dépôt et ne sait faire que du git. Essayée en privé le 2026-12-17 : clonage réussi, envoi refusé avec une clé en lecture seule.

```
ssh-keygen -t ed25519 -N '' -f /tmp/cle-contexte
gh repo deploy-key add /tmp/cle-contexte.pub -R <compte>/ia-agentique-jetons-et-perimetres-contexte -t lecture
gh secret set CLE_CONTEXTE --env contexte < /tmp/cle-contexte
rm /tmp/cle-contexte /tmp/cle-contexte.pub
```

Puis, dans `actions/checkout` : `ssh-key: ${{ secrets.CLE_CONTEXTE }}` à la place de `token`.

**En équipe, une GitHub App.** Le jeton est fabriqué au début du job et vit une heure. Il ne dépend d'aucun compte personnel :

```yaml
- uses: actions/create-github-app-token@v3
  id: jeton
  with:
    client-id: ${{ vars.APP_CLIENT_ID }}
    private-key: ${{ secrets.APP_PRIVATE_KEY }}
    repositories: contexte
    permission-contents: read
```

## 4. Le jeton qui traîne

| Fuite | Réparation |
|---|---|
| `env:` au niveau du job | `env:` sur la seule étape qui publie |
| Le jeton gardé par `checkout` | `persist-credentials: false` |
| `contents: write`, inutile | `contents: read` |

Les deux premières suffisent à passer au vert. La troisième compte autant : si une fuite échappe, le jeton ne peut plus pousser.

Avec Copilot CLI, nommez le jeton `COPILOT_GITHUB_TOKEN` : la version 1.0.128 le retire du shell de l'agent, alors qu'elle y laisse `GITHUB_TOKEN` (essayé le 2026-12-17).

Sources : [GITHUB_TOKEN](https://docs.github.com/en/actions/tutorials/authenticate-with-github_token), [jetons personnels](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens), [environnements](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments), [create-github-app-token](https://github.com/actions/create-github-app-token).
