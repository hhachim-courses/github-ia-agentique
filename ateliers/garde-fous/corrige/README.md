# Corrigé : des garde-fous qui tiennent

Les fichiers complets sont dans [`fichiers/`](fichiers/). Pour comparer : `make corrige A=garde-fous`.

## 1. CODEOWNERS

La dernière ligne qui correspond l'emporte. Placée à la fin, `*` reprend tout, y compris `infra/` et `.github/`. On écrit donc du **plus général au plus précis**. Le cours fait l'inverse trois fois, avec `* @core-team` en dernier : l'équipe sécurité n'y est jamais appelée.

Ici, `*` n'a pas de propriétaire, ce qui est permis et veut dire « personne à déranger ». Seul, CODEOWNERS ne fait que **demander** une relecture. Pour l'exiger : règle *Require review from Code Owners* dans un ruleset.

## 2. Le hook

Essayé avec le vrai Copilot CLI 1.0.128, le 2026-12-17 :

| Cas | Résultat |
|---|---|
| Format du cours, en session | `Invalid hook configuration … hooks must be an object`, puis `sudo` passe |
| Format du cours, mode `-p` | Rien à l'écran, l'erreur n'est que dans `~/.copilot/logs` ; `sudo` est lancé |
| Format de GitHub, dossier de confiance | `Denied by preToolUse hook: sudo est interdit` |
| Même hook, mode `-p`, dossier **pas** déclaré de confiance | Un avertissement, et `sudo` est lancé |

Le dernier cas est celui d'une CI. Il faut y déclarer le dossier dans `trustedFolders`, dans `~/.copilot/config.json`, et contrôler que l'avertissement *« Skipped repository hooks »* n'apparaît pas.

**Le contournement** : `X=su; ${X}do -n true` passe, et un alias git lance ce qu'on veut : `git -c alias.x="!commande" x`. Une liste d'interdictions attrape les accidents, pas une volonté.

Deux pièges, d'après la doc. Un hook qui sort avec un code non nul **refuse** l'appel : un script terminé par `[[ … ]] && echo …` bloque donc `npm test`. Un hook trop **lent**, lui, laisse passer.

## 3. L'approbation

Deux accords différents, à ne pas confondre : **autoriser les contrôles** (exécuter le code de l'agent) et **approuver la PR** (accepter ce code). GitHub demande le premier pour toute PR créée avec le `GITHUB_TOKEN`, et par défaut pour celles de l'agent cloud de Copilot.

| Version | Après approbation |
|---|---|
| Cours : `pull_request` seul | Rien ne se relance, le contrôle reste rouge |
| Avec `pull_request_review` en plus | Un contrôle rouge **et** un vert. Rendu obligatoire, il bloque encore |
| Un commit status `human-approval` | Un seul verdict, remplacé à chaque événement |

Le corrigé ne compte que les personnes ayant le droit d'écriture, autres que l'auteur, et seulement pour le **dernier** commit. Si l'évaluation échoue, il publie `error` : jamais un vieux vert. `dismissed` compte aussi : sans lui, un accord retiré laisserait le vert en place.

**Un commit vide ne compte pas.** Essayé : après un `git commit --allow-empty`, GitHub reporte l'approbation sur le nouveau commit, et le verdict reste vert. Le diff relu est le même. Dès qu'une ligne change, il repasse à `pending`.

**La porte fermée sur soi.** Le ruleset n'a aucune exception (`bypass_actors` est vide) : le propriétaire aussi doit passer par une PR approuvée par quelqu'un d'autre. C'est le but. Seul sur un projet, on s'ajoute une exception, en sachant qu'elle affaiblit la règle.

`github-copilot[bot]` n'existe pas : l'API renvoie `Copilot`. Reconnaître un agent à son nom laisse donc des trous, sans erreur. Exiger une personne pour **toutes** les PR est plus simple et plus sûr.

**Limite.** Une PR qui modifie ce workflow pourrait publier elle-même le status vert. D'où `/.github/` dans CODEOWNERS, avec relecture exigée. Sur un projet à plusieurs, les règles natives (une approbation, par un propriétaire, du dernier commit) font presque tout ; le workflow sert surtout à écarter les approbations de bots.

## 4. Les outils

La **4**. L'agent n'a besoin d'aucun shell, seulement d'un texte. La 1 donne tout. La 2 paraît limitée, mais un alias git lance n'importe quelle commande. La 3 n'y change rien : l'alias contourne aussi l'interdiction.

Sources : [GITHUB_TOKEN et PR de bots](https://docs.github.com/en/actions/concepts/security/github_token), [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners), [hooks](https://docs.github.com/en/copilot/reference/hooks-reference).
