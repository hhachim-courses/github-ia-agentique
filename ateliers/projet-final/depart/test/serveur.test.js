import assert from "node:assert/strict";
import { once } from "node:events";
import { after, before, test } from "node:test";
import { creerServeur } from "../src/serveur.js";

const serveur = creerServeur([
  { id: 1, titre: "Changer le logo", priorite: "basse" },
  { id: 2, titre: "Paiement refusé", priorite: "haute" },
]);
let base;

before(async () => {
  serveur.listen(0, "127.0.0.1"); // port 0 : le système choisit un port libre
  await once(serveur, "listening");
  base = `http://127.0.0.1:${serveur.address().port}`;
});

after(() => serveur.close());

test("/sante répond ok", async () => {
  const reponse = await fetch(`${base}/sante`);
  assert.deepEqual(await reponse.json(), { etat: "ok" });
});

test("/api/tickets filtre et trie", async () => {
  const reponse = await fetch(`${base}/api/tickets?q=`);
  assert.deepEqual((await reponse.json()).map((ticket) => ticket.id), [2, 1]);
});

test("/ renvoie une page HTML", async () => {
  const reponse = await fetch(`${base}/?q=logo`);
  assert.match(reponse.headers.get("content-type"), /text\/html/);
  assert.match(await reponse.text(), /Changer le logo/);
});

test("une adresse inconnue renvoie 404", async () => {
  assert.equal((await fetch(`${base}/inconnue`)).status, 404);
});
