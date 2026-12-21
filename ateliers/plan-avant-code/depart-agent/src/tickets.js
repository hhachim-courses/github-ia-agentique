// Application commune des ateliers. Code original, écrit pour cette formation.

import { PRIORITES, problemes } from "./validation.js";

// Ces fonctions ne modifient jamais la liste reçue : elles en renvoient une nouvelle.

export function ajouter(tickets, { titre, priorite = "moyenne" } = {}) {
  const erreurs = problemes({ titre, priorite });
  if (erreurs.length > 0) {
    throw new Error(erreurs.join(" ; "));
  }
  const id = Math.max(0, ...tickets.map((ticket) => ticket.id)) + 1;
  return [...tickets, { id, titre: titre.trim(), priorite }];
}

export function trierParPriorite(tickets) {
  const rang = (ticket) => PRIORITES.indexOf(ticket.priorite);
  return [...tickets].sort((a, b) => rang(a) - rang(b) || b.id - a.id);
}

export function chercher(tickets, texte = "") {
  const cherche = texte.trim().toLowerCase();
  return tickets.filter((ticket) => ticket.titre.toLowerCase().includes(cherche));
}

export function filtrer(tickets, priorite) {
  return tickets.filter((ticket) => ticket.priorite === priorite);
}
