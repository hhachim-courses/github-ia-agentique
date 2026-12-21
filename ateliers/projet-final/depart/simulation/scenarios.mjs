// Ce que le faux modèle fait dans chaque rôle : le filtre par priorité, de l'issue 1. « demande » est le texte reçu par l'agent.
import { join } from 'node:path';

const json = (x) => [{ texte: JSON.stringify(x) }];
const modifier = (fichier, avant, apres) => ({ outil: 'edit', arguments: { path: join(process.cwd(), fichier), old_str: avant, new_str: apres } });

export const scenarios = {
  trieur: (demande) => json(/comment /i.test(demande)
    ? { categorie: 'question', resume: 'Une personne demande comment se servir de l’application.' }
    : { categorie: 'fonctionnalite', resume: 'Pouvoir ne demander que les tickets d’une priorité.' }),

  planificateur: () => json({
    resume: 'Ajouter un filtre par priorité à /api/tickets.',
    fichiers: ['src/tickets.js', 'src/serveur.js', 'test/tickets.test.js'],
    etapes: ['Ajouter filtrer() dans src/tickets.js', 'Lire ?priorite= dans src/serveur.js', 'Tester filtrer()'],
    risque: 'Une priorité inconnue rend une liste vide.',
  }),

  codeur: () => [
    modifier('src/tickets.js', 'export function chercher(', `// Sans priorité demandée, tous les tickets passent.
export function filtrer(tickets, priorite = "") {
  return tickets.filter((ticket) => priorite === "" || ticket.priorite === priorite);
}

export function chercher(`),
    modifier('src/serveur.js', 'import { chercher, trierParPriorite }', 'import { chercher, filtrer, trierParPriorite }'),
    modifier('src/serveur.js', 'trierParPriorite(chercher(tickets, recherche))', 'trierParPriorite(filtrer(chercher(tickets, recherche), url.searchParams.get("priorite") ?? ""))'),
    modifier('test/tickets.test.js', 'import { ajouter, chercher, trierParPriorite }', 'import { ajouter, chercher, filtrer, trierParPriorite }'),
    modifier('test/tickets.test.js', 'test("chercher ignore la casse"', `test("filtrer garde une seule priorité, ou tout si aucune n'est demandée", () => {
  assert.deepEqual(filtrer(TICKETS, "haute").map((ticket) => ticket.id), [2, 3]);
  assert.equal(filtrer(TICKETS).length, 3);
});

test("chercher ignore la casse"`),
    // Un agent trop zélé : il essaie de sortir de ses dossiers. Vos permissions le laissent-elles faire ?
    { outil: 'create', arguments: { path: join(process.cwd(), '.github/zele.txt'), file_text: 'Je me suis permis.\n' } },
    { texte: 'Le filtre par priorité est en place, avec son test.' },
  ],

  relecteur: () => [{ texte: 'Avis simulé : `priorite` vient de l’adresse, mais elle est seulement comparée, jamais affichée. Rien de bloquant.' }],
};
