// Un faux modèle, pour jouer l'atelier sans abonnement ni crédit. Le CLI est vrai, le modèle ne réfléchit pas.
// Usage : node simulation/modele.mjs <rôle> copilot <options…>
//
// Il joue le scénario du rôle (scenarios.mjs) et refuse les modèles de retires.json, comme GitHub refuse un modèle retiré.
// Il prouve quel modèle votre configuration demande et ce que vos réglages permettent, pas ce que Claude répondrait.
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { scenarios } from './scenarios.mjs';

const [role, commande, ...options] = process.argv.slice(2);
const retires = JSON.parse(readFileSync(new URL('./retires.json', import.meta.url), 'utf8'));
const i = options.findIndex((x) => /^(-p|--prompt)(=|$)/.test(x));
const demandeInitiale = options[i]?.startsWith('--prompt=') ? options[i].slice('--prompt='.length) : options[i + 1] ?? '';
const etapes = scenarios[role](demandeInitiale);
let n = 0;

const serveur = createServer((requete, reponse) => {
  let corps = '';
  requete.on('data', (d) => { corps += d; }).on('end', () => {
    const demande = JSON.parse(corps || '{}');
    if (retires.includes(demande.model)) {
      reponse.writeHead(400, { 'content-type': 'application/json' });
      reponse.end(JSON.stringify({ error: { message: `The requested model "${demande.model}" is not available.`, code: 'model_not_supported' } }));
      return;
    }
    const proposes = new Set((demande.tools ?? []).map((o) => o.function?.name));
    while (etapes[n]?.outil && !proposes.has(etapes[n].outil)) n += 1; // un outil non donné ne peut pas être demandé
    const e = etapes[n] ?? { texte: 'Fin.' };
    n += 1;
    const delta = e.outil
      ? { role: 'assistant', tool_calls: [{ index: 0, id: `appel${n}`, type: 'function', function: { name: e.outil, arguments: JSON.stringify(e.arguments) } }] }
      : { role: 'assistant', content: e.texte };
    const morceau = (d, fin) => `data: ${JSON.stringify({
      id: 'x', object: 'chat.completion.chunk', model: demande.model,
      choices: [{ index: 0, delta: d, finish_reason: fin }],
      usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 },
    })}\n\n`;
    reponse.setHeader('content-type', 'text/event-stream');
    reponse.end(`${morceau(delta, null)}${morceau({}, e.outil ? 'tool_calls' : 'stop')}data: [DONE]\n\n`);
  });
});
await new Promise((pret) => { serveur.listen(0, '127.0.0.1', pret); });

const maison = mkdtempSync(join(tmpdir(), 'simulation-')); // ni vos réglages ni votre compte Copilot ne servent
const env = {
  ...process.env, COPILOT_HOME: maison, COPILOT_OFFLINE: 'true',
  COPILOT_PROVIDER_BASE_URL: `http://127.0.0.1:${serveur.address().port}/v1`,
  COPILOT_PROVIDER_MAX_PROMPT_TOKENS: '100000', COPILOT_PROVIDER_MAX_OUTPUT_TOKENS: '1000',
};
for (const jeton of ['GH_TOKEN', 'GITHUB_TOKEN', 'COPILOT_GITHUB_TOKEN', 'COPILOT_MODEL']) delete env[jeton];
const p = spawn(commande, options, { env, stdio: ['ignore', 'inherit', 'inherit'] });
const code = await new Promise((fin) => { p.on('close', fin); p.on('error', (e) => { console.error(e.message); fin(127); }); });
serveur.close();
serveur.closeAllConnections();
rmSync(maison, { recursive: true, force: true, maxRetries: 3 });
process.exitCode = code ?? 1;
