// Contrôle, sans IA, la réponse JSON d'un agent. Un modèle peut se tromper, ou obéir au texte d'une issue.
// Usage : node scripts/reponse.mjs tri|plan <réponse> <fichier JSON à écrire>
import { readFileSync, writeFileSync } from 'node:fs';

const [sorte, source, cible] = process.argv.slice(2);
const texte = (x, max) => typeof x === 'string' && x.trim() !== '' && x.length <= max;

const brut = readFileSync(source, 'utf8');
const refuser = (pourquoi) => {
  console.error(`::error::Réponse refusée : ${pourquoi}`);
  console.error(`Reçu : ${JSON.stringify(brut.slice(0, 2000))}`); // sur une seule ligne : ce texte ne peut pas commander le runner
  process.exit(1);
};
let r;
try {
  r = JSON.parse(brut.slice(brut.indexOf('{'), brut.lastIndexOf('}') + 1)); // le JSON peut être entouré de texte
} catch {
  refuser('ce n’est pas du JSON');
}

if (sorte === 'tri') {
  if (!['fonctionnalite', 'anomalie', 'question'].includes(r.categorie)) refuser(`catégorie hors de la liste : ${JSON.stringify(r.categorie)}`);
  if (!texte(r.resume, 300)) refuser('résumé absent ou trop long');
  r = { categorie: r.categorie, resume: r.resume };
} else if (sorte === 'plan') {
  if (!texte(r.resume, 300) || !texte(r.risque, 500)) refuser('résumé ou risque absent, ou trop long');
  if (!Array.isArray(r.etapes) || !r.etapes.length || r.etapes.length > 12 || !r.etapes.every((e) => texte(e, 300))) refuser('étapes absentes ou trop longues');
  const permis = (f) => /^(src|test)\/([a-z0-9_-]+\/)*[a-z0-9_-]+(\.test)?\.js$/.test(f);
  if (!Array.isArray(r.fichiers) || !r.fichiers.length || r.fichiers.length > 8 || !r.fichiers.every(permis)) refuser('fichiers : 1 à 8 fichiers .js, dans src/ ou test/');
  r = { resume: r.resume, fichiers: [...new Set(r.fichiers)], etapes: r.etapes, risque: r.risque };
} else {
  refuser(`sorte inconnue : ${sorte}`);
}
writeFileSync(cible, `${JSON.stringify(r, null, 2)}\n`);
