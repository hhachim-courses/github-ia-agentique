#!/usr/bin/env bash
# Refuse un rapport qui ne prouve pas que l'agent a fini son travail. Usage : controler-rapport.sh <rapport>
set -euo pipefail
rapport=${1:?rapport}

derniere=$(awk 'NF { ligne = $0 } END { print ligne }' "$rapport")
case $derniere in
  "VERDICT: RAS" | "VERDICT: A-EXAMINER") echo "Rapport complet. $derniere" ;;
  *)
    echo "::error::Rapport sans verdict : l'agent n'a pas fini, ou n'a rien fait"
    exit 1
    ;;
esac
