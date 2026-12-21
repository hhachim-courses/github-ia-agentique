#!/usr/bin/env node
// Lit un contrat ou un plan écrit en Markdown, et dit ce qui manque. Sans IA. Écrit pour la formation.
//
//   node scripts/plan.mjs contrat   <contrat.md>                le contrat est-il complet ?
//   node scripts/plan.mjs verifier  <description.md>            le plan est-il complet ? affiche le numéro de l'issue du contrat
//   node scripts/plan.mjs perimetre <contrat.md> <fichiers.txt> les fichiers changés sont-ils tous permis par le contrat ?
//
// Code de sortie : 0 si tout va bien, 1 sinon. Les messages pour un humain vont sur la sortie d'erreur.
import { readFileSync } from 'node:fs';

const PLAN = ['Contract (issue)', 'Goal', 'Scope (paths/files)', 'Steps', 'Success criteria (verifiable)', 'Risks + mitigations', 'Rollback / escalation plan'];
const CONTRAT = ['Goal', 'Allowed files', 'Out of bounds', 'Deliverables', 'Criteria'];

/** { nom du champ : [ses lignes] }. Un champ commence par « - **Nom:** » et finit au champ ou au titre suivant. */
function champs(texte) {
  const trouves = {};
  let courant = null;
  for (const ligne of texte.replace(/\r/g, '').replace(/<!--[\s\S]*?-->/g, '').split('\n')) {
    const debut = ligne.match(/^- \*\*(.+?)\s*:\*\*(.*)$/);
    if (debut) { courant = debut[1]; trouves[courant] ??= []; trouves[courant].push(debut[2]); }
    else if (/^#/.test(ligne)) courant = null;
    else if (courant) trouves[courant].push(ligne);
  }
  for (const nom of Object.keys(trouves)) {
    trouves[nom] = trouves[nom].map((l) => l.replace(/^\s*(?:[-*]|\d+\.)?\s*(?:\[[ xX]\])?\s*/, '').trim())
      .filter((l) => l && !/^(?:…|\.\.\.|todo|tbd|n\/?a|à compléter|#)\.?$/i.test(l));
  }
  return trouves;
}

const refuser = (messages) => { for (const m of messages) console.error(`✗ ${m}`); process.exit(1); };
const manquants = (c, attendus) => attendus.filter((nom) => !c[nom]?.length).map((nom) => `champ absent ou vide : ${nom}`);

/** Les chemins permis : « src/ » pour un dossier, « package.json » pour un fichier. */
function permis(c) {
  const brut = (c['Allowed files'] ?? []).join(' ');
  const entre = [...brut.matchAll(/`([^`]+)`/g)].map((x) => x[1]);
  return (entre.length ? entre : brut.split(/[\s,;]+/)).map((x) => x.trim().replace(/^\.\//, '').replace(/\/\*\*?$/, '/')).filter(Boolean);
}
const autorise = (liste, fichier) => liste.some((p) => (p.endsWith('/') ? fichier.startsWith(p) : fichier === p));

const [geste, premier, second] = process.argv.slice(2);
if (!geste || !premier) refuser(['Usage : plan.mjs contrat|verifier|perimetre <fichier> [fichiers.txt]']);
const c = champs(readFileSync(premier, 'utf8'));

if (geste === 'contrat') {
  const erreurs = manquants(c, CONTRAT);
  const liste = permis(c);
  if (liste.some((p) => /^[./*]*$/.test(p))) erreurs.push('Allowed files : « tout le dépôt » n’est pas un périmètre');
  if (c.Criteria?.length && c.Criteria.length < 3) erreurs.push(`Criteria : ${c.Criteria.length} critère(s), il en faut au moins trois`);
  if (c.Criteria?.length && !c.Criteria.some((l) => /npm test|\btests?\b|\bCI\b/i.test(l))) erreurs.push('Criteria : aucun ne parle des tests');
  if (c.Criteria?.length && c.Criteria.filter((l) => !/npm test|\bCI\b|\bchecks?\b|\btests? (?:pass|vert|réuss)/i.test(l)).length < 2) {
    erreurs.push('Criteria : « les tests passent » ne suffit pas, dites aussi ce que le filtre doit rendre');
  }
  if (erreurs.length) refuser(erreurs);
  console.log(`Contrat complet. Fichiers permis : ${liste.join(', ')}`);
} else if (geste === 'verifier') {
  const erreurs = manquants(c, PLAN);
  const numero = c['Contract (issue)']?.join(' ').match(/#(\d+)/)?.[1];
  if (c['Contract (issue)']?.length && !numero) erreurs.push('Contract (issue) : écrivez le numéro de l’issue, par exemple #12');
  if (erreurs.length) refuser(erreurs);
  console.log(numero);
} else if (geste === 'perimetre' && second) {
  const liste = permis(c);
  if (!liste.length) refuser(['Le contrat ne permet aucun fichier : le champ « Allowed files » est absent ou vide.']);
  const fichiers = readFileSync(second, 'utf8').split('\n').map((f) => f.trim()).filter(Boolean);
  if (!fichiers.length) refuser(['Aucun fichier changé : la liste est vide.']);
  const dehors = fichiers.filter((f) => !autorise(liste, f));
  if (dehors.length) refuser(dehors.map((f) => `hors du contrat : ${f}   (permis : ${liste.join(', ')})`));
  console.log(`${fichiers.length} fichier(s), tous permis par le contrat.`);
} else {
  refuser([`Geste inconnu, ou argument manquant : ${geste}`]);
}
