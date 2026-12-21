# shellcheck shell=bash
# attendre <workflow.yml> : attend la fin du run le plus récent de ce workflow, après lui avoir laissé le temps d'apparaître.
attendre() {
  sleep 8
  local id
  for _ in $(seq 120); do
    id=$(gh run list --workflow "$1" -L 1 --json databaseId,status --jq '.[] | select(.status == "completed") | .databaseId')
    if [[ -n $id ]]; then
      gh run view "$id" --json workflowName,event,conclusion,headBranch --jq '"run \(.workflowName) (\(.event), \(.headBranch)) : \(.conclusion)"'
      # Un run rouge peut venir d'un refus de Copilot (organisation sans Copilot) : le dire en clair.
      [[ $(gh run view "$id" --json conclusion --jq .conclusion) != failure ]] ||
        "${racine:-.}/.venv/bin/python" "${racine:-.}/scripts/copilot_refus.py" log "$(gh repo view --json nameWithOwner --jq .nameWithOwner)" "$id" || true
      return 0
    fi
    sleep 5
  done
  echo "Le run de $1 ne finit pas." >&2; return 1
}
