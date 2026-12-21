#!/usr/bin/env bash
# Propose le changement d'un agent dans une pull request, sans IA. Usage : ouvrir-pr.sh <changement.patch>
# Il lui faut GH_TOKEN, et un dépôt propre. La branche de départ du run est aussi celle que la PR vise.
set -euo pipefail
patch=${1:?patch}
[[ -s $patch ]] || { echo "::error::L'agent n'a rien changé"; exit 1; }

git apply --cached "$patch" # dans l'index seulement : un patch ne remplace pas un script avant qu'il soit lancé
hors=$(git diff --cached --name-only --no-renames | grep -v '^docs/' || true)
[[ -z $hors ]] || { echo "::error::Hors de docs/ : $(tr '\n' ' ' <<< "$hors")"; exit 1; }

branche="agent/docs-${GITHUB_RUN_ID:?}-${GITHUB_RUN_ATTEMPT:-1}"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git switch -q -c "$branche"
git commit -q -m "Documentation proposée par un agent"
git push -q origin "$branche"
gh pr create --repo "$GITHUB_REPOSITORY" --base "$GITHUB_REF_NAME" --head "$branche" \
  --title "Documentation proposée par un agent" --body "Écrite par un agent, à relire. Run : $GITHUB_RUN_ID"
