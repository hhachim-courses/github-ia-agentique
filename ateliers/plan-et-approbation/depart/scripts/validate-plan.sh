#!/usr/bin/env bash
# Valide un plan d'agent, puis affiche sur la sortie standard le risque EFFECTIF.
# Origine : écrit pour la formation (recherche D1), aucun code repris.
# Usage : validate-plan.sh <plan.json>
# Code 0 : plan valide, la sortie est exactement low, medium, high ou critical.
# Autre code : plan refusé, rien sur la sortie standard.
set -euo pipefail

plan=${1:?usage: validate-plan.sh <plan.json>}
here=$(cd "$(dirname "$0")" && pwd)
schema="$here/../schemas/plan.schema.json"

# 1. Un fichier ordinaire, de taille bornée (un artefact peut contenir n'importe quoi).
[[ -f "$plan" && ! -L "$plan" ]] || { echo "refus : $plan absent ou n'est pas un fichier ordinaire" >&2; exit 1; }
(( $(wc -c < "$plan") <= 262144 )) || { echo "refus : plan de plus de 256 Kio" >&2; exit 1; }

# 2. La forme : le schéma refuse un risque absent, inconnu ou mal écrit (« Low »).
#    CHECK_JSONSCHEMA permet de choisir la commande en local.
read -r -a checker <<< "${CHECK_JSONSCHEMA:-pipx run --spec check-jsonschema==0.40.0 check-jsonschema}"
"${checker[@]}" --schemafile "$schema" "$plan" >&2

# 3. Le fond : l'agent ne fixe pas seul son niveau d'autonomie. On recalcule un
#    plancher d'après les chemins touchés, et on garde le plus élevé des deux.
#    Comparaison en minuscules ; tout chemin commençant par un point (.github/…) est élevé.
jq -er '
  def rank: {"low":0,"medium":1,"high":2,"critical":3}[.];
  def floor_risk:
    (.path | ascii_downcase) as $p
    | if ($p | test("^(\\..*|infra|security|scripts|schemas)(/|$)")) then "high"
      elif .action == "delete_file" then "high"
      elif ($p | test("^docs/.+\\.md$")) then "low"
      else "medium" end;
  ([.risk] + [.operations[] | floor_risk]) | max_by(rank)
' "$plan"
