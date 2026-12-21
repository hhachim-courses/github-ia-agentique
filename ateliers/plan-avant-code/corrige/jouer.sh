#!/usr/bin/env bash
# Joue tout l'atelier sur GitHub. Usage, depuis la racine : bash ateliers/plan-avant-code/corrige/jouer.sh
set -euo pipefail
racine=$PWD; source "$racine/scripts/attendre.sh"
cd travail/plan-avant-code
controles() { gh pr checks "$1" --json name,state --jq '.[] | "  \(.name) : \(.state)"' || true; }
ratee=$(gh pr list --head agent/ameliorer-la-liste --json number --jq '.[0].number')
attendre plan-gate.yml; echo "La PR ratée, avec le contrôle du cours :"; controles "$ratee"

(cd "$racine" && make -s corrige A=plan-avant-code APPLIQUER=1)
git add -A && git commit -qm "Un contrat, un plan lu, un agent en deux temps" && git push -q
contrat=$(gh issue create --title "Filtre par priorité" --body-file contrats/filtre-par-priorite.md | grep -oE '[0-9]+$')
gh pr update-branch "$ratee"; attendre plan-gate.yml; echo "Sans plan :"; controles "$ratee"
node scripts/agent.mjs plan "$contrat" > /tmp/plan-ratee.md; gh api -X PATCH "repos/{owner}/{repo}/pulls/$ratee" -F body=@/tmp/plan-ratee.md --jq .html_url
attendre plan-gate.yml; echo "Avec un plan, mais hors du contrat :"; controles "$ratee"

gh issue edit "$contrat" --add-label agent; attendre agent.yml
gh issue view "$contrat" --json comments --jq '.comments[-1].body' | head -4
gh issue edit "$contrat" --add-label plan-approuve; attendre agent.yml
branche="agent/issue-$contrat"
for _ in 1 2; do # deux workflows à autoriser
  run=""; until [[ -n $run ]]; do sleep 3; run=$(gh run list --branch "$branche" --status action_required --json databaseId --jq '.[0].databaseId // empty'); done
  gh api -X POST "repos/{owner}/{repo}/actions/runs/$run/approve" > /dev/null
  until [[ $(gh run view "$run" --json status --jq .status) == completed ]]; do sleep 3; done
done
echo "La PR de l'agent :"; controles "$branche"
gh api -X POST 'repos/{owner}/{repo}/rulesets' --input rulesets/plan-requis.json --jq .name || echo "(ruleset refusé : dépôt privé gratuit)"
sleep 8; gh pr list --json number,title,mergeStateStatus --jq '.[] | "PR \(.number) \(.title) : \(.mergeStateStatus)"'
