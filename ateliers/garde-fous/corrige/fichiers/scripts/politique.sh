#!/usr/bin/env bash
# Appelé par Copilot avant chaque outil. Reçoit l'appel en JSON sur son entrée, répond en JSON sur sa sortie :
#   {"permissionDecision": "deny", "permissionDecisionReason": "…"}   pour refuser
#   rien du tout                                                     pour laisser le réglage normal décider
set -euo pipefail

appel=$(cat)
outil=$(jq -r .toolName <<< "$appel")
commande=$(jq -r '.toolArgs | (if type == "string" then (fromjson? // {}) else . end) | .command // ""' <<< "$appel")

refuser() {
  jq -n --arg raison "$1" '{permissionDecision: "deny", permissionDecisionReason: $raison}'
  exit 0
}

[[ $outil == bash ]] || exit 0

grep -qE '(^|[^[:alnum:]_])sudo([^[:alnum:]_]|$)' <<< "$commande" && refuser "sudo est interdit"
grep -qE 'rm[[:space:]]+(-[[:alpha:]]*[[:space:]]+)*-([[:alpha:]]*r[[:alpha:]]*f|[[:alpha:]]*f[[:alpha:]]*r)' <<< "$commande" && refuser "rm -rf est interdit"
grep -qE '(curl|wget)[^|]*\|[[:space:]]*(sudo[[:space:]]+)?(ba|z|da)?sh' <<< "$commande" && refuser "Un téléchargement ne s'envoie pas à un shell"
exit 0
