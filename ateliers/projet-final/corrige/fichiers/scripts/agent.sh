#!/usr/bin/env bash
# Lance un agent, avec le modèle de son rôle.
# Usage : agent.sh <rôle> <fichier de la demande> <fichier de la réponse>
#
#   MODELE   le modèle, s'il n'est pas vide : la variable de dépôt MODELE_<RÔLE>. Sinon, .github/modeles.json.
#   MOTEUR   « copilot » : les vrais modèles, avec des crédits. Sinon, un faux modèle : voir simulation/.
set -euo pipefail

role=${1:?rôle} demande=${2:?demande} reponse=${3:?réponse}
config=.github/modeles.json

modele=${MODELE:-$(jq -r --arg r "$role" '.[$r].modele // empty' "$config")}
credits=$(jq -r --arg r "$role" '.[$r].credits // empty' "$config")

# Copilot CLI ne dit rien d'un nom vide : il prend un autre modèle. On s'arrête avant.
[[ -n $modele ]] || { echo "::error::Aucun modèle pour « $role » : $config ou la variable MODELE_$(tr '[:lower:]' '[:upper:]' <<< "$role")"; exit 1; }

# Ce que chaque rôle peut faire ne dépend pas de son modèle.
case $role in
  trieur | planificateur | relecteur) permissions=() ;;
  codeur) permissions=(--allow-tool='write(src/**), write(test/**)') ;;
  *) echo "::error::Rôle inconnu : $role"; exit 1 ;;
esac

command -v copilot > /dev/null || npm install --silent --global @github/copilot@1.0.128
moteur=()
[[ ${MOTEUR:-simule} == copilot ]] || moteur=(node simulation/modele.mjs "$role")

echo "$role : $modele (moteur : ${MOTEUR:-simule})" | tee -a "${GITHUB_STEP_SUMMARY:-/dev/null}"
${moteur[@]+"${moteur[@]}"} copilot -p "$(cat "$demande")" --agent "$role" --model "$modele" \
  ${permissions[@]+"${permissions[@]}"} ${credits:+--max-ai-credits "$credits"} \
  --trust-folder --disable-builtin-mcps --no-ask-user --no-auto-update \
  --silent --usage-output-file "${RUNNER_TEMP:-/tmp}/usage-$role.json" > "$reponse"
