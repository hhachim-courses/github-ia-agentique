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

## À retenir

- Une demande vague donne une PR plausible. Un contrat dit **quoi, où, et comment on saura**.
- « La CI passe » est nécessaire, jamais suffisant.
- Un contrôle qui cherche un **modèle** n'a pas lu le **plan**.
- L'agent déclare son périmètre ; c'est la demande qui le fixe.
- On sépare planifier et coder par les **droits**, pas par une consigne.

**Et à l'examen.** Attendez-vous au circuit du cours : branche, PR avec son plan, relectures, contrôles, fusion. Son *Plan Gate* cherche le fichier `Github/pull_request_template.md` ; le vrai dossier est `.github`. Retenez aussi ses deux options : ***plan-first*** pour le risque élevé (workflows, infrastructure, authentification, production), ***plan + execution*** dans la même PR pour le reste. Les deux sont relues avant fusion : seul le **moment** change.

**En dépôt privé**, avec l'offre gratuite, GitHub refuse le ruleset : les contrôles sont rouges, mais rien ne bloque.
