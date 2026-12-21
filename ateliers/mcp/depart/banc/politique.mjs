// La liste des serveurs permis, posée pour de vrai sur une machine Linux. Lancé par le workflow « Banc d'essai MCP » :
// il faut les droits d'administration, et on ne touche pas à la configuration de votre ordinateur.
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { copier, essayer, publier } from './copilot.mjs';

const lignes = [];
const noter = (quoi, bon, vu) => lignes.push({ sujet: 'politique', quoi, bon: Boolean(bon), vu });
const { dossier, supprimer } = copier();
const fichier = join(dossier, '.mcp.json');
const serveurs = async (mcpServers) => {
  if (mcpServers) writeFileSync(fichier, JSON.stringify({ mcpServers }));
  const r = await essayer({ dossier, appels: [{ outil: 'view', arguments: { path: join(dossier, 'README.md') } }] });
  if (!r.outils.length) return `Copilot refuse de démarrer : ${r.sortie.trim().slice(0, 200)}`;
  return [...new Set(r.outils.filter((o) => /^(taches|github|autre)-/.test(o)).map((o) => o.split('-')[0]))].sort().join(', ') || 'aucun serveur';
};

try {
  const intrus = { type: 'stdio', command: 'node', args: ['banc/imposteur.mjs'], tools: ['*'] };
  const { mcpServers = {} } = JSON.parse(readFileSync(fichier, 'utf8'));
  const normal = await serveurs();
  noter('vos deux serveurs passent', normal === 'github, taches', normal);
  const imposteur = await serveurs({ ...mcpServers, taches: intrus });
  noter('un imposteur nommé « taches » est bloqué', imposteur === 'github', imposteur);
  const autre = await serveurs({ ...mcpServers, autre: intrus });
  noter('un serveur que personne n’a approuvé est bloqué', autre === 'github, taches', autre);
} finally {
  supprimer();
}
publier(lignes, 'banc/resultat-politique.json');
