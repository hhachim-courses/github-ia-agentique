#!/usr/bin/env bash
# Joue tout l'atelier sur GitHub. Usage, depuis la racine : bash ateliers/garde-fous/corrige/jouer.sh
set -euo pipefail
racine=$PWD; source "$racine/scripts/attendre.sh"
cd travail/garde-fous
agent() { # agent <zone> : ouvre une PR d'agent et autorise ses contrôles ; son numéro est dans $numero
  gh workflow run agent-simule.yml -f zone="$1" > /dev/null; attendre agent-simule.yml
  read -r numero branche < <(gh pr list --json number,headRefName --jq "[.[] | select(.headRefName | startswith(\"agent/$1-\"))][0] | \"\(.number) \(.headRefName)\"")
  local run=""
  until [[ -n $run ]]; do sleep 3; run=$(gh run list --branch "$branche" --status action_required --json databaseId --jq '.[0].databaseId // empty'); done
  gh api -X POST "repos/{owner}/{repo}/actions/runs/$run/approve" > /dev/null
  until [[ $(gh run view "$run" --json status --jq .status) == completed ]]; do sleep 3; done
}
controles() { echo "--- $1"; gh pr checks "$numero" --json name,state,event --jq '.[] | "\(.name) (\(.event)) : \(.state)"' || true; }
relecteurs() { gh pr view "$numero" --json reviewRequests --jq '[.reviewRequests[].login] | if length == 0 then "personne" else join(", ") end'; }

agent infra; echo "Relecture demandée, CODEOWNERS du cours : $(relecteurs)"; controles "workflow du cours, avant approbation"
gh pr review "$numero" --approve; sleep 20; controles "workflow du cours, après approbation"

sed -i.bak 's/^    branches: \["main"\]/&\n  pull_request_review:\n    types: [submitted, dismissed]/' .github/workflows/agent-guardrails.yml && rm .github/workflows/*.bak
git commit -qam "Écoute aussi les revues" && git push -q
agent infra; gh pr review "$numero" --approve; attendre agent-guardrails.yml; controles "avec pull_request_review en plus"

(cd "$racine" && make -s corrige A=garde-fous APPLIQUER=1)
./scripts/essayer-hook.sh
git add -A && git commit -qm "Répare les trois garde-fous" && git push -q
agent docs; echo "Relecture demandée sur docs : $(relecteurs)"
agent infra; echo "Relecture demandée sur infra : $(relecteurs)"
verdict() { gh api "repos/{owner}/{repo}/commits/$(gh pr view "$numero" --json headRefOid --jq .headRefOid)/status" --jq '[.statuses[] | select(.context == "human-approval") | .state] | first // "absent"'; }
gh pr review "$numero" --approve; attendre agent-guardrails.yml; controles "corrigé, après approbation"
gh pr checkout "$numero" > /dev/null 2>&1; echo "REPLICAS=400" > infra/app.env.example; git commit -qam "Après l'accord"; git push -q; git switch -q main
attendre agent-guardrails.yml; echo "human-approval après un commit de plus : $(verdict)"
gh pr review "$numero" --approve; attendre agent-guardrails.yml; echo "human-approval après un nouvel accord : $(verdict)"
gh api -X POST 'repos/{owner}/{repo}/rulesets' --input rulesets/human-approval.json --jq .name || echo "(ruleset refusé : dépôt privé gratuit)"
sleep 5; gh pr list --json number,title,mergeStateStatus --jq '.[] | "PR \(.number) \(.title) : \(.mergeStateStatus)"'
git commit -q --allow-empty -m "Essai"; git push 2>&1 | grep -oE 'GH013.*|Required status check.*' || true; git reset -q --hard origin/main
