// Un registre MCP, en lecture seule. Usage : node registre/registre.mjs [port]
// Écrit pour la formation. Il manque deux choses pour que Copilot puisse le lire : l'exercice 3 dit lesquelles.
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';

const serveurs = JSON.parse(readFileSync(new URL('./serveurs.json', import.meta.url), 'utf8'));
const fiche = (server) => ({ server });

/** Rend [code HTTP, corps] pour une adresse. */
function repondre(chemin) {
  if (chemin === '/v0.1/servers') {
    return [200, { servers: serveurs.map(fiche), metadata: { count: serveurs.length } }];
  }
  // Un nom contient une barre oblique : elle arrive codée, « fr.exemple%2Ftaches ».
  const morceaux = chemin.match(/^\/v0\.1\/servers\/([^/]+)\/versions\/([^/]+)$/);
  if (morceaux) {
    const [nom, version] = morceaux.slice(1).map(decodeURIComponent);
    const trouve = serveurs.find((s) => s.name === nom && s.version === version);
    if (trouve) return [200, fiche(trouve)];
  }
  return [404, { error: 'introuvable' }];
}

const port = Number(process.argv[2] ?? 8080);
createServer((requete, reponse) => {
  if (requete.method !== 'GET') return reponse.writeHead(405).end();
  let code = 400;
  let corps = { error: 'adresse illisible' };
  try { [code, corps] = repondre(new URL(requete.url, 'http://registre').pathname); } catch { /* un « % » mal codé */ }
  reponse.writeHead(code, { 'Content-Type': 'application/json' });
  return reponse.end(JSON.stringify(corps));
}).listen(port, '127.0.0.1', () => console.error(`Registre prêt : http://127.0.0.1:${port}/v0.1/servers   (Ctrl-C pour arrêter)`));
