#!/usr/bin/env bash
# Joue tout l'atelier sur GitHub. Usage, depuis la racine : bash ateliers/agents-personnalises/corrige/jouer.sh
set -euo pipefail
racine=$PWD; source "$racine/scripts/attendre.sh"
cd travail/agents-personnalises
attendre banc.yml # parti avec le premier push
gh workflow run copilot-setup-steps.yml; attendre copilot-setup-steps.yml
(cd "$racine" && make -s corrige A=agents-personnalises APPLIQUER=1)
git add -A && git commit -qm "Des outils choisis, des limites, une machine prête" && git push -q
attendre banc.yml; attendre copilot-setup-steps.yml
