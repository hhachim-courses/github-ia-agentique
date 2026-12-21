#!/usr/bin/env bash
# Essaie quelques gestes avec le jeton GH_TOKEN et note le code HTTP de GitHub dans sonde.json.
# Usage : GH_TOKEN=… sonde.sh      (marche aussi sur votre machine, pour essayer un jeton)
set -euo pipefail
ici="__DEPOT__" contexte="__DEPOT_CONTEXTE__" public="actions/checkout"
echo '{}' > sonde.json

essai() { # essai <nom> <options de curl…>
  local nom=$1 code; shift
  code=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $GH_TOKEN" -H "Accept: application/vnd.github+json" "$@")
  jq --arg n "$nom" --argjson c "$code" '.[$n] = $c' sonde.json > sonde.tmp && mv sonde.tmp sonde.json
  printf '%-22s %s\n' "$nom" "$code"
}
api=https://api.github.com/repos
essai lire_ici           "$api/$ici/contents/README.md"
essai ouvrir_issue_ici   -X POST "$api/$ici/issues" -d "{\"title\":\"Issue de la sonde (${GITHUB_JOB:-local})\"}"
essai lire_contexte      "$api/$contexte/contents/contexte/regles.md"
essai ecrire_contexte    -X PUT "$api/$contexte/contents/sonde-$RANDOM.txt" -d '{"message":"sonde","content":"b2s="}'
essai lire_public        "$api/$public/contents/README.md"
