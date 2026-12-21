#!/usr/bin/env bash
# Joue tout l'atelier sur GitHub, comme un élève qui aurait tout juste. Sert à l'essai de la formation.
# Usage, depuis la racine : bash ateliers/actions-socle/corrige/jouer.sh     (après make creer)
set -euo pipefail
racine=$PWD; source "$racine/scripts/attendre.sh"
cd travail/actions-socle
gh workflow run contextes.yml; attendre contextes.yml
git switch -q -c ma-ci
(cd "$racine" && make -s corrige A=actions-socle APPLIQUER=1)
sed -i.bak 's/"Nouveau", priorite/"Cassé exprès", priorite/' test/tickets.test.js && rm test/tickets.test.js.bak
git add -A && git commit -qm "CI : preuves, bilan et porte (test cassé exprès)" && git push -qu origin ma-ci
gh pr create --title "Fiabiliser la CI" --body "Atelier actions-socle"; attendre ci.yml
git checkout -q HEAD~1 -- test/tickets.test.js && git commit -qm "Répare le test" && git push -q; attendre ci.yml
gh workflow run contextes.yml --ref ma-ci; attendre contextes.yml
gh api -X POST 'repos/{owner}/{repo}/rulesets' --input rulesets/ci-requise.json --jq .name || echo "(ruleset refusé : dépôt privé gratuit)"
agent=$(gh pr list --head agent/tri-des-tickets --json number --jq '.[0].number')
echo "PR de l'agent avant : $(gh pr view "$agent" --json mergeStateStatus --jq .mergeStateStatus)"
gh pr merge ma-ci --squash
gh pr update-branch "$agent"; attendre ci.yml
echo "PR de l'agent après : $(gh pr view "$agent" --json mergeStateStatus --jq .mergeStateStatus)"
git switch -q main && git pull -q
