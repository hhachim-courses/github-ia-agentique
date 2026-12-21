#!/usr/bin/env bash
# Ouvre la pull request d'un agent, sans IA. Usage : ouvrir-pr.sh <numéro de l'issue> <plan.json> <changement.patch>
# Il lui faut GH_TOKEN, et un dépôt propre. Le plan entre dans la PR : le contrôle « plan-respecte » le relit.
set -euo pipefail
issue=${1:?issue} plan=${2:?plan} patch=${3:?patch}
[[ $issue =~ ^[0-9]+$ ]] || { echo "::error::Numéro d'issue invalide"; exit 1; }
[[ -s $patch ]] || { echo "::error::L'agent n'a rien changé"; exit 1; }

git apply --cached "$patch" # dans l'index seulement : un patch ne peut pas remplacer le script lancé juste après
git diff --cached --name-only --no-renames | ./scripts/plan-respecte.sh "$plan"

mkdir -p plans && cp "$plan" "plans/issue-$issue.json" && git add plans
branche="agent/issue-$issue-${GITHUB_RUN_ID:-0}-${GITHUB_RUN_ATTEMPT:-1}"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git switch -q -c "$branche"
git commit -q -m "Issue $issue : changement proposé par un agent"
git push -q origin "$branche"
{
  echo "Closes #$issue"
  echo
  echo "Écrite par un agent, d'après le plan approuvé \`plans/issue-$issue.json\` :"
  echo
  jq -a . "$plan" | sed 's/^/    /'
} > "${RUNNER_TEMP:-/tmp}/pr.md"
gh pr create --base main --head "$branche" --title "Issue $issue : changement proposé par un agent" --body-file "${RUNNER_TEMP:-/tmp}/pr.md"
