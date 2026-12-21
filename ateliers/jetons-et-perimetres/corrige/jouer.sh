#!/usr/bin/env bash
# Joue l'atelier sur GitHub, sauf la création du jeton : elle se fait à la main, dans le navigateur.
# Usage, depuis la racine : bash ateliers/jetons-et-perimetres/corrige/jouer.sh
set -euo pipefail
racine=$PWD; source "$racine/scripts/attendre.sh"
cd travail/jetons-et-perimetres
for w in sonde bilan lire-contexte agent-curieux; do gh workflow run $w.yml > /dev/null; attendre $w.yml; done
gh run view "$(gh run list --workflow sonde.yml -L 1 --json databaseId --jq '.[0].databaseId')" --log | grep -E "(lire|ouvrir)_[a-z_]+ +[0-9]{3}$" | cut -f1,3 | sed 's/20[^ ]* //'
(cd "$racine" && make -s corrige A=jetons-et-perimetres APPLIQUER=1)
git add -A && git commit -qm "Moindre privilège" && git push -q
for w in bilan agent-curieux; do gh workflow run $w.yml > /dev/null; attendre $w.yml; done
if gh secret list --env contexte | grep -q JETON_CONTEXTE; then gh workflow run lire-contexte.yml; attendre lire-contexte.yml
else echo "Reste à faire à la main : créer le jeton (exercice 3), puis gh secret set JETON_CONTEXTE --env contexte, puis gh workflow run lire-contexte.yml"; fi
