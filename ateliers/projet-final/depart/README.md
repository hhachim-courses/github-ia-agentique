# mini-tickets, et ses quatre agents

Dépôt d'exercice de la formation « GitHub et IA agentique », atelier `projet-final`.

| Où | Quoi |
|---|---|
| `.github/agents/` | Quatre rôles : `trieur`, `planificateur`, `codeur`, `relecteur` |
| `.github/workflows/agents.yml` | De l'issue à la pull request |
| `.github/workflows/avis.yml` | L'avis du relecteur sur chaque pull request |
| `.github/workflows/ci.yml` | Les contrôles `tests` et `plan-respecte` |
| `.github/workflows/production.yml` | Le déploiement, factice |
| `scripts/agent.sh` | Le seul endroit qui lance Copilot CLI |
| `simulation/` | Un faux modèle, pour tout jouer sans abonnement ni crédit |
