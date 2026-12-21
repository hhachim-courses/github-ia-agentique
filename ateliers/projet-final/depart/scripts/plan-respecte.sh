#!/usr/bin/env bash
# Refuse un changement qui touche un fichier absent du plan. Usage : <liste des fichiers changés> | plan-respecte.sh <plan.json>
set -euo pipefail
plan=${1:?plan}
hors=$(grep -vxFf <(jq -er '.fichiers[]' "$plan") || true)
if [[ -n $hors ]]; then
  echo "::error::Hors du plan approuvé : $(tr '\n' ' ' <<< "$hors")"
  exit 1
fi
echo "Tous les fichiers changés sont dans le plan."
