#!/usr/bin/env bash
# Écrit pour cette formation. Prête ta machine à UN dépôt, dans des conteneurs jetables.
# Usage : runner.sh <compte/depot> [jobs en parallèle, 1 par défaut]      Arrêt : Ctrl-C
# Chaque conteneur fait un seul job, puis il est détruit et remplacé par un neuf.
# Le jeton de gh reste sur ta machine : le conteneur ne reçoit qu'une configuration à usage unique.
set -euo pipefail
depot=${1:?Usage : runner.sh <compte/depot> [jobs en parallèle]} nombre=${2:-1}
cd "$(dirname "$0")"

# Dépôt public : la PR d'un inconnu pourrait lancer son code ici. On exige ton approbation.
if [[ $(gh api "repos/$depot" --jq .visibility) == public ]]; then
  regle=$(gh api "repos/$depot/actions/permissions/fork-pr-contributor-approval" --jq .approval_policy)
  if [[ $regle != all_external_contributors ]]; then
    echo "Refus : $depot est public et des PR extérieures pourraient tourner sur ta machine." >&2
    echo "Règle d'abord Settings > Actions > General > Approval for running fork pull request" >&2
    echo "workflows from contributors > « Require approval for all external contributors »." >&2
    exit 1
  fi
fi

docker compose build --quiet runner
prefixe="local-$$"

nettoyer() {
  trap '' INT TERM
  trap - EXIT
  # D'abord les boucles : sinon elles recréent un runner pendant qu'on arrête l'ancien.
  kill $(jobs -p) 2> /dev/null || true
  for _ in 1 2 3; do # une création déjà partie peut encore aboutir : on repasse
    ids=$(docker ps -aq --filter "name=^$prefixe-") || true
    [[ -z $ids ]] || { docker stop -t 10 $ids; docker rm -f $ids; } > /dev/null 2>&1 || true
    sleep 1
  done
  # Un runner qui n'a reçu aucun job resterait inscrit sur GitHub : on le retire.
  gh api --paginate "repos/$depot/actions/runners" \
    --jq ".runners[] | select(.name | startswith(\"$prefixe-\")) | .id" |
    while read -r id; do gh api -X DELETE "repos/$depot/actions/runners/$id" || true; done
  echo "Runners arrêtés et retirés de $depot."
}
trap nettoyer EXIT
trap 'exit 130' INT TERM

travailler() {
  trap - EXIT INT TERM
  local n=0 nom
  while true; do
    n=$((n + 1)); nom="$prefixe-$1-$n"
    ACTIONS_RUNNER_INPUT_JITCONFIG=$(gh api -X POST "repos/$depot/actions/runners/generate-jitconfig" \
      -f name="$nom" -F runner_group_id=1 -f 'labels[]=local' --jq .encoded_jit_config) || { sleep 10; continue; }
    export ACTIONS_RUNNER_INPUT_JITCONFIG
    docker compose run --rm --no-deps -T --name "$nom" runner < /dev/null || sleep 5
  done
}
for i in $(seq "$nombre"); do travailler "$i" & done
echo "$nombre runner(s) « local » pour $depot. Ctrl-C pour arrêter."
wait
