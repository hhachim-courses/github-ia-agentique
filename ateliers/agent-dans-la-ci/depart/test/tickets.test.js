import assert from "node:assert/strict";
import { test } from "node:test";
import { ajouter, chercher, trierParPriorite } from "../src/tickets.js";

const TICKETS = [
  { id: 1, titre: "Changer le logo", priorite: "basse" },
  { id: 2, titre: "Paiement refusé", priorite: "haute" },
  { id: 3, titre: "Accélérer le paiement", priorite: "haute" },
];

test("ajouter donne l'identifiant suivant et la priorité moyenne par défaut", () => {
  const resultat = ajouter(TICKETS, { titre: " Nouveau " });
  assert.deepEqual(resultat.at(-1), { id: 4, titre: "Nouveau", priorite: "moyenne" });
  assert.equal(TICKETS.length, 3);
});

test("ajouter refuse un ticket sans titre", () => {
  assert.throws(() => ajouter([], { titre: "" }), /titre est obligatoire/);
});

test("trierParPriorite met les priorités hautes d'abord, puis l'ordre d'arrivée", () => {
  assert.deepEqual(trierParPriorite(TICKETS).map((ticket) => ticket.id), [2, 3, 1]);
});

test("chercher ignore la casse", () => {
  assert.deepEqual(chercher(TICKETS, "PAIEMENT").map((ticket) => ticket.id), [2, 3]);
});
