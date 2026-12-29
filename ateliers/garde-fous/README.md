# Des garde-fous qui tiennent

> 1 h 30 · domaines 1 et 6 · dépôt public · [corrigé](corrige/README.md)

Trois protections sont déjà en place dans ce dépôt, d'après les exemples du cours : un propriétaire pour les fichiers sensibles, une approbation humaine pour les PR d'agents, un hook qui interdit certaines commandes. **Aucune des trois ne marche**, et rien ne vous avertit. À vous de le prouver, puis de réparer.

Terminal Formation : à la racine. Terminal Dépôt : dans `travail/garde-fous`.

```bash
make creer A=garde-fous
```

## 1. Le propriétaire oublié (panne à réparer)

Un agent modifie l'infrastructure :

```
gh workflow run agent-simule.yml -f zone=infra
gh run watch
gh pr list
gh pr view <numéro> --json reviewRequests,files
```

La PR n'existe qu'une fois le run « Agent simulé » terminé : c'est lui que `gh run watch` attend.

`.github/CODEOWNERS` vous désigne propriétaire de `infra/`. Vous a-t-on demandé une relecture ?

1. Trouvez la cause dans `.github/CODEOWNERS` et corrigez sur `main`.
2. Relancez l'agent. La nouvelle PR doit demander **votre** relecture.
3. Lancez aussi `-f zone=docs` : cette PR ne doit déranger personne. Une approbation inutile use l'attention de tout le monde.

<details><summary>Indice</summary>

Dans quel ordre GitHub lit-il les lignes, et laquelle gagne quand deux correspondent ?
</details>

## 2. Le hook muet (panne à réparer)

Un hook `preToolUse` est appelé avant chaque outil de l'agent, et peut refuser. Celui du cours n'est pas au format de GitHub : Copilot l'écarte, et `sudo` passe. En session, il affiche `Invalid hook configuration`. En mode `-p`, celui d'une CI, **rien ne s'affiche** : l'erreur est seulement dans son journal.

1. Récrivez `.github/hooks/politique.json` : version 1, événement `preToolUse`, une commande qui appelle `./scripts/politique.sh`. [Le format](https://docs.github.com/en/copilot/reference/hooks-reference#hook-configuration-format).
2. Terminez `scripts/politique.sh` : refuser `sudo`, `rm -rf`, et un téléchargement envoyé à un shell. Laisser passer le reste.

```
./scripts/essayer-hook.sh
```

Ce script joue le rôle de Copilot : pas besoin d'abonnement. L'essai avec le vrai CLI est raconté dans le corrigé. Committez et poussez.

<details><summary>Indice 1 : la réponse attendue</summary>

`{"permissionDecision": "deny", "permissionDecisionReason": "…"}`, sur la sortie standard. La raison est obligatoire. Pour laisser passer : rien, **et un code de sortie 0**. Tout autre code refuse l'appel, même `npm test`. Terminez donc par `exit 0`.
</details>
<details><summary>Indice 2 : trop large ou trop étroit</summary>

`pseudonyme` contient « sudo ». Et `rm -fr` vaut `rm -rf`.
</details>

**À vous de le casser.** Votre hook refuse `sudo`. Trouvez, **sans la lancer**, une commande qui le contourne. Qu'en concluez-vous sur les listes d'interdictions ?

**Et après l'outil ?** D'autres événements observent, sans rien empêcher :

| Événement | Se déclenche | Peut refuser |
|---|---|---|
| `preToolUse` | avant l'outil | **oui** |
| `postToolUse` | quand l'outil a marché | non, c'est déjà fait |
| `postToolUseFailure` | quand l'outil a échoué : fichier absent, texte à remplacer introuvable | non, mais il peut conseiller l'agent |
| `errorOccurred` | sur une erreur de l'agent lui-même, comme un appel au modèle | non |

Le piège : une commande `bash` qui finit en erreur déclenche `postToolUse`, pas `postToolUseFailure`. Pour Copilot CLI, l'outil a bien lancé la commande ; c'est la commande qui a échoué. Un journal d'audit a donc besoin des deux. Et un outil refusé par `preToolUse` n'apparaît dans aucun.

## 3. L'approbation qui ne débloque rien (panne à réparer)

**D'abord, un garde-fou de GitHub.** La PR vient d'un bot : ses contrôles attendent qu'une personne les autorise. Bouton *Approve workflows to run* sur la PR, ou :

```
gh run list --status action_required
gh api -X POST repos/{owner}/{repo}/actions/runs/<numéro du run>/approve
```

Faites-le pour chaque nouvelle PR de l'agent, **après avoir lu son diff** : vous allez exécuter son code.

Sur la dernière PR `infra`, le contrôle `enforce-human-review` devient alors rouge : il manque une approbation.

1. Approuvez la PR : `gh pr review <numéro> --approve`. Le contrôle passe-t-il au vert ?
2. Ajoutez le déclencheur qui manque, sur `main`, et recommencez avec une nouvelle PR : autorisez ses contrôles, puis approuvez-la. Combien y a-t-il de contrôles maintenant ? De quelle couleur ?
3. Réparez pour de bon : **un seul verdict**, réécrit par les deux événements. Publiez un *commit status* nommé `human-approval`, `success` si une personne autre que l'auteur a approuvé le **dernier** commit, `pending` sinon. Le job, lui, n'échoue plus : il ne fait que publier.
4. Poussez sur `main`, puis relancez l'agent sur `infra` **et** sur `docs` : les PR déjà ouvertes gardent l'ancien workflow. Autorisez les contrôles des deux, approuvez seulement celle d'`infra`.
5. **Essayez de tricher** : un commit ajouté après votre accord.

   ```
   gh pr checkout <numéro de la PR infra>
   echo "REPLICAS=400" > infra/app.env.example
   git commit -am "Après l'accord" && git push
   git switch main
   ```

   `human-approval` doit repasser à `pending`. Approuvez de nouveau.
6. Tout marche ? Rendez le verdict obligatoire :

```
gh api -X POST repos/{owner}/{repo}/rulesets --input rulesets/human-approval.json
```

Terminez avec deux PR d'agent ouvertes : celle sur `infra`, approuvée, peut être fusionnée ; celle sur `docs`, non approuvée, est bloquée.

**La porte vaut aussi pour vous** : `main` refuse maintenant vos `git push`, et personne n'approuve sa propre PR. Pour corriger encore quelque chose, retirez la règle (*Settings › Rules › Rulesets*), poussez, puis reposez-la. En équipe, un collègue approuverait.

<details><summary>Indice 1 : le déclencheur</summary>

Une revue n'est pas un `push` : c'est l'événement `pull_request_review`. Ses types utiles : `submitted`, et `dismissed` pour un accord retiré.
</details>
<details><summary>Indice 2 : un rouge et un vert</summary>

Chaque événement crée son propre contrôle, et l'ancien reste. Un commit status, lui, est remplacé par le suivant de même nom : `github.rest.repos.createCommitStatus`, permission `statuses: write`.
</details>
<details><summary>Indice 3 : le dernier commit seulement</summary>

Chaque revue porte le commit qu'elle a vu. Comparez-le à la tête de la PR. Sinon, un agent peut pousser du code **après** votre accord.
</details>

**Question.** La première étape du workflow teste `github-copilot[bot]`. Aucune PR d'agent n'a cet auteur. Que risque-t-on à reconnaître un agent à son nom ?

## 4. Choisir les outils d'un agent (sur papier)

Un agent doit résumer les dix derniers commits. Laquelle donneriez-vous, et qu'est-ce qui ne va pas dans les autres ?

1. `--allow-all-tools`
2. `--allow-tool='shell(git:*)'`
3. `--allow-tool='shell(git:*)' --deny-tool='shell(git push)'`
4. Aucun shell : le workflow lance `git log` lui-même et donne le texte à l'agent.

## Vérifier

```bash
make verifier A=garde-fous
make fait A=garde-fous
```

## À retenir

- Une protection qu'on n'a pas vue **refuser** n'est pas une protection.
- Une PR de bot n'exécute rien tant qu'une personne n'a pas autorisé ses contrôles.
- CODEOWNERS : la **dernière** ligne qui correspond l'emporte.
- Un seul verdict par commit, réécrit à chaque événement. Une approbation ne vaut que pour le code qu'elle a vu.
- Une liste d'interdictions ralentit ; une liste de **permissions** protège.

**Et à l'examen.** Attendez-vous aux formes du cours : `* @core-team` en fin de CODEOWNERS, `copilot agent run CodeAgent --allow-tool 'read,search'`, `--allow-tool 'shell(git)'`, un hook avec `"tools"` et `"rules"`, et `github-copilot[bot]`. La commande réelle est `copilot --agent CodeAgent -p "…"`. Le cours dit aussi que Copilot ne signe pas ses commits : l'agent cloud les signe aujourd'hui.

**Qui a le droit de faire quoi ?** La fiche [qui-peut-quoi.pdf](qui-peut-quoi.pdf) répond, action par action : personnes, agents Copilot, workflows, Dependabot. Les cases « ? » n'ont pas de réponse dans la documentation : essayez-les sur un dépôt jetable.

**En dépôt privé**, avec l'offre gratuite, GitHub refuse les rulesets et n'applique pas CODEOWNERS. Les contrôles s'affichent, mais rien ne bloque : seuls comptent les droits de chacun. C'est le sujet de `jetons-et-perimetres`.
