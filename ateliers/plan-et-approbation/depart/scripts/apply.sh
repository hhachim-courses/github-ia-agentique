#!/usr/bin/env bash
# Applique un plan validé. Exemple inoffensif : il n'écrit que dans un dossier
# cible neuf, n'appelle aucun service et n'exécute jamais le contenu du plan.
# Origine : écrit pour la formation (recherche D1), aucun code repris.
# Usage : apply.sh <plan.json> [dossier cible]   (défaut : dossier temporaire neuf)
set -euo pipefail

plan=${1:?usage: apply.sh <plan.json> [dossier cible]}
target=${2:-$(mktemp -d)}
mkdir -p "$target"

count=$(jq '.operations | length' "$plan")
for ((i = 0; i < count; i++)); do
  action=$(jq -r --argjson i "$i" '.operations[$i].action' "$plan")
  path=$(jq -r --argjson i "$i" '.operations[$i].path' "$plan")

  # Le schéma l'interdit déjà ; l'exécutant ne se fie pas à l'étape d'avant.
  case "/$path/" in
    */../* | */./* | *//*) echo "refus : chemin « $path »" >&2; exit 1 ;;
  esac

  # Liste fermée d'actions : pas de « run_command », donc pas d'exécution libre.
  case "$action" in
    write_file)
      mkdir -p "$(dirname "$target/$path")"
      jq -j --argjson i "$i" '.operations[$i].content' "$plan" > "$target/$path" ;;
    append_file)
      mkdir -p "$(dirname "$target/$path")"
      jq -j --argjson i "$i" '.operations[$i].content' "$plan" >> "$target/$path" ;;
    delete_file) rm -f -- "$target/$path" ;;
    *) echo "refus : action inconnue « $action »" >&2; exit 1 ;;
  esac
  printf 'fait : %s %s\n' "$action" "$path"
done
echo "$count opération(s) appliquée(s) dans $target"
