#!/usr/bin/env bash
# Refuse un rapport qui ne prouve pas que l'agent a fini son travail. Usage : controler-rapport.sh <rapport>
set -euo pipefail
rapport=${1:?rapport}

# À compléter (exercice 2) : la dernière ligne non vide doit être « VERDICT: RAS » ou « VERDICT: A-EXAMINER ».
echo "Rapport reçu : $(wc -c < "$rapport") octets."
