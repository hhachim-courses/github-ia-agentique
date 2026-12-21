---
# À LIRE, pas à lancer : un GitHub Agentic Workflow. Il irait dans .github/workflows/, puis « gh aw compile ».
# Il faut une offre Copilot payante, ou un autre moteur avec sa propre clé.
name: Revue quotidienne
on:
  workflow_dispatch:
  schedule: daily

permissions:
  contents: read
  issues: read
  pull-requests: read

engine: copilot
timeout-minutes: 10

tools:
  github:

safe-outputs:
  create-issue:
    title-prefix: "[repo-status] "
    labels: [report]
    max: 1
---

# Rapport quotidien

Écris un rapport court pour les mainteneurs : l'activité récente, les risques, la suite conseillée.
S'il ne s'est rien passé, dis-le en une phrase.
