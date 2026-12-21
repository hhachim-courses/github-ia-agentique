#!/usr/bin/env bash
# Refuse un plan dont l'empreinte n'est pas celle qui a été validée et montrée.
# Origine : écrit pour la formation (recherche D1), aucun code repris.
# Usage : verify-digest.sh <plan.json> <sha256 attendu>
set -euo pipefail

plan=${1:?usage: verify-digest.sh <plan.json> <sha256>}
expected=${2:-}

# Une empreinte vide (sortie de job absente) doit échouer, jamais passer.
[[ "$expected" =~ ^[0-9a-f]{64}$ ]] || { echo "refus : empreinte attendue absente ou mal formée" >&2; exit 1; }
actual=$(shasum -a 256 "$plan" | cut -d' ' -f1)
[[ "$actual" == "$expected" ]] || {
  echo "refus : le plan n'est pas celui qui a été approuvé" >&2
  echo "  attendue : $expected" >&2
  echo "  calculée : $actual" >&2
  exit 1
}
echo "empreinte vérifiée : $actual"
