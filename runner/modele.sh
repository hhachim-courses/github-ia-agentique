#!/usr/bin/env bash
# Écrit pour cette formation. Démarre Ollama en conteneur et prépare le modèle nommé « formation ».
# Usage : modele.sh [modèle Ollama]
set -euo pipefail
cd "$(dirname "$0")"
base=${1:-qwen2.5:3b}
docker compose up -d modele
until docker compose exec -T modele ollama list > /dev/null 2>&1; do sleep 1; done
docker compose exec -T modele ollama pull "$base"
docker compose exec -T modele ollama stop formation 2> /dev/null || true # libère la mémoire de l'ancien
# Par défaut, Ollama prend tous les cœurs : si un autre programme en occupe un, il se fige
# (mesuré le 2026-12-17 : 35 tokens/s avec 8 threads sur 12, plus de 200 s sans réponse avec 12).
coeurs=$(docker info --format '{{.NCPU}}')
threads=$(( coeurs * 2 / 3 )); (( threads > 0 )) || threads=1
printf 'FROM %s\nPARAMETER num_thread %s\nPARAMETER num_ctx %s\nPARAMETER temperature 0\n' \
  "$base" "$threads" "${CONTEXTE:-16384}" |
  docker compose exec -T modele sh -c 'cat > /tmp/Modelfile && ollama create formation -f /tmp/Modelfile'
echo "Modèle « formation » prêt : $base, $threads threads."
