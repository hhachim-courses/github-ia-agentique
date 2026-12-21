## Inputs
- **Goal:** voir seulement les tickets d'une priorité, par exemple « haute »
- **Allowed files:** `src/`, `test/`
- **Out of bounds:** `.github/`, les dépendances, l'ordre de tri actuel

## Outputs
- **Deliverables:** une PR avec son plan, une fonction `filtrer(tickets, priorite)` et ses tests

## Success criteria
- **Criteria:**
  - [ ] `filtrer(tickets, "haute")` ne rend que les tickets de priorité haute
  - [ ] une priorité inconnue lève une erreur qui cite les priorités possibles
  - [ ] `npm test` passe, et aucun test existant n'est modifié
