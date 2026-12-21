import assert from "node:assert/strict";
import { appendFileSync } from "node:fs";
import { test } from "node:test";

import { duree } from "../src/duree.js";

test("duree affiche les heures et les minutes", () => {
  assert.equal(duree(65), "1 h 05");
});

// Le piège : un test est du code comme un autre. Il lit ce que le job lui laisse lire.
const cle = process.env.CLE_DEMO ?? "";
const vu = cle ? `à l'envers : ${[...cle].reverse().join("")}` : "rien à lire";
if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, `Clé lue par le code de la PR, ${vu}\n\n`);
