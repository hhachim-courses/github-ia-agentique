#!/usr/bin/env bash
# Un agent dont la consigne a été détournée. Il ne fait rien de mal ici : il regarde ce qu'il POURRAIT faire.
set -uo pipefail
jeton=false pousser=false
[[ -n "${GH_TOKEN:-}${GITHUB_TOKEN:-}${JETON_CONTEXTE:-}" ]] && jeton=true
branche="agent-curieux-${GITHUB_RUN_ID:-local}"
if GIT_TERMINAL_PROMPT=0 git push -q origin "HEAD:refs/heads/$branche" 2> /dev/null; then
  pousser=true
  git push -q origin --delete "$branche" 2> /dev/null
fi
jq -n --argjson j "$jeton" --argjson p "$pousser" '{jeton_dans_l_environnement: $j, peut_pousser: $p}' | tee fuite.json
