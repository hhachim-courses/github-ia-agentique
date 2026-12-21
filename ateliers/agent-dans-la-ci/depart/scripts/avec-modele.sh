#!/usr/bin/env bash
# Lance la commande copilot qu'on lui donne, avec un faux modèle (aucun crédit) ou les vrais.
# Usage : ./scripts/avec-modele.sh copilot -p "…" --agent <profil> …
#
#   MOTEUR   « copilot » : les vrais modèles, avec des crédits. Sinon, un faux modèle : voir simulation/.
set -euo pipefail

[[ ${1:-} == copilot ]] || { echo "::error::Usage : avec-modele.sh copilot <options>"; exit 1; }
command -v copilot > /dev/null || npm install --silent --global @github/copilot@1.0.128

agent=""
for ((i = 1; i <= $#; i++)); do # « --agent nom » et « --agent=nom » se valent
  case ${!i} in
    --agent) j=$((i + 1)); agent=${!j:-} ;;
    --agent=*) agent=${!i#*=} ;;
  esac
done
[[ -n $agent ]] || { echo "::error::Il manque --agent <profil>"; exit 1; }

# Toujours les mêmes réglages de confort : la réponse seule, sans mise à jour ni serveur MCP intégré.
set -- "$@" --trust-folder --disable-builtin-mcps --no-auto-update --silent
[[ ${MOTEUR:-simule} != copilot ]] || exec "$@"

# « auto » est un choix fait par GitHub : hors ligne, le faux modèle prend sa place.
options=()
for x in "$@"; do
  case $x in auto) x=modele-simule ;; --model=auto) x=--model=modele-simule ;; esac
  options+=("$x")
done
exec node simulation/modele.mjs "$agent" "${options[@]}"
