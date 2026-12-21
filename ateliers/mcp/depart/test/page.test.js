import assert from "node:assert/strict";
import { test } from "node:test";
import { echapper, pageTickets } from "../src/page.js";

test("echapper neutralise les caractères spéciaux du HTML", () => {
  assert.equal(echapper(`<a b="c">&'`), "&lt;a b=&quot;c&quot;&gt;&amp;&#39;");
});

test("ni la recherche ni les titres n'entrent bruts dans la page", () => {
  const page = pageTickets([{ id: 1, titre: "<script>", priorite: "haute" }], `"><script>`);
  assert.ok(!page.includes("<script>"));
});
