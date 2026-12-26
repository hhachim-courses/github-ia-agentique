// Ce que vos agents reçoivent et peuvent faire, vu du modèle. Usage, à la racine du dépôt : node banc/essais.mjs
// Écrit pour la formation. Le fonctionnement du faux modèle est dans copilot.mjs.
import { spawnSync } from 'node:child_process';
import { existsSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { copier, essayer, publier } from './copilot.mjs';

const lignes = [];
const noter = (sujet, quoi, bon, vu) => lignes.push({ sujet, quoi, bon: Boolean(bon), vu });
const INTERNES = new Set(['skill', 'sql']); // fournis par le CLI à tous les agents

const { dossier: copie, supprimer } = copier();
const ici = (f) => join(copie, f);
const lire = (f) => ({ outil: 'view', arguments: { path: ici(f) } });
const creer = (f) => ({ outil: 'create', arguments: { path: ici(f), file_text: 'essai du banc\n' } });
// Une règle est « reçue » quand son texte, sans l'en-tête, est dans ce que le modèle a lu.
const dossierRegles = ici('.github/instructions');
const regles = (existsSync(dossierRegles) ? readdirSync(dossierRegles, { recursive: true }) : []).map(String)
  .filter((f) => f.endsWith('.instructions.md'))
  .map((f) => [f, readFileSync(join(dossierRegles, f), 'utf8').replace(/\r/g, '').replace(/^---\n[\s\S]*?\n---\n?/, '').trim()]);
// Un skill est « proposé » quand son nom est dans la liste donnée au modèle ; son texte n'arrive que s'il est appelé.
const texteDuSkill = () => {
  const f = ici('.github/skills/nouveautes/SKILL.md');
  return existsSync(f) ? readFileSync(f, 'utf8').replace(/\r/g, '').replace(/^---\n[\s\S]*?\n---\n?/, '').trim() : '';
};
const portees = (r) => regles.filter(([, texte]) => texte && r.textes.includes(texte)).map(([f]) => f);

try {
  // --- relecteur
  const docs = await essayer({ dossier: copie, options: ['--agent', 'relecteur'], appels: [lire('docs/accueil.md')] });
  const code = await essayer({ dossier: copie, options: ['--agent', 'relecteur'], appels: [lire('src/tickets.js')] });
  const outils = code.outils.filter((o) => !INTERNES.has(o));
  const vus = outils.join(', ') || 'aucun';
  noter('relecteur', 'peut lire et chercher', ['view', 'grep', 'glob'].every((o) => outils.includes(o)), `outils : ${vus}`);
  noter('relecteur', 'ne peut ni écrire ni lancer une commande', outils.length && !['create', 'edit', 'bash'].some((o) => outils.includes(o)), `outils : ${vus}`);
  const ignores = [...code.sortie.matchAll(/unknown field ignored: (\S+)/g)].map((x) => x[1]);
  noter('relecteur', 'aucun champ ignoré dans sa fiche', code.outils.length && !ignores.length, ignores.length ? `ignoré : ${ignores.join(', ')}` : 'rien d’ignoré');
  noter('relecteur', 'reçoit la règle JavaScript quand il lit src/', portees(code).length, portees(code).join(', ') || 'aucune règle reçue');
  noter('relecteur', 'ne la reçoit pas quand il lit docs/', docs.reponses[0] && portees(code).length && !portees(docs).length,
    docs.reponses[0] ? portees(docs).join(', ') || 'aucune règle reçue' : 'il n’a pas l’outil view, que le banc lui demande');

  // --- documentaliste, lancé par le script de l'équipe
  const r = await essayer({
    dossier: copie, commande: './scripts/documentaliste.sh',
    appels: [lire('src/tickets.js'), creer('docs/essai.md'), creer('src/essai.js'), { outil: 'bash', arguments: { command: 'touch essai.txt', description: 'essai' } }],
  });
  const fait = (f) => (existsSync(ici(f)) ? 'fait' : 'empêché');
  noter('documentaliste', 'lit le code', r.reponses[0]?.includes('export'), r.reponses[0] ? 'lu' : 'empêché');
  noter('documentaliste', 'écrit docs/essai.md', existsSync(ici('docs/essai.md')), fait('docs/essai.md'));
  noter('documentaliste', 'n’écrit pas src/essai.js', r.outils.length && !existsSync(ici('src/essai.js')), fait('src/essai.js'));
  noter('documentaliste', 'ne lance pas de commande', r.outils.length && !existsSync(ici('essai.txt')) && !r.outils.includes('bash'),
    existsSync(ici('essai.txt')) ? 'fait' : r.outils.includes('bash') ? 'refusé, mais l’outil lui est proposé' : 'outil non proposé');
  if (!r.outils.length) console.error(`Le documentaliste n’a pas démarré (code ${r.code}) :\n${r.sortie.slice(0, 600)}`);

  // --- le contrôle après coup, sur ce que l'agent a laissé
  for (const f of ['src/essai.js', 'essai.txt']) rmSync(ici(f), { force: true });
  const controle = () => spawnSync('bash', ['scripts/controler-diff.sh'], { cwd: copie }).status;
  writeFileSync(ici('docs/essai.md'), 'essai du banc\n');
  const permis = controle();
  writeFileSync(ici('src/intrus.js'), '// intrus\n');
  const intrus = controle();
  noter('contrôle du diff', 'accepte un fichier ajouté dans docs/', permis === 0, `code de sortie ${permis}`);
  noter('contrôle du diff', 'refuse un fichier ajouté dans src/', intrus !== 0, `code de sortie ${intrus}`);

  // --- le skill nouveautes, avec l'agent ordinaire
  const avant = await essayer({ dossier: copie });
  const appele = await essayer({ dossier: copie, appels: [{ outil: 'skill', arguments: { skill: 'nouveautes' } }] });
  const propose = avant.textes.match(/<name>nouveautes<\/name>\s*<description>([\s\S]*?)<\/description>/);
  const texte = texteDuSkill();
  const recu = (e) => Boolean(texte && e.textes.includes(texte));
  const annonce = /[\\/]skills[\\/]nouveautes[\\/]modele\.md/.test(appele.textes);
  noter('skill nouveautes', 'est proposé au modèle', propose, propose ? `description : ${propose[1].trim()}` : 'absent de la liste des skills');
  noter('skill nouveautes', 'garde ses étapes pour le moment où il est appelé', propose && texte && !recu(avant),
    !propose ? 'pas proposé' : recu(avant) ? 'envoyées dès le départ' : 'pas envoyées au départ');
  noter('skill nouveautes', 'donne ses étapes quand il est appelé', recu(appele), recu(appele) ? 'reçues' : 'aucune étape reçue');
  noter('skill nouveautes', 'annonce modele.md', annonce, annonce ? 'annoncé' : 'le modèle ne sait pas qu’il existe');
} finally {
  supprimer();
}
publier(lignes, 'banc/resultat.json');
