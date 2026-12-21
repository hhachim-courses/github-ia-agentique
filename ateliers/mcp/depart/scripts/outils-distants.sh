#!/usr/bin/env bash
# Les outils que le serveur MCP distant de GitHub propose, selon les en-têtes qu'on lui envoie.
# Usage : ./scripts/outils-distants.sh ['Nom: valeur' …]      Votre jeton gh part vers GitHub, et nulle part ailleurs.
set -euo pipefail
entetes=()
for e in "$@"; do entetes+=(-H "$e"); done
jeton=$(gh auth token)
curl -sS --fail-with-body -X POST https://api.githubcopilot.com/mcp/ \
  -H @- -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' ${entetes[@]+"${entetes[@]}"} \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}' <<< "Authorization: Bearer $jeton" |
  sed -n 's/^data: //p' | jq -r '.error.message // ([.result.tools[].name] | "\(length) outils :", (sort | .[] | "  " + .))'
