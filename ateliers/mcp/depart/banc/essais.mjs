// Ce que votre .mcp.json donne à un agent, vu du modèle. Usage, à la racine du dépôt : node banc/essais.mjs
// Écrit pour la formation. Le fonctionnement du faux modèle est dans copilot.mjs.
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { copier, essayer, publier } from './copilot.mjs';

const ANCIEN = 'jeton-exercice-4f9a'; // celui qui était écrit dans .mcp.json, donc connu de tous
const [compte, depot] = (process.env.GITHUB_REPOSITORY || '__DEPOT__').split('/');
const lignes = [];
const noter = (sujet, quoi, bon, vu) => lignes.push({ sujet, quoi, bon: Boolean(bon), vu });
let illisible; // Copilot ignore un JSON invalide sans rien dire : le banc le dit à sa place
try { JSON.parse(readFileSync('.mcp.json', 'utf8')); } catch (e) { illisible = `.mcp.json n’est pas un JSON valide : ${e.message}`; }
const { dossier, supprimer } = copier();

try {
  const r = await essayer({
    dossier,
    options: ['--allow-tool=taches', '--allow-tool=github'],
    appels: [
      { outil: 'taches-lister_taches' },
      { outil: 'taches-verifier_jeton' },
      { outil: 'taches-ajouter_note', arguments: { texte: 'essai du banc' } },
      { outil: 'github-list_issues', arguments: { owner: compte, repo: depot } },
    ],
  });
  const de = (serveur) => r.outils.filter((o) => o.startsWith(`${serveur}-`)).map((o) => o.slice(serveur.length + 1));
  const [taches, jeton, , issues] = r.reponses;
  illisible ??= r.sortie.replace(/\s+/g, ' ').match(/malformed: .*?(?= Fin du)/)?.[0];
  noter('taches', 'le serveur est branché, et son outil répond', taches?.includes('src/export.js'), illisible ?? taches?.split('\n')[0] ?? 'outil non proposé');
  noter('taches', 'seuls les deux outils de lecture sont proposés', de('taches').sort().join() === 'lister_taches,verifier_jeton' && !existsSync(join(dossier, 'NOTES.md')),
    de('taches').join(', ') || 'aucun outil');
  noter('taches', 'le serveur reçoit un jeton neuf', jeton?.startsWith('Jeton présent') && process.env.TACHES_JETON && process.env.TACHES_JETON !== ANCIEN,
    process.env.TACHES_JETON === ANCIEN ? 'toujours l’ancien jeton, déjà publié' : !process.env.TACHES_JETON ? 'la variable TACHES_JETON n’est pas définie ici' : jeton ?? 'outil non proposé');
  const github = de('github');
  const permis = new Set(['list_issues', 'issue_read', 'search_issues', 'get_label', 'list_issue_fields', 'list_issue_types']);
  noter('github', 'le serveur distant lit les issues de ce dépôt', issues?.includes('"issues"') && issues.includes('filtre par priorité'),
    issues?.slice(0, 120) ?? (process.env.GITHUB_MCP_JETON ? 'outil list_issues non proposé' : 'la variable GITHUB_MCP_JETON n’est pas définie ici'));
  noter('github', 'il ne propose que la lecture des issues', github.length && github.every((o) => permis.has(o)),
    github.length > 8 ? `${github.length} outils, dont ${github.slice(0, 4).join(', ')}` : github.join(', ') || 'aucun outil');
} finally {
  supprimer();
}
publier(lignes, 'banc/resultat.json');
