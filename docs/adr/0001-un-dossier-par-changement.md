# 0001. Un dossier par changement, avec Spec Kit

- **Statut :** acceptée
- **Date :** 2026-12-28
- **Portée :** la convention que cette formation montre pour garder la trace d'un changement. Elle ne vient ni du cours Microsoft, ni de l'examen.

## Contexte

Pour l'issue 12, on veut retrouver vite le besoin, le plan, les preuves et les explications. Première idée : un dossier par type, avec le même numéro partout (`plans/12`, `tests-report/12`, `sessions/<machine>/<outil>/<session>`, `evidences/12`, `explanation/12`).

Avant d'inventer, nous avons cherché ce qui existe. Nous n'avons trouvé aucun standard qui réunisse tout cela, mais chaque partie a déjà une pratique connue :

- un dossier par changement : [Spec Kit](https://github.com/github/spec-kit) de GitHub, [OpenSpec](https://github.com/Fission-AI/OpenSpec), et les [KEP de Kubernetes](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md), dont le numéro est celui de l'issue ;
- les décisions : les [ADR](https://adr.github.io/) ;
- les explications : la partie *explanation* de [Diátaxis](https://diataxis.fr/explanation/), et le [postmortem](https://sre.google/sre-book/postmortem-culture/) pour un incident ;
- les fichiers de preuve : les artefacts de la CI, avec leur empreinte et leur date d'expiration.

## Décision

1. On adopte **Spec Kit** : un dossier `specs/<NNN>-<sujet>/` par changement.
2. `NNN` est le **numéro de l'issue**, sur trois chiffres au moins. On le donne à Spec Kit avec `SPECIFY_FEATURE_DIRECTORY`.
3. On ajoute trois choses, et on dit qu'elles sont de nous : `evidence.md`, `explanations/` et la section « Reprise » de `tasks.md`.
4. Les fichiers de preuve restent des artefacts. `evidence.md` garde le résultat, le commit testé, le lien, l'empreinte et la date d'expiration.
5. Une décision durable va dans un ADR, un choix propre au changement dans `research.md`.
6. L'**issue** porte la demande et la discussion. **`spec.md`** porte le besoin précis, et fait foi dès qu'il est fusionné. L'issue donne son lien.
7. La **progression** est dans `tasks.md` : les cases cochées, et « Reprise » pour une tâche arrêtée au milieu.

## Idées écartées

| Idée | Pourquoi non |
|---|---|
| Un dossier par type, le même numéro répété | Cinq dossiers à ouvrir pour une issue. Les pratiques connues groupent par changement |
| Les conversations d'agents dans le dépôt | Elles peuvent contenir des secrets. Entire, qui les masque, [prévient que ce n'est pas infaillible](https://github.com/entireio/cli) |
| Le nom de la machine dans un chemin | Information privée, inutile pour relire un changement |
| Un outil de suivi des sessions (Entire, git-ai) | Récents, sans standard unique. Le suivi des sessions est laissé de côté |
| Les rapports de tests commités | Ils gonflent l'historique, et la CI les garde déjà |
| OpenSpec | Idée proche, mais Spec Kit est maintenu par GitHub, le sujet de cette formation |
| Les KEP tels quels | Trop lourds ici. On garde le numéro d'issue |
| Recopier l'issue dans `spec.md`, ou garder les deux à jour | Deux textes finissent par se contredire |
| Un fichier `progress.md` | `tasks.md` dit déjà ce qui est fait ; deux listes finiraient par se contredire |
| Tout expliquer dans les ADR | Un ADR décide, une explication fait comprendre. Mélangés, on ne retrouve plus les décisions |

## Conséquences

- Tout ce qui concerne l'issue 12 est au même endroit.
- Si on oublie de donner le dossier, Spec Kit prend le numéro suivant, pas celui de l'issue.
- Après l'expiration, le résultat reste dans `evidence.md`, mais plus le fichier. Une preuve à garder se joint à une release.
- Une petite correction n'a pas besoin de dossier : la description de la PR suffit.
- Les ateliers ne changent pas : `plan-avant-code` garde son contrat dans l'issue, `projet-final` son `plans/issue-1.json`.
