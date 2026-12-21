import assert from "node:assert/strict";
import { test } from "node:test";
import { problemes } from "../src/validation.js";

test("un ticket complet est valide", () => {
  assert.deepEqual(problemes({ titre: "Panne", priorite: "haute" }), []);
});

test("un titre vide et une priorité inconnue sont signalés ensemble", () => {
  assert.equal(problemes({ titre: "  ", priorite: "urgente" }).length, 2);
});
