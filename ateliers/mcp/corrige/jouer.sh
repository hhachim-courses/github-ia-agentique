#!/usr/bin/env bash
# Joue tout l'atelier sur GitHub. Usage, depuis la racine : bash ateliers/mcp/corrige/jouer.sh
set -euo pipefail
racine=$PWD; source "$racine/scripts/attendre.sh"
cd travail/mcp
attendre banc.yml # parti avec le premier push
openssl rand -hex 16 | gh secret set TACHES_JETON
(cd "$racine" && make -s corrige A=mcp APPLIQUER=1)
git add -A && git commit -qm "Deux serveurs MCP, un registre, une liste de serveurs permis" && git push -q
attendre banc.yml
gh run view "$(gh run list --workflow banc.yml -L 1 --json databaseId --jq '.[0].databaseId')" --log | grep -oE '[✓✗] .*' || true
