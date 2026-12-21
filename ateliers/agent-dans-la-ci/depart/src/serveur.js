// Application commune des ateliers. Code original, écrit pour cette formation.

import { createServer } from "node:http";
import { pageTickets } from "./page.js";
import { chercher, trierParPriorite } from "./tickets.js";

// Trois adresses en lecture seule : / (page), /api/tickets (JSON) et /sante.
export function creerServeur(tickets) {
  return createServer((requete, reponse) => {
    const envoyer = (code, type, corps) => {
      reponse.writeHead(code, { "content-type": `${type}; charset=utf-8` });
      reponse.end(corps);
    };
    const url = new URL(requete.url, "http://localhost");
    const recherche = url.searchParams.get("q") ?? "";
    const resultat = trierParPriorite(chercher(tickets, recherche));

    if (url.pathname === "/sante") {
      envoyer(200, "application/json", JSON.stringify({ etat: "ok" }));
    } else if (url.pathname === "/api/tickets") {
      envoyer(200, "application/json", JSON.stringify(resultat));
    } else if (url.pathname === "/") {
      envoyer(200, "text/html", pageTickets(resultat, recherche));
    } else {
      envoyer(404, "application/json", JSON.stringify({ erreur: "adresse inconnue" }));
    }
  });
}
