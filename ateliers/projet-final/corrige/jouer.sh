#!/usr/bin/env bash
# Joue tout l'atelier sur GitHub. Usage, depuis la racine : bash ateliers/projet-final/corrige/jouer.sh
# Avec les vrais modèles (crédits !) : MOTEUR=copilot bash ateliers/projet-final/corrige/jouer.sh
set -euo pipefail
racine=$PWD; source "$racine/scripts/attendre.sh"
cd travail/projet-final
approuver() { # approuver <workflow> <commentaire> : attend que son dernier run demande un accord, et le donne
  local run="" env
  for _ in $(seq 120); do run=$(gh run list --workflow "$1" --status waiting -L 1 --json databaseId --jq '.[0].databaseId // empty'); [[ -n $run ]] && break; sleep 5; done
  [[ -n $run ]] || { echo "Aucun run de $1 n'attend d'accord." >&2; return 1; }
  env=$(gh api "repos/{owner}/{repo}/actions/runs/$run/pending_deployments" --jq '.[0].environment.id')
  gh api -X POST "repos/{owner}/{repo}/actions/runs/$run/pending_deployments" -F "environment_ids[]=$env" -f state=approved -f comment="$2" > /dev/null
  attendre "$1"
}
gh workflow run agents.yml -f issue=1; attendre agents.yml # rouge : modèles retirés

(cd "$racine" && make -s corrige A=projet-final APPLIQUER=1)
git add -A && git commit -qm "Modèles réglables, droits séparés, production gardée" && git push -q
gh api user --jq '{reviewers: [{type: "User", id: .id}]}' | gh api -X PUT 'repos/{owner}/{repo}/environments/plan-approuve' --input - --jq .name
gh api user --jq '{reviewers: [{type: "User", id: .id}], deployment_branch_policy: {protected_branches: false, custom_branch_policies: true}}' \
  | gh api -X PUT 'repos/{owner}/{repo}/environments/production' --input - --jq .name
gh api -X POST 'repos/{owner}/{repo}/environments/production/deployment-branch-policies' -f name=main --jq .name
openssl rand -hex 32 | gh secret set CLE_DEPLOIEMENT --env production
[[ ${MOTEUR:-} != copilot ]] || gh variable set MOTEUR --body copilot

gh workflow run agents.yml -f issue=1; approuver agents.yml "Plan lu"
gh api -X POST 'repos/{owner}/{repo}/rulesets' --input rulesets/main.json --jq .name
read -r pr branche < <(gh pr list --json number,headRefName --jq '.[0] | "\(.number) \(.headRefName)"')
for flux in ci.yml avis.yml; do
  run=""; until [[ -n $run ]]; do sleep 3; run=$(gh run list --workflow $flux --branch "$branche" --status action_required --json databaseId --jq '.[0].databaseId // empty'); done
  gh api -X POST "repos/{owner}/{repo}/actions/runs/$run/approve" > /dev/null
done
attendre ci.yml; attendre avis.yml
gh pr merge "$pr" --squash && { echo "La fusion sans approbation aurait dû être refusée" >&2; exit 1; }
gh pr review "$pr" --approve
gh pr merge "$pr" --squash
approuver production.yml "Livraison acceptée"

gh variable set MODELE_TRIEUR --body claude-sonnet-4.5
gh workflow run agents.yml -f issue=2; attendre agents.yml
gh variable set MODELE_TRIEUR --body claude-sonnet-5.5
gh workflow run agents.yml -f issue=2; attendre agents.yml
