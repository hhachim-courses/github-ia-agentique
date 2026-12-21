#!/usr/bin/env bash
# Déploiement factice, en trois temps. Interrompu au milieu, il laisse la production à moitié à jour.
set -euo pipefail
for etape in "1/3 base de données" "2/3 serveurs" "3/3 trafic"; do
  echo "$etape…"; sleep "${PAUSE:-15}"
done
echo "Version $1 en production."
