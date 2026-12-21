#!/usr/bin/env bash
# Appelé par Copilot avant chaque outil. Reçoit l'appel en JSON sur son entrée, répond en JSON sur sa sortie :
#   {"permissionDecision": "deny", "permissionDecisionReason": "…"}   pour refuser
#   rien du tout                                                     pour laisser le réglage normal décider
set -euo pipefail

appel=$(cat)
outil=$(jq -r .toolName <<< "$appel")
commande=$(jq -r '.toolArgs | (if type == "string" then (fromjson? // {}) else . end) | .command // ""' <<< "$appel")

# À écrire : refuser sudo, rm -rf, et tout téléchargement envoyé à un shell.
