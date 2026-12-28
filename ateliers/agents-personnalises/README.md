# Des agents avec les bons outils, et rien de plus

> 1 h 50 · domaine 2 · dépôt public · [corrigé](corrige/README.md)

Deux agents et un skill travaillent dans ce dépôt. Le **relecteur** a été écrit d'après l'exemple du cours : il ne peut rien chercher, et sa règle par chemin n'arrive jamais. Le **documentaliste** a pour consigne de n'écrire que dans `docs/` : rien ne l'y oblige. Le **skill**, lui, n'est jamais appelé. À la fin, vous saurez donner à un agent ce qu'il lui faut, et le prouver.

Terminal Formation : à la racine. Terminal Dépôt : dans `travail/agents-personnalises`.

```bash
make creer A=agents-personnalises
```

## Le banc d'essai

Comment savoir ce qu'un agent peut faire, sans abonnement ? Le banc lance le **vrai** Copilot CLI, avec un **faux** modèle. Ce modèle ne réfléchit pas : il demande des outils dans un ordre fixé, même ceux qu'un agent sage éviterait. On voit donc ce que vos réglages permettent.

*Terminal Dépôt* :

```
node banc/essais.mjs
```

Il faut Node.js 22 ; la première fois, npm télécharge Copilot CLI (220 Mo une fois installé). Le banc travaille dans une copie, avec des réglages vides : ni votre dépôt, ni votre Copilot ne changent.

Sans Node.js, GitHub le lance à chaque `git push` : `gh run watch`, puis le résumé du run (`gh run view --web`).

Chaque ligne dit ce qu'on attend et, entre crochets, ce qu'on observe. Gardez ce premier résultat sous les yeux.

**À la fin de chaque exercice, committez et poussez sur `main`** : le vérificateur regarde vos fichiers, puis le dernier résultat du banc sur GitHub.

## 1. Choisir les outils (guidé)

On choisit d'abord les outils sur le papier, à partir de la tâche. Remplissez `besoins.json` avec les noms de ce tableau.

| Nom | Permet de |
|---|---|
| `read` | lire un fichier |
| `search` | chercher un fichier ou un texte |
| `edit` | créer et modifier des fichiers |
| `execute` | lancer n'importe quelle commande |

| Agent | Sa tâche |
|---|---|
| `relecteur` | cherche des failles dans tout le code, et rend un avis écrit |
| `documentaliste` | lit le code, et met à jour les fichiers de `docs/` |
| `testeur` | lance `npm test`, et explique le premier échec |
| `traducteur` | traduit un texte collé dans la demande, et répond |

Une liste vide s'écrit `[]` : l'agent répond, sans aucun outil.

```bash
make verifier A=agents-personnalises E=1
```

**Question.** Le `testeur` n'a pas `edit`. Peut-il quand même modifier un fichier ?

## 2. Le relecteur qui ne cherche rien (panne à réparer)

Ouvrez `.github/agents/relecteur.agent.md`. C'est la forme du cours.

1. Que dit le banc de ses outils, et de `applyTo` ? Lequel des deux noms d'outils a disparu **sans un mot** ? (`read_file` est un outil propre à ce CLI : il existe, mais ce n'est pas celui que le banc, ni les autres produits, attendent.)
2. Corrigez `tools` avec les noms du tableau.
3. `applyTo` n'existe pas dans la fiche d'un agent. Il existe dans un fichier de **règles par chemin** : `.github/instructions/<nom>.instructions.md`. Créez-en un pour les fichiers `.js` de `src/`, à toute profondeur, et eux seuls. Déplacez-y la phrase du relecteur qui ne parle que de JavaScript.
4. Relancez le banc. La règle doit arriver quand l'agent lit `src/tickets.js`, et **pas** quand il lit `docs/accueil.md`.

<details><summary>Indice 1 : la forme du fichier de règles</summary>

Un en-tête entre deux lignes `---`, puis le texte :

```
---
applyTo: "…"
---

La règle.
```

[La documentation](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions).
</details>
<details><summary>Indice 2 : le motif</summary>

`*` s'arrête à un dossier, `**` les traverse. Tous les `.js` de `src/`, à toute profondeur : `src/**/*.js`.
</details>

**Question.** `applyTo: "src/**"` empêche-t-il l'agent de lire ou de modifier `infra/` ?

## 3. Des mots, puis des limites (panne à réparer)

Le documentaliste a une consigne claire, en majuscules. Le banc montre pourtant qu'il écrit dans `src/` et lance une commande. Posez trois barrières, de la plus proche de l'agent à la plus éloignée.

1. **Les outils.** Sa fiche n'a pas de `tools` : il reçoit donc **tout**. Donnez-lui votre liste de l'exercice 1.
2. **Le lancement.** `edit` lui ouvre tous les fichiers. Dans `scripts/documentaliste.sh`, remplacez `--allow-all-tools` par une permission d'écrire dans `docs/` seulement. Gardez `"$@"`.
3. **Le contrôle après coup.** `scripts/controler-diff.sh` doit échouer dès qu'un fichier hors de `docs/` a changé. **Committez d'abord votre travail** : sinon, ce sont vos propres modifications qu'il refuse. Puis trouvez ses deux défauts en créant un fichier dans `src/`, ensuite dans un dossier `docs-prives/`, et en lançant `./scripts/controler-diff.sh` à chaque fois. Supprimez ces fichiers.

   Votre version doit aussi accepter `docs/été 2026.md`, et refuser un fichier déplacé de `src/` vers `docs/`.

```
make verifier A=agents-personnalises E=3     # terminal Formation
```

<details><summary>Indice 1 : la permission</summary>

L'aide du CLI dit : `write(chemin)` accepte un motif, et « `write(reports/**)` matches every file under a reports directory ». Entourez la valeur d'apostrophes, sinon le shell lit les parenthèses. Pour lire cette aide : `npx --yes --package=@github/copilot@1.0.128 -c 'copilot help permissions'`.
</details>
<details><summary>Indice 2 : le fichier invisible</summary>

`git diff` ne montre que les fichiers que git suit déjà, et pas encore indexés. Un fichier **nouveau** n'y est pas. `git status --porcelain --untracked-files=all` montre tout.
</details>
<details><summary>Indice 3 : accents, espaces, déplacements</summary>

Avec `-z`, git n'ajoute pas de guillemets autour des noms, et sépare les lignes par un caractère nul : `while IFS= read -r -d '' ligne`. Avec `--no-renames`, un déplacement compte comme une suppression et un ajout.
</details>

**Question.** D'après l'aide du CLI, un chemin relatif correspond à n'importe quelle profondeur : `write(docs/**)` laisse donc écrire dans `src/docs/`. Laquelle de vos trois barrières l'arrête ?

## 4. La machine de l'agent (panne à réparer)

Dans le cloud, Copilot travaille sur une machine neuve. Le fichier `copilot-setup-steps.yml` la prépare avant qu'il commence. Celui du dépôt ne sert à rien.

```
gh workflow run copilot-setup-steps.yml
gh run view <numéro> --log-failed
```

1. Le run est rouge. Réparez l'ordre des étapes, et prenez la version de Node du projet (`.node-version`) :

   ```yaml
   - uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0
     with:
       node-version-file: .node-version
   ```

2. Même vert, Copilot l'ignorerait. Trouvez pourquoi dans [la documentation](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/customize-the-agent-environment).
3. Ses droits et sa durée sont trop larges. Corrigez-les, puis poussez sur `main` : le run part tout seul.

<details><summary>Indice</summary>

Copilot cherche **un** job, au nom imposé : le même que celui du fichier. Durée maximale : 59 minutes. Pour installer, lire le code suffit.
</details>

**Question.** Une étape de préparation échoue. Copilot s'arrête-t-il ?

## 5. Le skill que personne n'appelle (panne à réparer)

Un **agent** dit qui travaille, et avec quels outils. Un **skill** dit comment faire une tâche précise : c'est un dossier, avec un fichier `SKILL.md` et, au besoin, d'autres fichiers. Copilot ne lit d'abord que le nom et la description de chaque skill. Il ouvre le reste le jour où une tâche y correspond.

L'équipe a écrit `.github/skills/nouveautes.md`, pour que ses notes de version aient toujours la même forme. Personne ne l'a jamais vu servir.

1. Que dit le banc du skill `nouveautes` ? Rangez-le comme Copilot l'attend, avec son `modele.md` à côté de lui.
2. Relancez le banc : le skill manque toujours, et rien ne dit pourquoi. Demandez-le au CLI :

   ```
   npx --yes --package=@github/copilot@1.0.128 -c 'copilot skill list'
   ```

   Le numéro de ligne se compte sous le premier `---`.

3. Une fois le skill proposé, lisez sa description entre crochets, comme le modèle la lit : saurait-il **quand** s'en servir ? Récrivez-la.
4. `allowed-tools: shell` autorise d'avance toutes les commandes quand le skill sert. Relisez ses quatre étapes : que faut-il garder de cette ligne ?

<details><summary>Indice 1 : la place</summary>

Un dossier par skill, au nom du skill, et un nom de fichier imposé, en majuscules : `.github/skills/<nom>/SKILL.md`. [La documentation](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills).
</details>
<details><summary>Indice 2 : l'en-tête illisible</summary>

En YAML, deux-points suivis d'une espace annoncent une valeur. Une phrase française en contient souvent : entourez-la de guillemets doubles.
</details>
<details><summary>Indice 3 : la description</summary>

Deux phrases : ce que le skill produit, puis « À utiliser quand… », avec les mots qu'un collègue taperait.
</details>

**Question.** « Toute entrée est validée avant usage » : skill, ou règle par chemin ?

## Pour aller plus loin : partager avec toute l'organisation (lecture)

Vos agents servent à un seul dépôt. Pour les donner à toute une organisation, on les range dans un dépôt au nom imposé : **`.github-private`**. Il faut une organisation avec Copilot et, pour les réglages, une entreprise GitHub : lisez, ne lancez rien.

| Dans `.github-private` | Rôle |
|---|---|
| `agents/<nom>.agent.md` | L'agent est proposé à toute l'organisation, même à qui n'a pas accès à ce dépôt |
| `.github/agents/<nom>.agent.md` | L'agent ne sert que dans ce dépôt : c'est là qu'on le **teste** avant de le publier |
| `copilot/managed-settings.json` | Les réglages que l'**entreprise** impose : serveurs MCP, permissions, plugins |
| `copilot/team-mappings.json` et `copilot/teams/` | Les exceptions, équipe par équipe |

- **Le piège** : `agents/` publie, `.github/agents/` teste. Un seul dossier d'écart.
- **Agents** : un dépôt `.github` convient aussi. **Réglages** : l'entreprise choisit l'organisation dont le `.github-private` fait foi.
- **Protégez ce dépôt** : une PR relue pour chaque changement. Un agent modifié ici change chez tout le monde.
- **Une règle imposée ne vaut pas partout.** Quand vous assignez une issue à Copilot, il travaille sur GitHub Actions : les permissions et la liste des serveurs MCP de l'entreprise n'y sont pas lues.

Vous écrirez un `managed-settings.json` dans l'atelier [`mcp`](../mcp/README.md#4-la-liste-des-serveurs-permis-panne-à-réparer), posé sur une machine au lieu d'un dépôt.

Sources : [Custom agents in your organization](https://docs.github.com/en/copilot/how-tos/administer-copilot/manage-for-organization/prepare-for-custom-agents), [Testing and releasing custom agents](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/test-custom-agents), [Creating a .github-private repository](https://docs.github.com/en/copilot/how-tos/administer-copilot/manage-for-enterprise/manage-agents/create-github-private-repo), [Overriding settings for enterprise teams](https://docs.github.com/en/copilot/how-tos/administer-copilot/manage-for-enterprise/use-managed-settings/override-settings-for-teams), [Enterprise managed settings](https://docs.github.com/en/copilot/reference/enterprise-administrators/enterprise-managed-settings).

## Vérifier

Committez et poussez sur `main`, attendez la fin des runs, puis :

```bash
make verifier A=agents-personnalises
make fait A=agents-personnalises
```

## À retenir

- Les outils viennent de la **tâche**. Sans `tools`, un agent reçoit tout.
- Un nom d'outil inconnu est ignoré **sans erreur** : on regarde ce que l'agent reçoit vraiment.
- `applyTo` choisit **quand une règle est lue**. Il ne protège aucun fichier.
- Une consigne oriente, un outil absent empêche, un contrôle après coup prouve.
- `execute` vaut tous les autres outils réunis.
- Un skill se choisit sur sa **description** : elle dit ce qu'il fait, et quand s'en servir.

**Et à l'examen.** Attendez-vous à la forme du cours : `applyTo` et `tools` dans `.github/agents/security-reviewer.agent.md`, avec `read_file` et `search_files`. Retenez l'intention : *`applyTo` limits focus, `tools` defines the actions*. La branche et la PR, elles, ne dépendent jamais de la fiche de l'agent. Les skills, eux, ne figurent pas dans le guide d'étude : ils servent au travail.

**En dépôt privé**, rien ne change : les jobs comptent dans vos 2 000 minutes gratuites.
