#!/usr/bin/env bash
# Joue tout l'atelier sur GitHub. Usage, depuis la racine : bash ateliers/agent-dans-la-ci/corrige/jouer.sh
set -euo pipefail
racine=$PWD; source "$racine/scripts/attendre.sh"
corrige=$racine/ateliers/agent-dans-la-ci/corrige/fichiers
cd travail/agent-dans-la-ci
pousser() { git add -A && git commit -qm "$1" && git push -q; }

# 1 et 2 : le contrôle d'abord, seul : le run est rouge. Puis le reste.
cp "$corrige/.github/workflows/agent-task.yml" .github/workflows/
cp "$corrige/scripts/controler-rapport.sh" scripts/
sed -i.bak 's/ Termine par VERDICT: RAS ou VERDICT: A-EXAMINER\.//' .github/workflows/agent-task.yml && rm .github/workflows/*.bak
pousser "Contrôler le rapport"
gh workflow run agent-task.yml; attendre agent-task.yml
cp "$corrige/.github/workflows/agent-task.yml" .github/workflows/
cp "$corrige/.github/agents/rapporteur.agent.md" .github/agents/
pousser "Donner les commits à l'agent"
gh workflow run agent-task.yml; attendre agent-task.yml

# 3 : le dégât, l'annulation, la réparation.
gh workflow run proposition.yml; attendre proposition.yml
git pull -q; git show --stat --format=%s; git revert --no-edit HEAD > /dev/null; git push -q
cp "$corrige/.github/workflows/proposition.yml" .github/workflows/; pousser "Séparer l'agent et la pull request"
gh workflow run proposition.yml; attendre proposition.yml

# 4 : seulement si le dépôt est un fork.
amont=$(gh api 'repos/{owner}/{repo}' --jq '.parent.owner.login // empty')
[[ -n $amont ]] || { echo "Pas un fork : l'exercice 4 ne se joue pas."; exit 0; }
openssl rand -hex 8 | gh secret set CLE_DEMO
ouvrir() { gh api -X POST 'repos/{owner}/{repo}/pulls' -f title="Afficher les durées" -f head="$amont:correctif-externe" -f base=main -F maintainer_can_modify=false --jq .number; }
pr=$(ouvrir)
attendre relecture.yml
(cd "$racine" && make -s corrige A=agent-dans-la-ci APPLIQUER=1)
pousser "Ne plus donner ses droits à un inconnu"
gh pr close "$pr"; pr=$(ouvrir); attendre relecture.yml # neuve : la fusion d'essai de l'ancienne peut dater d'avant la réparation
gh workflow run avis.yml -f pr="$pr"; attendre avis.yml
politique=$(gh api 'repos/{owner}/{repo}/actions/policies' --jq '.policies[0].id')
gh api -X DELETE "repos/{owner}/{repo}/actions/policies/$politique"
gh secret delete CLE_DEMO
