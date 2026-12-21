#!/usr/bin/env bash
# Crée sur GitHub le dépôt que les élèves forkent. Une seule fois, par le formateur, dans une organisation.
# Usage, depuis la racine : bash ateliers/agent-dans-la-ci/amont/publier.sh <organisation>
set -euo pipefail
depot="${1:?organisation}/ia-agentique-amont"
ici=$PWD/ateliers/agent-dans-la-ci/amont
copie=$(mktemp -d); trap 'rm -rf "$copie"' EXIT
cp -R "$PWD/briques/application/." "$ici/README.md" "$copie"
cd "$copie"
git init -q -b main
git config user.name "$(gh api user --jq .login)"
git config user.email "$(gh api user --jq '"\(.id)+\(.login)@users.noreply.github.com"')"
git config credential.https://github.com.helper '!gh auth git-credential'
git add -A && git commit -qm "mini-tickets"
git switch -q -c correctif-externe
cp -R "$ici/branche/." .
git add -A && git commit -qm "Afficher les durées en heures et minutes"
gh repo create "$depot" --public --description "Dépôt d'amont, formation GitHub et IA agentique"
git remote add origin "https://github.com/$depot.git"
git push -q origin main correctif-externe
echo "Publié : https://github.com/$depot"
echo "Dernier geste : écrire amont = \"$depot\" dans ateliers/agent-dans-la-ci/github.toml"
