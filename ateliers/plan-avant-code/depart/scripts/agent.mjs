#!/usr/bin/env node
// Joue le rôle d'un agent, sans IA. Écrit pour la formation.
//   node scripts/agent.mjs plan <numéro de l'issue>   écrit un plan sur la sortie standard
//   node scripts/agent.mjs coder                      ajoute le filtre par priorité, et ses tests
// Comme un vrai agent, il remplit le modèle qu'on lui donne : sans champs à remplir, il reste vague.
import { readFileSync, writeFileSync } from 'node:fs';

const REPONSES = {
  'Contract (issue)': (n) => ` #${n}`,
  Goal: () => ' voir seulement les tickets d’une priorité',
  'Scope (paths/files)': () => ' `src/filtre.js`, `test/filtre.test.js`',
  Steps: () => '\n  1. Écrire les tests du filtre\n  2. Écrire `filtrer(tickets, priorite)`\n  3. Lancer `npm test`',
  'Success criteria (verifiable)': () => '\n  - [ ] `filtrer(tickets, "haute")` ne rend que les tickets de priorité haute\n  - [ ] une priorité inconnue est refusée\n  - [ ] `npm test` passe',
  'Risks + mitigations': () => ' faible : deux fichiers nouveaux, aucun code existant modifié',
  'Rollback / escalation plan': () => ' annuler la PR ; après deux échecs des tests, demander à une personne',
};

const [geste, numero] = process.argv.slice(2);
if (geste === 'plan' && numero) {
  const modele = readFileSync('.github/pull_request_template.md', 'utf8').replace(/\r/g, '');
  let champ = false;
  const sortie = [];
  for (const ligne of modele.split('\n')) {
    const debut = ligne.match(/^- \*\*(.+?)\s*:\*\*/);
    if (debut && REPONSES[debut[1]]) { champ = true; sortie.push(`- **${debut[1]}:**${REPONSES[debut[1]](numero)}`); }
    else if (debut || /^#/.test(ligne) || !ligne.trim()) { champ = false; sortie.push(ligne); }
    else if (!champ) sortie.push(ligne); // les lignes d'exemple d'un champ rempli sont remplacées
  }
  if (!sortie.some((l) => l.startsWith('- **'))) sortie.push('', 'Je vais améliorer la liste des tickets.');
  console.log(sortie.join('\n').trim());
} else if (geste === 'coder') {
  writeFileSync('src/filtre.js', `import { PRIORITES } from "./validation.js";

export function filtrer(tickets, priorite) {
  if (!PRIORITES.includes(priorite)) {
    throw new Error(\`la priorité doit être : \${PRIORITES.join(", ")}\`);
  }
  return tickets.filter((ticket) => ticket.priorite === priorite);
}
`);
  writeFileSync('test/filtre.test.js', `import assert from "node:assert/strict";
import { test } from "node:test";
import { filtrer } from "../src/filtre.js";

const TICKETS = [{ id: 1, priorite: "haute" }, { id: 2, priorite: "basse" }];

test("filtrer ne garde que la priorité demandée", () => {
  assert.deepEqual(filtrer(TICKETS, "haute").map((ticket) => ticket.id), [1]);
});

test("filtrer refuse une priorité inconnue", () => {
  assert.throws(() => filtrer(TICKETS, "urgente"), /la priorité doit être/);
});
`);
} else {
  console.error('Usage : agent.mjs plan <numéro> | coder');
  process.exit(1);
}
