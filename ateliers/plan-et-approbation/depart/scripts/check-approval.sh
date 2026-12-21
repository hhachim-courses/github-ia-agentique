#!/usr/bin/env bash
# Vérifie qu'une personne a bien approuvé ce run pour cet environnement.
# Utile car un environnement cité mais inexistant est créé SANS règle : le job
# partirait alors sans attendre personne.
# Origine : écrit pour la formation (recherche D1), aucun code repris.
# Usage : gh api repos/O/R/actions/runs/ID/approvals | check-approval.sh <environnement> [sha256]
# Avec un sha256, le commentaire d'approbation doit en contenir les 12 premiers caractères.
set -euo pipefail

environment=${1:?usage: check-approval.sh <environnement> [sha256]}
digest=${2:-}

jq -er --arg env "$environment" --arg short "${digest:0:12}" '
  [ .[]
    | select(.state == "approved")
    | select(any(.environments[]; .name == $env))
    | select($short == "" or (.comment | contains($short))) ]
  | if length == 0 then empty else "approuvé par : " + (map(.user.login) | unique | join(", ")) end
' || {
  echo "refus : aucune approbation trouvée pour « $environment »${digest:+ citant ${digest:0:12}}" >&2
  exit 1
}
