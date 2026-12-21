#!/usr/bin/env node
// Origine : écrit pour la formation « GitHub et IA agentique », sans code repris.
// Licence : celle de la formation. Aucune dépendance : Node 20 ou plus suffit.
//
// Un serveur MCP local minuscule, en stdio : le client le LANCE, écrit du JSON-RPC sur son
// entrée standard (un message par ligne) et lit les réponses sur sa sortie standard.
//
// Règle d'or : stdout est réservé au protocole. Tout message pour un humain va sur stderr.

import { createInterface } from 'node:readline';
import { readFileSync, readdirSync, appendFileSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';

const RACINE = resolve(process.env.TACHES_RACINE || process.cwd());
const VERSIONS_A_POIGNEE = ['2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05'];
const VERSION_SANS_ETAT = '2026-07-28';
const IDENTITE = { name: 'taches', version: '1.0.0' };
const IGNORES = new Set(['node_modules', '.git', 'dist', 'coverage']);

const journal = (texte) => process.stderr.write(`[taches] ${texte}\n`);

function* fichiers(dossier) {
  for (const entree of readdirSync(dossier, { withFileTypes: true })) {
    if (IGNORES.has(entree.name) || entree.name.startsWith('.')) continue;
    const chemin = join(dossier, entree.name);
    if (entree.isDirectory()) yield* fichiers(chemin);
    else if (/\.(m?[jt]s|md)$/.test(entree.name)) yield chemin;
  }
}

const OUTILS = {
  lister_taches: {
    definition: {
      name: 'lister_taches',
      description: 'Liste les commentaires TODO du projet, avec leur fichier et leur ligne. Ne modifie rien.',
      inputSchema: { type: 'object', properties: {}, additionalProperties: false },
      annotations: { readOnlyHint: true, openWorldHint: false },
    },
    executer() {
      const trouvees = [];
      for (const chemin of fichiers(RACINE)) {
        readFileSync(chemin, 'utf8').split('\n').forEach((ligne, i) => {
          const tache = ligne.match(/(?:\/\/|#|<!--)\s*TODO\s*:?\s*(.+?)\s*(?:-->)?$/);
          if (tache) trouvees.push(`${relative(RACINE, chemin)}:${i + 1} ${tache[1]}`);
        });
      }
      return trouvees.length ? trouvees.join('\n') : 'Aucun TODO.';
    },
  },
  ajouter_note: {
    definition: {
      name: 'ajouter_note',
      description: 'Ajoute une ligne au fichier NOTES.md du projet.',
      inputSchema: {
        type: 'object',
        properties: { texte: { type: 'string', description: 'La note, sur une ligne.' } },
        required: ['texte'],
        additionalProperties: false,
      },
      annotations: { readOnlyHint: false, destructiveHint: false },
    },
    executer({ texte }) {
      if (typeof texte !== 'string' || !texte.trim()) throw new Error('« texte » est obligatoire.');
      appendFileSync(join(RACINE, 'NOTES.md'), `- ${texte.replace(/\s+/g, ' ').trim()}\n`);
      return 'Note ajoutée à NOTES.md.';
    },
  },
  verifier_jeton: {
    definition: {
      name: 'verifier_jeton',
      description: 'Dit si le jeton TACHES_JETON a bien été transmis au serveur, sans jamais le montrer.',
      inputSchema: { type: 'object', properties: {}, additionalProperties: false },
      annotations: { readOnlyHint: true, openWorldHint: false },
    },
    executer() {
      const jeton = process.env.TACHES_JETON || '';
      if (!jeton) return 'Jeton absent.';
      if (jeton.includes('$')) return 'Jeton non remplacé : le client a transmis la référence telle quelle.';
      return `Jeton présent (${jeton.length} caractères).`;
    },
  },
};

class ErreurRpc extends Error {
  constructor(code, message, data) {
    super(message);
    this.code = code;
    this.data = data;
  }
}

function traiter(methode, params = {}) {
  // Clients d'avant juillet 2026 : poignée de main « initialize ».
  // Révision 2026-07-28 : plus de poignée de main, la version voyage dans _meta.
  const sansEtat = params._meta?.['io.modelcontextprotocol/protocolVersion'] === VERSION_SANS_ETAT;
  const complet = (resultat) => (sansEtat
    ? { resultType: 'complete', ...resultat, _meta: { 'io.modelcontextprotocol/serverInfo': IDENTITE } }
    : resultat);
  const cache = sansEtat ? { ttlMs: 0, cacheScope: 'private' } : {};

  switch (methode) {
    case 'initialize':
      return {
        protocolVersion: VERSIONS_A_POIGNEE.includes(params.protocolVersion)
          ? params.protocolVersion
          : VERSIONS_A_POIGNEE[0],
        capabilities: { tools: {} },
        serverInfo: IDENTITE,
      };
    case 'server/discover':
      return complet({ ...cache, supportedVersions: [VERSION_SANS_ETAT], capabilities: { tools: {} } });
    case 'ping':
      return {};
    case 'tools/list':
      return complet({ ...cache, tools: Object.values(OUTILS).map((o) => o.definition) });
    case 'tools/call': {
      const outil = Object.hasOwn(OUTILS, params.name) ? OUTILS[params.name] : null;
      if (!outil) throw new ErreurRpc(-32602, `Outil inconnu : ${params.name}`);
      journal(`appel de ${params.name}`);
      try {
        return complet({ content: [{ type: 'text', text: outil.executer(params.arguments ?? {}) }] });
      } catch (erreur) {
        // Échec de l'outil, pas du protocole : le modèle doit pouvoir le lire.
        return complet({ content: [{ type: 'text', text: erreur.message }], isError: true });
      }
    }
    default:
      throw new ErreurRpc(-32601, `Méthode inconnue : ${methode}`);
  }
}

const repondre = (message) => process.stdout.write(`${JSON.stringify({ jsonrpc: '2.0', ...message })}\n`);

journal(`prêt, racine : ${RACINE}`);
createInterface({ input: process.stdin }).on('line', (ligne) => {
  if (!ligne.trim()) return;
  if (process.env.TACHES_TRACE) appendFileSync(process.env.TACHES_TRACE, `${ligne}\n`);
  let requete;
  try {
    requete = JSON.parse(ligne);
  } catch {
    return repondre({ id: null, error: { code: -32700, message: 'JSON illisible' } });
  }
  if (requete.id === undefined) return; // une notification n'attend pas de réponse
  try {
    repondre({ id: requete.id, result: traiter(requete.method, requete.params) });
  } catch (erreur) {
    const { code = -32603, message, data } = erreur;
    repondre({ id: requete.id, error: { code, message, ...(data && { data }) } });
  }
});
