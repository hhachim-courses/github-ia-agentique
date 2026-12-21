#!/usr/bin/env bash
# À lancer après l'agent : échoue s'il a touché autre chose que docs/.
set -euo pipefail
if git diff --name-only | grep -v '^docs'; then
  echo "Refusé : l'agent est sorti de docs/."
  exit 1
fi
echo "Rien hors de docs/."
