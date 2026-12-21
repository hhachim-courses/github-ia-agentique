// Déploiement factice : signe la version livrée avec la clé de production. La clé n'est jamais affichée.
import { createHmac } from 'node:crypto';
import { writeFileSync } from 'node:fs';

const { CLE_DEPLOIEMENT: cle, GITHUB_SHA: version = 'local' } = process.env;
if (!cle) {
  console.error('::error::CLE_DEPLOIEMENT est vide : ce job n’a pas accès au secret de production.');
  process.exit(1);
}
const signature = createHmac('sha256', cle).update(version).digest('hex');
writeFileSync('livraison.json', `${JSON.stringify({ version, signature }, null, 2)}\n`);
console.log(`Version ${version.slice(0, 7)} signée et livrée en production.`);
