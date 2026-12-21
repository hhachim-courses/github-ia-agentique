# Corrigé : de l'issue à la production

Les fichiers complets sont dans [`fichiers/`](fichiers/). Pour comparer : `make corrige A=projet-final`.

## 1. Le modèle est un réglage

`modeles.json` est versionné : il se relit dans une PR, et CODEOWNERS le protège. La variable `MODELE_<RÔLE>` se change en une commande, sans commit : c'est l'issue de secours. `scripts/agent.sh` est le seul endroit qui choisit.

Essayé avec Copilot CLI 1.0.128 et un faux modèle, le 2026-12-20 :

| Réglages donnés | Modèle demandé |
|---|---|
| `--model A`, et `COPILOT_MODEL=B` | A |
| `--model A`, et un profil avec `model: C` | A |
| `--model A`, et un profil avec `model: C` et `model-policy: required` | Aucun : erreur, code 1 |
| `--model ""`, et `COPILOT_MODEL=B` | **B, sans aucun message** |

**Pourquoi pas `model:` dans les profils ?** Il marche, mais il disperse les noms dans quatre fichiers, sans valeur de secours qu'on change sans commit. Et comme `--model` gagne, un profil afficherait un modèle qui ne sert pas.

**Le choix des modèles.** C'est une proposition, pas une vérité : mesurez, puis changez le fichier. Par million de jetons, entrée et sortie, le 2026-12-19 : Haiku 5.5 0,10 $ et 0,50 $ ; Sonnet 5.5 2 $ et 10 $ ; Opus 5.5 4 $ et 20 $.

## 2. Qui écrit

**Les trois barrières** contre `.github/zele.txt` : les permissions de Copilot CLI (`write(src/**)`, `write(test/**)`) ; `ouvrir-pr.sh`, qui compare le changement au plan, dans un job où aucun agent n'a tourné ; le contrôle `plan-respecte` sur la PR.

La séparation en deux jobs protège autrement : même si l'agent obéissait à une issue piégée, son job n'a aucun jeton capable d'écrire. Le jeton est propre à chaque **job**, pas à chaque étape.

**Un piège évité.** Le patch vient d'un agent : `ouvrir-pr.sh` l'applique avec `git apply --cached`, dans l'index seulement. Avec `--index`, il écrirait aussi sur le disque ; un patch qui remplace `plan-respecte.sh` ferait alors tourner son propre code, dans le job qui a le droit d'écrire. Essayé : avec `--cached`, ce patch est refusé.

`copilot-requests: write` permet d'appeler un modèle avec le jeton du workflow, sans secret à créer. Sur un dépôt personnel, les crédits sont pris au propriétaire. On le passe sous le nom `COPILOT_GITHUB_TOKEN` : Copilot CLI le retire alors du terminal de l'agent.

**Limite.** Le plan voyage dans la PR (`plans/issue-1.json`). Un commit ajouté après coup pourrait changer le plan **et** le code : `plan-respecte` resterait vert. C'est la personne qui approuve qui le voit. De même, une PR peut modifier `ci.yml` et vider le contrôle : `CODEOWNERS` et `require_code_owner_review` demandent alors votre accord.

## 3. La production

La clé arrive **après** l'accord : GitHub ne donne les secrets d'un environnement qu'à un job approuvé. La politique de branche ferme l'autre porte : un workflow modifié sur une autre branche ne peut pas citer `production`.

Deux réglages restent à connaître. Par défaut, un administrateur peut passer outre les règles d'un environnement : décochez *Allow administrators to bypass configured protection rules*. Et *Prevent self-review* vous bloquerait ici, puisque vous jouez tous les rôles ; en équipe, cochez-le.

## 4. Les portes

**Pourquoi pouvez-vous approuver ?** L'auteur de la PR est `github-actions[bot]`, pas vous. Si l'agent de GitHub l'avait ouverte *pour vous*, votre approbation ne suffirait pas.

Si vous ajoutez vous-même un commit à la PR, `require_last_push_approval` demande l'accord de quelqu'un d'autre. Seul sur le dépôt, vous seriez bloqué : c'est voulu.

`avis` n'est pas un contrôle exigé. Un agent peut se tromper, et le diff qu'il lit peut chercher à l'influencer. Il publie un commentaire (`--comment`), jamais une approbation. Attention : le réglage du dépôt qui laisse Actions ouvrir des PR lui permet aussi d'en **approuver**. Aucun workflow d'ici ne le fait ; relisez donc tout changement de `.github/workflows/`.

## 5. La panne

Le vrai service répond `Execution failed: Model "claude-sonnet-4.5" is not available.` ; le faux modèle dit presque la même chose. Nous n'avons pas pris `claude-haiku-4.5`, retiré lui aussi : les forfaits Pro et Pro+ annuels le gardent. Le tri échoue, donc `plan`, `code` et `ouvrir-pr` ne partent pas.

Au second run, le plan ne part pas non plus, pour une autre raison : l'issue est une `question`. Le petit modèle a évité deux appels aux plus chers.

## Essayé sur GitHub

Le 2026-12-20, en dépôt public : tout l'atelier avec le faux modèle, puis avec les vrais (Haiku, Sonnet et Opus 5.5), 57 contrôles sur 57 chaque fois. Une relance (*Re-run*) lit bien la nouvelle valeur de la variable.

| Rôle | Crédits pris, une fois |
|---|---|
| trieur, Haiku 5.5 | 0,07 |
| planificateur, Opus 5.5 | 7,9 |
| codeur, Sonnet 5.5 | 5,0 |
| relecteur, Opus 5.5 | 7,2 |

Environ 20 crédits, soit 0,20 $ pour l'issue 1. Une seule mesure : vos chiffres varieront.

**Ce que les vrais modèles ont montré.** Au premier essai, Haiku a expliqué à la personne comment changer le port, au lieu de classer sa question : il ne recevait que le texte de l'issue. `reponse.mjs` a refusé, rien n'est allé plus loin. D'où la consigne écrite en tête de la demande, dans `agents.yml`. Un faux modèle ne trouve pas ce genre de défaut.

Sources : [Supported AI models](https://docs.github.com/en/copilot/reference/ai-models/supported-models), [Copilot CLI dans Actions](https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli-in-actions), [règles des rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets), [environnements](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments).
