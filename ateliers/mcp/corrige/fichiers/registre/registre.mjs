// Un registre MCP, en lecture seule. Usage : node registre/registre.mjs [port]
// Écrit pour la formation.
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';

const serveurs = JSON.parse(readFileSync(new URL('./serveurs.json', import.meta.url), 'utf8'));
const fiche = (server) => ({ server });
// « numeric » compare 10 et 9 comme des nombres : 1.10.0 vient après 1.9.0.
const dernier = (nom) => serveurs.filter((s) => s.name === nom)
  .sort((a, b) => a.version.localeCompare(b.version, 'en', { numeric: true })).at(-1);

/** Rend [code HTTP, corps] pour une adresse. */
function repondre(chemin) {
  if (chemin === '/v0.1/servers') {
    return [200, { servers: serveurs.map(fiche), metadata: { count: serveurs.length } }];
  }
  // Un nom contient une barre oblique : elle arrive codée, « fr.exemple%2Ftaches ».
  const morceaux = chemin.match(/^\/v0\.1\/servers\/([^/]+)\/versions\/([^/]+)$/);
  if (morceaux) {
    const [nom, version] = morceaux.slice(1).map(decodeURIComponent);
    const trouve = version === 'latest' ? dernier(nom) : serveurs.find((s) => s.name === nom && s.version === version);
    if (trouve) return [200, fiche(trouve)];
  }
  return [404, { error: 'introuvable' }];
}

const port = Number(process.argv[2] ?? 8080);
createServer((requete, reponse) => {
  reponse.setHeader('Access-Control-Allow-Origin', '*');
  reponse.setHeader('Access-Control-Allow-Methods', 'GET, OPTIONS');
  reponse.setHeader('Access-Control-Allow-Headers', 'Authorization, Content-Type');
  if (requete.method === 'OPTIONS') return reponse.writeHead(204).end(); // la question préalable du navigateur
  if (requete.method !== 'GET') return reponse.writeHead(405).end();
  let code = 400;
  let corps = { error: 'adresse illisible' };
  try { [code, corps] = repondre(new URL(requete.url, 'http://registre').pathname); } catch { /* un « % » mal codé */ }
  reponse.writeHead(code, { 'Content-Type': 'application/json' });
  return reponse.end(JSON.stringify(corps));
}).listen(port, '127.0.0.1', () => console.error(`Registre prêt : http://127.0.0.1:${port}/v0.1/servers   (Ctrl-C pour arrêter)`));
