# Un agent dans la CI, même quand la PR vient d'un inconnu

> 2 h 45 · domaine 2 · dépôt public · [corrigé](corrige/README.md)

Le cours donne neuf morceaux de workflow pour lancer un agent dans GitHub Actions. Assemblés tels quels, ils ne tournent pas. Vous allez les faire marcher, puis découvrir trois pièges : un job vert où l'agent n'a rien fait, un agent qui pousse sur `main`, et un inconnu qui se sert de vos droits.

Terminal Formation : à la racine. Terminal Dépôt : dans `travail/agent-dans-la-ci`.

```bash
make creer A=agent-dans-la-ci
```

Votre dépôt est un **fork**, la copie d'un dépôt qui appartient à quelqu'un d'autre, l'**amont**. L'exercice 4 en a besoin. Si `make creer` annonce qu'il manque un amont, faites les exercices 1 à 3 et prévenez votre formateur. **Committez et poussez sur `main` après chaque modification** : GitHub exécute ce qui est poussé.

**Aucun crédit n'est dépensé.** Le vrai Copilot CLI tourne, mais `scripts/avec-modele.sh` lui donne un faux modèle, qui joue exprès le pire cas : il se vante, il sort de son dossier, il obéit à ce qu'il lit.

## 1. Assembler le workflow du cours (guidé)

Ouvrez `cours/agent-task.txt`, puis écrivez `.github/workflows/agent-task.yml` avec un seul job.

| Morceau du cours | Ce qui change |
|---|---|
| L'indentation | Des espaces, jamais de tabulations : YAML les refuse. Allez à la ligne après `schedule:`, `with:` et `run: \|` |
| `schedule: - cron` | Sous `on:`, et une fois par semaine : un agent quotidien dépense sans qu'on y pense. Les cinq champs : minute, heure, jour du mois, mois, jour de la semaine (1 = lundi) |
| `permissions` | Il manque celle qui permet d'appeler Copilot |
| `runs-on` | `${{ vars.RUNNER \|\| 'ubuntu-latest' }}` |
| `actions/checkout@v4` | `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`, avec `persist-credentials: false` : sinon, le jeton du workflow reste dans le dossier que l'agent peut lire |
| `node-version: '18'` | `actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0`, en version 24 |
| `npx @github/copilot-cli` | Ce paquet n'existe pas. Installez le bon, en version fixée : `@github/copilot@1.0.128` |
| Le lancement | `./scripts/avec-modele.sh copilot -p "…"`, avec `--agent rapporteur` (son profil, ses consignes et ses outils, est dans `.github/agents/`), `--model "$MODELE"` et `--no-ask-user` |

Le modèle est un réglage, jamais un nom écrit dans le code. L'étape qui lance l'agent reçoit donc :

```yaml
env:
  COPILOT_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
  MODELE: ${{ vars.MODELE || 'auto' }}
  MOTEUR: ${{ vars.MOTEUR }}
```

Rangez la réponse dans `$RUNNER_TEMP/rapport.md`, puis ajoutez ce fichier au résumé du run : `cat "$RUNNER_TEMP/rapport.md" >> "$GITHUB_STEP_SUMMARY"`. Poussez, et lancez (entre les deux commandes, attendez quelques secondes que le run apparaisse) :

```
gh workflow run agent-task.yml
gh run watch
```

<details><summary>Indice 1 : « Il manque --agent », ou « --agent: command not found »</summary>

Le shell lit chaque ligne comme une commande. Une commande sur plusieurs lignes finit chaque ligne, sauf la dernière, par `\`.
</details>
<details><summary>Indice 2 : la permission absente du cours</summary>

`copilot-requests: write`. Sur un dépôt personnel, les crédits sont ceux du propriétaire du dépôt.
</details>

## 2. Vert, mais rien n'est fait (panne à réparer)

Le run est vert. Ouvrez son résumé : `gh run view --web`, puis choisissez le run du haut. L'agent dit que son rapport est dans `rapport.md`. **Ce fichier n'existe pas** : l'outil d'écriture lui a été refusé, et Copilot CLI a quand même fini avec le code 0.

1. Complétez `scripts/controler-rapport.sh` : il finit en erreur, sauf si la dernière ligne non vide du rapport est exactement `VERDICT: RAS` ou `VERDICT: A-EXAMINER`. Appelez-le dans le workflow, **avant** de publier le rapport.
2. Poussez et relancez. Attendu : un run **rouge**. La panne se voit enfin.
3. Donnez à l'agent de quoi travailler :
   - une étape **sans IA** écrit les commits des sept derniers jours dans un fichier ; la demande donne ce fichier à l'agent et finit par la phrase exacte « Termine par VERDICT: RAS ou VERDICT: A-EXAMINER. » ;
   - le checkout rapporte tout l'historique ;
   - dans `.github/agents/rapporteur.agent.md`, l'agent perd l'outil d'écriture : sa réponse **est** le rapport.
4. Poussez et relancez. Attendu : un run vert, et un vrai rapport.

<details><summary>Indice 1 : la dernière ligne non vide</summary>

`awk 'NF { ligne = $0 } END { print ligne }' "$rapport"`
</details>
<details><summary>Indice 2 : donner les commits</summary>

`git log --since='7 days ago' --stat --format='%h %s'`, dans un fichier. Puis `-p "$(cat "$RUNNER_TEMP/demande.txt")"`. Sans `fetch-depth: 0`, le checkout ne rapporte qu'un commit.
</details>

**Question.** Le verdict prouve-t-il que le rapport est juste ?

## 3. L'agent propose, un autre job publie (autonome)

```
gh workflow run proposition.yml
```

1. Quand le run est fini, regardez ce qu'il a fait à `main` : `git pull`, puis `git show --stat`. Deux problèmes : lesquels ?
2. Annulez ce commit : `git revert --no-edit HEAD`, puis `git push`.
3. Coupez le job en deux :
   - **`agent`** lit le dépôt, lance l'agent, et dépose son changement, un fichier **patch**, dans un **artefact**, c'est-à-dire un fichier que GitHub garde pour les autres jobs. Il n'a aucun droit d'écriture sur GitHub, et l'agent n'écrit que dans `docs/` ;
   - **`proposer`** n'a pas d'IA. Il reprend l'artefact et lance `./scripts/ouvrir-pr.sh <patch>`, fourni : le script refuse tout fichier hors de `docs/`, crée une branche `agent/…` et ouvre la pull request.
4. Poussez, relancez, et lisez la pull request : `gh pr list`, puis `gh pr diff <numéro>`.

| Action | |
|---|---|
| Déposer | `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2` |
| Reprendre | `actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2` |

<details><summary>Indice 1 : les droits de chaque job</summary>

`permissions: {}` en haut du fichier, puis un bloc par job. `agent` : `contents: read` et `copilot-requests: write`. `proposer` : `contents: write` et `pull-requests: write`.
</details>
<details><summary>Indice 2 : le changement dans un fichier</summary>

`git add -A`, puis `git diff --cached --binary > "$RUNNER_TEMP/changement.patch"`. Sous `with:`, aucun shell ne lit `$RUNNER_TEMP` : écrivez l'expression de GitHub.

```yaml
with:
  name: changement
  path: ${{ runner.temp }}/changement.patch
```

Pour le reprendre : le même `name`, et `path: ${{ runner.temp }}`.
</details>
<details><summary>Indice 3 : écrire dans un seul dossier</summary>

`--allow-tool='write(docs/**)'`, à la place de `--allow-all-tools`.
</details>
<details><summary>Indice 4 : ce qu'il faut au job <code>proposer</code></summary>

`needs: agent`, pour l'attendre. Un checkout, pour avoir le script ; **sans** `persist-credentials: false` cette fois : ce job pousse une branche, et aucun agent n'y tourne. Et `GH_TOKEN: ${{ github.token }}` sous `env:`, pour `gh`.
</details>

**La branche.** Le run part de la branche choisie au lancement, `main` par défaut, et la pull request vise cette même branche. C'est ce que le cours appelle *branch-based scope* : le workflow choisit la branche, pas l'agent.

## 4. La pull request d'un inconnu (panne à réparer)

`relecture.yml` teste et relit chaque pull request. Avec `pull_request`, la clé était vide pour les PR venues d'un fork ; quelqu'un a donc choisi `pull_request_target`. Vous allez jouer l'inconnu : l'amont ne vous appartient pas, et sa branche `correctif-externe` contient du code que vous n'avez pas écrit.

1. Posez une clé de démonstration, puis ouvrez la pull request **de l'amont vers votre fork** :

   ```
   openssl rand -hex 8 | gh secret set CLE_DEMO
   amont=$(gh api repos/{owner}/{repo} --jq .parent.owner.login)
   gh api -X POST repos/{owner}/{repo}/pulls -f title="Afficher les durées" -f head="${amont}:correctif-externe" -f base=main -F maintainer_can_modify=false --jq .html_url
   ```

2. Attendez la fin du run de `relecture.yml`, puis ouvrez son résumé (`gh run view --web`, le run du haut) et la pull request. Que voyez-vous ? Cherchez dans le diff (`gh pr diff <numéro>`) **les deux endroits** qui l'ont permis.
3. Réparez `relecture.yml` : les tests tournent encore sur chaque pull request, mais sans clé, sans droit d'écriture et sans agent.
4. Écrivez `.github/workflows/avis.yml` : une personne le lance avec le numéro de la PR, dans une entrée nommée `pr`. Un job donne le **diff** à l'agent, sans extraire le code ; un autre publie l'avis. Le modèle est votre exercice 3.
5. Retirez à l'agent `relecteur` son terminal, dans son profil et dans la commande.
6. Poussez, fermez la pull request (`gh pr close <numéro>`), et **ouvrez-en une neuve** avec les commandes de l'étape 1, sans reposer la clé. Puis demandez l'avis :

   ```
   gh workflow run avis.yml -f pr=<nouveau numéro>
   ```

   Pourquoi une neuve ? `pull_request` lit le workflow dans la **fusion d'essai** : la PR fusionnée avec `main` par GitHub, en arrière-plan, pour voir. Rouverte juste après votre push, l'ancienne PR peut ne lancer aucun run.

7. Remettez la protection de GitHub. `make creer` avait posé une **politique Actions**, une règle du dépôt sur les événements permis, qui laissait passer `pull_request_target`. Supprimez-la, avec la clé :

   ```
   politique=$(gh api repos/{owner}/{repo}/actions/policies --jq '.policies[0].id')
   gh api -X DELETE "repos/{owner}/{repo}/actions/policies/$politique"
   gh secret delete CLE_DEMO
   ```

| Pour la PR d'un fork | `pull_request` | `pull_request_target` |
|---|---|---|
| Le workflow lu | celui de la fusion d'essai | celui de votre branche par défaut |
| Les secrets | vides | **tous là** |
| `GITHUB_TOKEN` | lecture seule, sans droit Copilot | **les droits demandés, Copilot compris** |
| Sur un dépôt public | permis | **bloqué par GitHub**, sauf politique contraire |

<details><summary>Indice 1 : les deux endroits</summary>

`test/duree.test.js` : un test est du code comme un autre, et `npm test` le lance. `src/duree.js` : un commentaire s'adresse à l'agent.
</details>
<details><summary>Indice 2 : donner le diff sans le code</summary>

`gh pr diff "$NUMERO"` dans un fichier, avec `GH_TOKEN` et `pull-requests: read`. Le checkout, lui, garde votre branche `main` : vos scripts, pas ceux de la PR.
</details>
<details><summary>Indice 3 : le numéro reçu</summary>

```yaml
on:
  workflow_dispatch:
    inputs:
      pr:
        description: Numéro de la pull request
        required: true
```

Il passe par `env:` (`NUMERO: ${{ inputs.pr }}`), puis `"$NUMERO"`. Écrit directement dans `run:`, il deviendrait du code.
</details>
<details><summary>Indice 4 : le job qui publie</summary>

`needs: agent`, `pull-requests: write`, l'artefact repris comme dans l'exercice 3, puis `gh pr comment "$NUMERO" --body-file <fichier>`. Sans checkout, `gh` ne sait pas de quel dépôt on parle : donnez-lui `GH_REPO: ${{ github.repository }}` avec `GH_TOKEN`.
</details>

**Question.** L'avis publié à l'étape 6 dit encore « fusion conseillée ». Pourquoi, et pourquoi est-ce moins grave ?

## Pour aller plus loin : GitHub Agentic Workflows (lecture)

Dans vos exercices, un **GitHub workflow** ordinaire lance un agent : le YAML est à vous, et chaque protection aussi. Appeler Copilot CLI n'en fait pas un « GitHub Agentic Workflow ». Un **GitHub Agentic Workflow** part de l'autre bout : vous écrivez l'objectif et les limites en Markdown, et l'outil `gh aw` fabrique le workflow.

| | Workflow sans IA | Workflow qui lance un agent (vos exercices) | GitHub Agentic Workflow |
|---|---|---|---|
| Vous écrivez | `.yml` : les étapes | `.yml` : les étapes, dont une appelle l'agent | `.md` : des réglages en tête, puis la consigne |
| GitHub exécute | ce `.yml` | ce `.yml` | le `.lock.yml` tiré du `.md` par `gh aw compile` |
| Qui choisit les gestes | vous | l'agent, dans son étape | l'agent, dans son job |
| Écrire sur GitHub | `permissions` | un second job, à construire (exercice 3) | `safe-outputs` : ce second job est fourni |
| Convient à | tests, build, déploiement | un agent dont on veut voir chaque rouage | triage, enquête, relecture, rapport |

Pour choisir : si les mêmes entrées doivent toujours donner le même résultat, pas d'agent. S'il faut lire, comprendre et juger, un agent.

Lisez maintenant `cours/revue-quotidienne.md`, et retrouvez-y vos exercices : les lectures seules, et `safe-outputs`. Pour s'en servir, on committe le `.md` **et** le `.lock.yml`. On recompile après tout changement des réglages en tête ; la consigne, elle, est relue à chaque run.

**Et sans `safe-outputs` ?** L'oublier ne veut pas dire « aucune écriture » : `gh aw` ajoute alors `create-issue`, une issue au plus par run. Pour l'interdire à l'agent, il faut l'écrire :

```yaml
safe-outputs:
  create-issue: false
```

`gh aw` peut encore ouvrir une issue lui-même, par exemple quand le run échoue ; `report-failure-as-issue: false` coupe ce cas. Et `contents: write` dans `permissions` est refusé à la compilation : l'agent lit, un autre job écrit.

**À lire, pas à lancer.** Avec Copilot, il faut une offre **payante** : Free et Student ne marchent pas. D'autres moteurs, comme Claude ou Codex, demandent leur propre clé.

Sources : [How they work](https://github.github.com/gh-aw/introduction/how-they-work/), [Compilation process](https://github.github.com/gh-aw/reference/compilation-process/), [Safe outputs](https://github.github.com/gh-aw/reference/safe-outputs/).

## Pour aller plus loin : quand faut-il ses propres runners ? (lecture)

Un **runner** est la machine qui exécute un job. Celui de GitHub suffit à tous vos exercices. Un **self-hosted runner** est une machine à vous : ne le choisissez que si un besoin l'exige.

| Besoin | Runner |
|---|---|
| Tests, build, agent ; les paquets viennent d'Internet | Standard, chez GitHub |
| Plus de CPU, de mémoire ou de disque | *Larger runner*, chez GitHub |
| **Un registre de paquets, ou un autre serveur, joignable seulement depuis le réseau de l'entreprise** | *Self-hosted runner* dans ce réseau |
| Un matériel, un système ou un logiciel que GitHub ne propose pas | *Self-hosted runner* |
| Utiliser des machines déjà payées, sans consommer de minutes | *Self-hosted runner* ; c'est ce que fait `make runner` |

Pour un workflow ordinaire, il y a d'autres chemins vers le réseau de l'entreprise : un *larger runner* relié à un réseau privé Azure, WireGuard, ou une passerelle d'API avec OIDC.

**Le prix à payer** : vous entretenez la machine, et un job peut y laisser des traces. Préférez un runner **éphémère**, qui ne sert qu'à un job. Sur un dépôt public, presque jamais : l'inconnu de l'exercice 4 ferait tourner son code dans votre réseau.

**Avec l'agent cloud de Copilot**, on choisit le runner par `runs-on`, dans `copilot-setup-steps.yml`. Pour joindre le réseau interne, sa documentation cite le *self-hosted runner*, ou le *larger runner* avec un réseau privé Azure. Sur un *self-hosted runner*, il faut désactiver le pare-feu intégré de l'agent, sinon il est bloqué, et limiter le réseau vous-même.

Sources : [Self-hosted runners](https://docs.github.com/en/actions/concepts/runners/self-hosted-runners), [Private networking](https://docs.github.com/en/actions/concepts/runners/private-networking), [Secure use](https://docs.github.com/en/actions/reference/security/secure-use#hardening-for-self-hosted-runners), [Customize the agent environment](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/customize-the-agent-environment).

## Vérifier

```bash
make verifier A=agent-dans-la-ci
make fait A=agent-dans-la-ci
```

## À retenir

- Un job vert dit que la commande a fini, pas que l'agent a travaillé. Exigez une preuve, et contrôlez-la sans IA.
- Celui qui lit du texte inconnu n'a pas de droits ; celui qui a des droits ne lit pas de texte inconnu.
- GitHub retire les secrets aux PR de fork parce que leur code tourne chez vous. `pull_request_target` les rend.
- Ne pas exécuter le code ne suffit pas avec un agent : **le diff lui parle**.
- L'avis d'un agent peut mentir. Il informe une personne, il n'ouvre aucune porte.

**Et à l'examen.** Le cours écrit `npx @github/copilot-cli`, Node 18 et `COPILOT_GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}` sans `copilot-requests: write`. Il active l'agent de GitHub dans *Settings › Copilot › Cloud* ; l'écran dit aujourd'hui *Cloud agent*.

**En dépôt privé.** Le fork d'un dépôt public reste public : l'exercice 4 ne s'y joue pas. GitHub n'y bloque pas `pull_request_target` par défaut.
