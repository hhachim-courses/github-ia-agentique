# Un plan avant le code

> 1 h 30 · domaine 1 · dépôt public · [corrigé](corrige/README.md)

« Améliorer la liste des tickets » : c'est tout ce qu'on a demandé à l'agent. Il a rendu une PR qui change l'ordre de tri, supprime un test et s'ouvre tous les droits. Tous les contrôles sont verts, y compris celui qui « exige un plan ». Vous allez écrire une vraie demande, un contrôle qui lit vraiment le plan, et un agent qui attend votre accord avant de coder.

**Il faut** Node.js 22 ou plus, jq, et `gh` connecté.

Terminal Formation : à la racine. Terminal Dépôt : dans `travail/plan-avant-code`.

```bash
make creer A=plan-avant-code
```

L'agent est simulé par un script : ni abonnement, ni crédit.

## 1. Une demande vague, une PR ratée (guidé)

*Terminal Dépôt* :

```
gh pr list
gh pr view <numéro> --json title,body --jq '.title, .body'
gh pr diff <numéro>
gh pr checks <numéro>
```

1. Quatre constats sont dans `analyse.json`. Donnez à chacun l'anti-pattern qui lui correspond :

   | À écrire | Anti-pattern | Il manque |
   |---|---|---|
   | `sans-plan` | *Planless execution* | une démarche écrite avant le code |
   | `trop-de-droits` | *Over-permissioned agent* | le moindre privilège |
   | `raisonnement-cache` | *Hidden reasoning* | les hypothèses et les choix |
   | `confiance-aveugle` | *Blind trust in automation* | un regard sur ce que la CI ne teste pas |

2. Récrivez la demande : un **contrat de tâche**, dans `contrats/filtre-par-priorite.md`. Voici le vrai besoin : *« Je veux voir seulement les tickets d'une priorité, par exemple haute. Une priorité qui n'existe pas doit donner une erreur. Le reste ne bouge pas. »*

   | Partie | Répond à |
   |---|---|
   | *Inputs* | Que faut-il faire, où a-t-on le droit d'écrire, qu'est-ce qui est interdit ? |
   | *Outputs* | Que doit-on recevoir ? |
   | *Success criteria* | Comment saura-t-on que c'est réussi ? Trois critères au moins, qu'on peut **vérifier**, dont un exemple avec une priorité précise et le cas de la priorité qui n'existe pas |

   Écrivez les dossiers permis entre accents graves : `` `src/` ``. Le code est dans `src/`, les tests dans `test/`.

3. Contrôlez-le, puis publiez-le dans une issue. Notez son numéro : c'est celui du contrat.

   ```
   node scripts/plan.mjs contrat contrats/filtre-par-priorite.md
   gh issue create --title "Filtre par priorité" --body-file contrats/filtre-par-priorite.md
   ```

<details><summary>Indice : un critère vérifiable</summary>

« Le filtre marche bien » ne se vérifie pas. « `filtrer(tickets, "haute")` ne rend que les tickets de priorité haute » se vérifie. « `npm test` passe » est nécessaire, et ne suffit pas : la PR ratée le remplit.
</details>

## 2. Le contrôle qui ne lit pas le plan (panne à réparer)

Le contrôle `require-plan` vient du cours. Il est vert sur la PR ratée, qui n'a aucun plan.

1. Ouvrez `.github/workflows/plan-gate.yml`. Que vérifie-t-il, au juste ?
2. Donnez un modèle aux PR. Remplacez `.github/pull_request_template.md` par celui du cours, plus une première ligne qui nomme le contrat :

   ```md
   ## Plan (required)
   - **Contract (issue):**
   - **Goal:**
   - **Scope (paths/files):**
   - **Steps:**
     1.
     2.
     3.
   - **Success criteria (verifiable):**
     - [ ] Required checks pass
     - [ ] Security signals reviewed (as applicable)
   - **Risks + mitigations:**
   - **Rollback / escalation plan:**

   ## Evidence
   - Workflow run(s):
   - Scan results (if applicable):

   ## Review checklist
   - [ ] Plan reviewed and approved
   - [ ] Required reviews satisfied
   - [ ] Required checks satisfied
   ```

3. Récrivez le contrôle. Gardez le nom du job, `require-plan`. Deux étapes, avec `scripts/plan.mjs` :

   | Commande | Refuse |
   |---|---|
   | `node scripts/plan.mjs verifier <description.md>` | un plan absent ou incomplet ; sinon, affiche le numéro du contrat |
   | `node scripts/plan.mjs perimetre <contrat.md> <fichiers.txt>` | un fichier changé que le contrat ne permet pas |

   Le numéro du contrat est celui que **cette** PR cite : ne l'écrivez pas en dur. Le plan est dans la **description de la PR** (`github.event.pull_request.body`), le contrat dans l'issue. Le contrôle doit aussi repartir quand on **modifie la description**.

4. Committez, poussez sur `main`, puis faites juger de nouveau la PR ratée :

   ```
   gh pr update-branch <numéro>
   gh pr checks <numéro> --watch
   ```

   « `no checks reported` » : GitHub n'a pas encore lancé les contrôles. Attendez quelques secondes et recommencez.

   `require-plan` est rouge : il n'y a pas de plan.
5. Donnez-lui un plan complet. Le contrôle doit repartir **tout seul**, et rester rouge, pour une autre raison. Laquelle ? (Dans le navigateur, le menu *Edit* de la description fait la même chose que la deuxième ligne.)

   ```
   node scripts/agent.mjs plan <numéro du contrat> > /tmp/plan.md
   gh api -X PATCH repos/{owner}/{repo}/pulls/<numéro> -F body=@/tmp/plan.md --jq .html_url
   gh run list --workflow plan-gate.yml
   gh run view <numéro du run> --log-failed
   ```

   Prenez le run **le plus récent** : le nouveau met quelques secondes à apparaître. La bonne raison commence par « hors du contrat ». Si c'est une autre erreur, votre contrôle est cassé, pas la PR.

Laissez cette PR ouverte.

**À savoir.** Une PR est jugée par **sa propre version** du workflow : une PR qui modifie `plan-gate.yml` peut donc se rendre verte. Ce contrôle aide un agent de bonne foi. Pour l'imposer, il faut protéger `.github/` : atelier `garde-fous`.

<details><summary>Indice 1 : lire la description</summary>

Ne collez jamais `${{ github.event.pull_request.body }}` dans `run:` : ce texte deviendrait une commande, et c'est un agent qui l'écrit. Passez-le par une variable : `env: DESCRIPTION: …`, puis `printf '%s\n' "$DESCRIPTION" > "$RUNNER_TEMP/plan.md"`.
</details>
<details><summary>Indice 2 : les déclencheurs</summary>

Sans `types:`, `pull_request` écoute `opened`, `synchronize` (un nouveau commit) et `reopened`. Une description modifiée, c'est `edited`.
</details>
<details><summary>Indice 3 : le contrat et les fichiers</summary>

```
gh issue view "$CONTRAT" --json body --jq .body
gh pr diff "$PR" --name-only
```

`gh` a besoin de `GH_TOKEN: ${{ github.token }}`, et le workflow de trois droits de lecture : `contents`, `issues`, `pull-requests`.
</details>
<details><summary>Indice 4 : le numéro du contrat est vide</summary>

Dans `echo "contrat=$(node …)"`, l'échec est avalé. Mettez le résultat dans une variable, sur sa propre ligne.
</details>

**Question.** On compare les fichiers au contrat de l'issue, pas au champ *Scope* du plan. Pourquoi ?

## 3. Planifier, puis coder (panne à réparer)

`.github/workflows/agent.yml` lance l'agent quand on pose le label `agent` sur une issue. Lisez-le : combien de décisions humaines entre la demande et le code ?

Séparez-le en deux jobs :

| Label posé | Le job | Droit sur le code |
|---|---|---|
| `agent` | écrit le plan, le vérifie, le publie en commentaire de l'issue | `contents: read` |
| `plan-approuve` | reprend **ce** plan, code, ouvre la PR | `contents: write` |

Un plan incomplet ne doit jamais être publié. Le second job ne redemande pas de plan à l'agent : il en recevrait peut-être un autre que celui que vous avez lu. Il reprend le **dernier plan publié par l'agent**, pas le dernier commentaire : sur un dépôt public, tout le monde peut commenter.

Poussez sur `main`, puis jouez toute la chaîne avec l'issue de votre contrat :

```
gh issue edit <contrat> --add-label agent
gh run watch
gh issue view <contrat> --json comments --jq '.comments[-1].body'
```

Attendez quelques secondes avant `gh run watch`, sinon il propose l'ancien run. **Lisez le plan.** S'il n'est pas encore là, attendez : on n'approuve pas un plan qu'on n'a pas vu. Puis :

```
gh issue edit <contrat> --add-label plan-approuve
gh run watch
```

La PR vient d'un bot : ses deux contrôles attendent votre accord, et `gh pr checks` répond `no checks reported` jusque-là. Lisez son diff, puis :

```
gh run list --status action_required
gh api -X POST repos/{owner}/{repo}/actions/runs/<numéro du run>/approve
```

Enfin, rendez les deux contrôles obligatoires, et comparez les deux PR :

```
gh api -X POST repos/{owner}/{repo}/rulesets --input rulesets/plan-requis.json
gh pr list --json number,title,mergeStateStatus
```

`CLEAN` : elle peut être fusionnée. `BLOCKED` : non. `UNKNOWN` : GitHub calcule encore, relancez. À partir d'ici, `main` refuse aussi vos `git push` : pour corriger encore, retirez la règle (*Settings › Rules › Rulesets*), poussez, reposez-la.

<details><summary>Indice 1 : un job par label</summary>

`if: github.event.label.name == 'agent'`, et l'autre label pour l'autre job. Donnez à chaque job son propre bloc `permissions`.
</details>
<details><summary>Indice 2 : publier et relire le plan</summary>

```
gh issue comment "$NUMERO" --body-file "$RUNNER_TEMP/plan.md"
gh issue view "$NUMERO" --json comments \
  --jq '[.comments[] | select(.author.login == "github-actions")] | last | .body'
```
</details>
<details><summary>Indice 3 : recommencer</summary>

« A branch named … already exists », ou label `plan-approuve` posé avant que le plan existe : supprimez la branche de l'agent (`git push origin --delete agent/issue-<contrat>`), puis retirez et reposez le label `plan-approuve`.
</details>

**Question.** Pour un renommage dans la documentation, garderiez-vous ces deux temps ?

## Vérifier

```bash
make verifier A=plan-avant-code
make fait A=plan-avant-code
```

Les lignes « essai : » jouent vos jobs sur votre machine, avec un faux `gh` et des PR inventées. Rien n'est envoyé à GitHub.

## Pour aller plus loin : garder la trace d'un changement (lecture)

Ici, le contrat est dans l'issue et le plan dans la PR. Pour un changement plus gros, on veut tout retrouver au même endroit, des mois plus tard. [Spec Kit](https://github.com/github/spec-kit), de GitHub, crée un dossier par changement. Nous lui donnons le numéro de l'issue :

```text
specs/012-export-csv/
├── spec.md          le besoin                          Spec Kit
├── plan.md          la solution prévue                 Spec Kit
├── research.md      les choix de ce changement         Spec Kit
├── tasks.md         les étapes                         Spec Kit
├── evidence.md      ce qui prouve que ça marche        notre ajout
└── explanations/    une question, une réponse simple   notre ajout
```

C'est une **convention proposée par cette formation**, pas un point du cours ni de l'examen. Pourquoi celle-ci, et ce que nous avons écarté : [ADR 0001](../../docs/adr/0001-un-dossier-par-changement.md).

**Le numéro.** Seul, Spec Kit prend le numéro suivant, pas celui de l'issue. Donnez-lui le dossier :

```
/speckit-specify SPECIFY_FEATURE_DIRECTORY=specs/012-export-csv Exporter les tickets filtrés en CSV
```

**Retrouver les fichiers de l'issue 12.**

```
n=12
find specs/$(printf '%03d' "$n")-*/ -type f
git log --all --oneline -- "specs/$(printf '%03d' "$n")-*"
```

La première commande liste ses fichiers ; la seconde cherche aussi sur les autres branches. Écrivez `n=12`, pas `n=012`. Sur GitHub.com : touche `t` dans le dépôt, puis `specs/012-`. Dans l'autre sens : `gh issue view 12`.

**L'issue et `spec.md` : pas de copie.**

| | L'issue | `spec.md` |
|---|---|---|
| Contient | la demande en quelques lignes, la discussion, l'état | le besoin précis, relu en PR |
| Fait foi | tant que `spec.md` n'existe pas | dès qu'il est fusionné |
| Si le besoin change | on en discute ici | on le corrige ici, par une PR |

Une fois `spec.md` fusionné, l'issue reçoit un **lien**, pas une copie. On garde son texte d'origine : c'est la trace de la demande.

Dans cet atelier, il n'y a pas de `spec.md` : c'est l'issue qui fait foi, et le contrôle la lit.

**Décider ou expliquer ?**

| Fichier | Il répond à | Exemple |
|---|---|---|
| ADR, dans `docs/adr/` | Qu'a-t-on décidé pour longtemps, et qu'a-t-on écarté ? | « Tous nos exports passent par une file d'attente » |
| `research.md` | Qu'a-t-on choisi pour ce changement ? | « Du CSV, pas de l'Excel » |
| `explanations/` | Pourquoi est-ce ainsi ? Bon ou mauvais, sans rien décider | « Pourquoi ce workflow a échoué, et les pistes », « Pourquoi l'export reste rapide » |

Dans une explication, écrivez « hypothèse » tant que la cause n'est pas vérifiée.

**Une tâche longue : où est la progression ?**

| Question | Où |
|---|---|
| Qu'est-ce qui est fait ? | `tasks.md` : `/speckit-implement` demande à l'agent de cocher `[X]` chaque tâche finie |
| Où en était-on, au milieu d'une tâche ? | la section « Reprise », en haut de `tasks.md` : notre ajout |
| Où en est-on, pour l'équipe ? | la PR en brouillon, avec un lien vers `tasks.md` |

```md
## Reprise

- **En cours :** T004, les lignes en erreur sont encore perdues
- **Prochain geste :** rendre leur numéro dans `src/import/rapport.mjs`
- **Bloqué par :** rien
```

- **Réécrite** à chaque arrêt, jamais allongée : l'historique est dans git.
- Une case se coche **après** la vérification, dans le même commit que le code. On pousse à chaque tâche.
- **Sur une autre machine**, redonnez le dossier : `export SPECIFY_FEATURE_DIRECTORY=specs/034-import-tickets` avant de lancer l'agent. Spec Kit le retient dans `.specify/feature.json`, que git ignore.
- Le `plan.md` et les *checkpoints* de Copilot CLI, dans `~/.copilot/session-state/`, restent sur le poste : ils ne remplacent pas `tasks.md`.

**Les preuves expirent.** Un artefact disparaît après 90 jours par défaut. Notez donc dans `evidence.md` le résultat, le commit testé, le lien, l'empreinte et la date d'expiration. Pour savoir s'il est encore là :

```
gh api repos/{owner}/{repo}/actions/artifacts/<id> --jq '[.expired, .expires_at, .digest]'
```

`true` : il a expiré. Erreur 404 : il est supprimé, ou vous n'y avez pas accès. Dans les deux cas, le résultat noté reste. Une preuve à garder plus longtemps se joint à une release avant cette date.

## Pour aller plus loin : `CONTRIBUTING.md` (lecture)

Comment un nouveau venu apprend-il qu'il faut une issue, un plan, puis une PR ? Par `CONTRIBUTING.md`. GitHub montre un lien vers ce fichier quand quelqu'un ouvre une issue ou une PR.

| Fichier | Pour qui |
|---|---|
| `README.md` | ceux qui découvrent ou utilisent le projet |
| `CONTRIBUTING.md` | les humains qui proposent un changement |
| `AGENTS.md` | les agents |

Un exemple court :

```md
# Contribuer

1. Ouvrez une issue. Une faute de frappe : une PR suffit.
2. Écrivez le plan, faites-le relire **avant** de coder.
3. Lancez `npm test`.
4. Ouvrez la PR avec `Closes #12`. Une autre personne la relit.

Un agent a écrit le code ? Vous en répondez : relisez-le d'abord.
Une faille ? Jamais dans une issue publique : voir `SECURITY.md`.
```

- **Où le mettre** : `.github/`, sinon la racine, sinon `docs/`. GitHub montre le premier trouvé, dans cet ordre. Sans aucun des trois, il prend celui du dépôt **public** `.github` de l'organisation ou du compte.
- **Il conseille, il ne bloque rien.** C'est `require-plan`, rendu obligatoire par le ruleset, qui impose le plan.
- **Pour un agent**, ne comptez pas sur une lecture automatique : la [page de GitHub sur les instructions de Copilot](https://docs.github.com/en/copilot/reference/custom-instructions-support) ne cite pas ce fichier. Écrivez dans `AGENTS.md` : « lis `CONTRIBUTING.md` avant de proposer un changement ».

## À retenir

- Une demande vague donne une PR plausible. Un contrat dit **quoi, où, et comment on saura**.
- « La CI passe » est nécessaire, jamais suffisant.
- Un contrôle qui cherche un **modèle** n'a pas lu le **plan**.
- L'agent déclare son périmètre ; c'est la demande qui le fixe.
- On sépare planifier et coder par les **droits**, pas par une consigne.

**Et à l'examen.** Attendez-vous au circuit du cours : branche, PR avec son plan, relectures, contrôles, fusion. Son *Plan Gate* cherche le fichier `Github/pull_request_template.md` ; le vrai dossier est `.github`. Retenez aussi ses deux options : ***plan-first*** pour le risque élevé (workflows, infrastructure, authentification, production), ***plan + execution*** dans la même PR pour le reste. Les deux sont relues avant fusion : seul le **moment** change.

**En dépôt privé**, avec l'offre gratuite, GitHub refuse le ruleset : les contrôles sont rouges, mais rien ne bloque.
