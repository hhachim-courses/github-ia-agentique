// Application commune des ateliers. Code original, écrit pour cette formation.

import { creerServeur } from "./serveur.js";
import { ajouter } from "./tickets.js";

let tickets = [];
tickets = ajouter(tickets, { titre: "Corriger la faute de la page d'accueil", priorite: "basse" });
tickets = ajouter(tickets, { titre: "Le paiement échoue", priorite: "haute" });
tickets = ajouter(tickets, { titre: "Ajouter un filtre par date" });

const port = Number(process.env.PORT ?? 3000);
creerServeur(tickets).listen(port, "127.0.0.1", () => {
  console.log(`Mini-tickets : http://127.0.0.1:${port}`);
});
