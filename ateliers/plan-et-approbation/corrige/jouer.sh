#!/usr/bin/env bash
# Joue tout l'atelier sur GitHub. Usage, depuis la racine : bash ateliers/plan-et-approbation/corrige/jouer.sh
set -euo pipefail
racine=$PWD; source "$racine/scripts/attendre.sh"
cd travail/plan-et-approbation
gh workflow run agent-plan-apply.yml -f example=low; attendre agent-plan-apply.yml
gh workflow run deploiement.yml -f version=1.1; sleep 25; gh workflow run deploiement.yml -f version=1.2; attendre deploiement.yml
(cd "$racine" && make -s corrige A=plan-et-approbation APPLIQUER=1)
git add -A && git commit -qm "Plan, approbation et déploiements en série" && git push -q
moi=$(gh api user --jq .id)
echo "{\"reviewers\":[{\"type\":\"User\",\"id\":$moi}]}" | gh api -X PUT 'repos/{owner}/{repo}/environments/approval-required' --input - --jq .name
gh workflow run agent-plan-apply.yml -f example=low; attendre agent-plan-apply.yml
for p in risk-missing risk-unknown risk-case; do gh workflow run agent-plan-apply.yml -f example=$p; attendre agent-plan-apply.yml; done
approuver() { # approuver <plan> <commentaire>
  gh workflow run agent-plan-apply.yml -f example="$1"; sleep 10
  local run env
  run=$(gh run list --workflow agent-plan-apply.yml -L 1 --json databaseId --jq '.[0].databaseId')
  until [[ $(gh run view "$run" --json status --jq .status) == waiting ]]; do sleep 5; done
  env=$(gh api "repos/{owner}/{repo}/actions/runs/$run/pending_deployments" --jq '.[0].environment.id')
  gh api -X POST "repos/{owner}/{repo}/actions/runs/$run/pending_deployments" -F "environment_ids[]=$env" -f state=approved -f comment="$2" > /dev/null
  attendre agent-plan-apply.yml
}
approuver high "$(shasum -a 256 plans/high.json | cut -c1-12)"
approuver understated ""
for n in 1.3 1.4 1.5; do gh workflow run deploiement.yml -f version=$n; sleep 4; done; attendre deploiement.yml
