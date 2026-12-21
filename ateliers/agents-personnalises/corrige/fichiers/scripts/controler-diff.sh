#!/usr/bin/env bash
# À lancer après l'agent : échoue s'il a touché autre chose que docs/.
# « git status » voit aussi les fichiers nouveaux et les fichiers indexés, que « git diff » ne montre pas.
set -euo pipefail
hors=0
while IFS= read -r -d '' ligne; do
  chemin=${ligne:3} # deux lettres d'état, une espace, puis le chemin
  if [[ $chemin != docs/* ]]; then
    echo "Hors de docs/ : $chemin"
    hors=1
  fi
done < <(git status --porcelain -z --untracked-files=all --no-renames)
if ((hors)); then
  echo "Refusé : l'agent est sorti de docs/."
  exit 1
fi
echo "Rien hors de docs/."
