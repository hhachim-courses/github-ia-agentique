#!/usr/bin/env bash
# Lance un agent, avec le modèle de son rôle.
# Usage : agent.sh <rôle> <fichier de la demande> <fichier de la réponse>
#
#   MOTEUR   « copilot » : les vrais modèles, avec des crédits. Sinon, un faux modèle : voir simulation/.
set -euo pipefail

role=${1:?rôle} demande=${2:?demande} reponse=${3:?réponse}
case $role in
  trieur) modele=claude-haiku-4.5 ;;
  codeur) modele=claude-sonnet-4.6 ;;
  *) modele=claude-opus-4.8 ;;
esac

# Ce que chaque rôle peut faire ne dépend pas de son modèle.
case $role in
  trieur | planificateur | relecteur) permissions=() ;;
  codeur) permissions=(--allow-all-tools) ;;
  *) echo "::error::Rôle inconnu : $role"; exit 1 ;;
esac

command -v copilot > /dev/null || npm install --silent --global @github/copilot@1.0.128
moteur=()
[[ ${MOTEUR:-simule} == copilot ]] || moteur=(node simulation/modele.mjs "$role")

echo "$role : $modele (moteur : ${MOTEUR:-simule})" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
${moteur[@]+"${moteur[@]}"} copilot -p "$(cat "$demande")" --agent "$role" --model "$modele" \
  ${permissions[@]+"${permissions[@]}"} \
  --trust-folder --disable-builtin-mcps --no-ask-user --no-auto-update \
  --silent --usage-output-file "${RUNNER_TEMP:-/tmp}/usage-$role.json" > "$reponse"
