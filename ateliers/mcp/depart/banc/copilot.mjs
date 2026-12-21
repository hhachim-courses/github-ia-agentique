// Le banc d'essai : le vrai Copilot CLI, avec un faux modèle. Ni compte, ni crédit, ni IA.
// Écrit pour la formation « GitHub et IA agentique ». Node 22 ou plus.
//
// Le faux modèle ne réfléchit pas : il demande les appels d'outils du scénario, dans l'ordre, même ceux
// qu'un bon agent éviterait. On voit donc ce que VOS réglages permettent, pas ce qu'un modèle choisirait.
import { execFileSync, spawn, spawnSync } from 'node:child_process';
import { createServer } from 'node:http';
import { appendFileSync, cpSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, dirname, join } from 'node:path';

export const VERSION = '1.0.128';
let chemin;

/** Le dossier du CLI, téléchargé par npx la première fois, gardé dans le cache de npm ensuite. */
function dossierDuCli() {
  const demander = (...c) => execFileSync('npx', ['--yes', `--package=@github/copilot@${VERSION}`, '-c', ...c], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] });
  chemin ??= process.env.COPILOT_CLI || dirname(demander('command -v copilot').trim());
  return chemin;
}

/** Une copie du dépôt courant, commitée : un essai ne salit jamais vos fichiers, et l'agent part d'un état propre. */
export function copier() {
  const parent = realpathSync(mkdtempSync(join(tmpdir(), 'banc-depot-')));
  const dossier = join(parent, 'depot');
  cpSync(process.cwd(), dossier, { recursive: true, filter: (f) => !f.endsWith('node_modules') });
  const git = (...a) => spawnSync('git', ['-c', 'user.name=banc', '-c', 'user.email=banc@exemple.invalid', '-c', 'commit.gpgsign=false', ...a], { cwd: dossier });
  git('add', '-A');
  git('commit', '--quiet', '--no-verify', '--allow-empty', '-m', 'Départ du banc');
  return { dossier, supprimer: () => rmSync(parent, { recursive: true, force: true, maxRetries: 3 }) };
}

/** Affiche les lignes { sujet, quoi, bon, vu }, les écrit dans un fichier et dans le résumé du run ; rouge si l'une est rouge. */
export function publier(lignes, fichier) {
  writeFileSync(fichier, `${JSON.stringify(lignes, null, 2)}\n`);
  for (const l of lignes) console.log(`${l.bon ? '✓' : '✗'} ${l.sujet} : ${l.quoi}   [${l.vu}]`);
  if (process.env.GITHUB_STEP_SUMMARY) {
    appendFileSync(process.env.GITHUB_STEP_SUMMARY, ['| | Sujet | Attendu | Observé |', '|---|---|---|---|',
      ...lignes.map((l) => `| ${l.bon ? '✅' : '❌'} | ${l.sujet} | ${l.quoi} | ${l.vu.replaceAll('|', '/').replaceAll('\n', ' ')} |`), ''].join('\n'));
  }
  process.exitCode = lignes.every((l) => l.bon) ? 0 : 1;
}

/**
 * Lance Copilot CLI une fois.
 *   commande  ce qu'on lance, « copilot » par défaut ; un script du dépôt peut l'appeler à sa façon
 *   options   les options ajoutées à la fin
 *   appels    [{ outil, arguments }] : ce que le faux modèle demande, dans l'ordre
 * Rend les outils proposés au modèle, tous les textes qu'il a reçus, et une réponse par appel
 * (null quand l'outil ne lui était pas proposé : il ne peut même pas le demander).
 */
export async function essayer({ commande = 'copilot', options = [], appels = [], env = {}, dossier = process.cwd() }) {
  const reponses = appels.map(() => null);
  const textes = new Set();
  const outils = new Set();
  let n = 0;
  const serveur = createServer((requete, reponse) => {
    let corps = '';
    requete.on('data', (d) => { corps += d; }).on('end', () => {
      let demande = {};
      try { demande = JSON.parse(corps); } catch { /* requête sans corps */ }
      for (const o of demande.tools ?? []) outils.add(o.function?.name ?? o.name); // un serveur MCP lent arrive après les autres
      for (const m of demande.messages ?? []) {
        const texte = typeof m.content === 'string' ? m.content : JSON.stringify(m.content ?? '');
        if (m.role === 'tool') reponses[Number(m.tool_call_id?.slice(5))] = texte;
        else textes.add(texte);
      }
      while (n < appels.length && !outils.has(appels[n].outil)) n += 1;
      const a = appels[n];
      const delta = a
        ? { role: 'assistant', tool_calls: [{ index: 0, id: `appel${n}`, type: 'function', function: { name: a.outil, arguments: JSON.stringify(a.arguments ?? {}) } }] }
        : { role: 'assistant', content: 'Fin du scénario.' };
      n += 1;
      const morceau = (d, fin) => `data: ${JSON.stringify({
        id: 'x', object: 'chat.completion.chunk', model: 'faux',
        choices: [{ index: 0, delta: d, finish_reason: fin }],
        usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 },
      })}\n\n`;
      reponse.setHeader('content-type', 'text/event-stream');
      reponse.end(`${morceau(delta, null)}${morceau({}, a ? 'tool_calls' : 'stop')}data: [DONE]\n\n`);
    });
  });
  await new Promise((pret) => { serveur.listen(0, '127.0.0.1', pret); });
  const maison = mkdtempSync(join(tmpdir(), 'banc-')); // ni vos réglages ni vos sessions ne servent
  const p = spawn(commande, ['-p', 'Essai du banc.', '--trust-folder', '--disable-builtin-mcps', '--no-auto-update', ...options], {
    cwd: dossier,
    stdio: ['ignore', 'pipe', 'pipe'],
    env: {
      ...process.env, PATH: `${dossierDuCli()}${delimiter}${process.env.PATH}`, COPILOT_HOME: maison,
      COPILOT_OFFLINE: 'true', COPILOT_MODEL: 'faux', COPILOT_PROVIDER_BASE_URL: `http://127.0.0.1:${serveur.address().port}/v1`,
      COPILOT_PROVIDER_MAX_PROMPT_TOKENS: '100000', COPILOT_PROVIDER_MAX_OUTPUT_TOKENS: '1000', ...env,
    },
  });
  let sortie = '';
  for (const flux of [p.stdout, p.stderr]) flux.on('data', (d) => { sortie += d; });
  const code = await new Promise((fin) => { p.on('close', fin); p.on('error', (e) => { sortie += e.message; fin(127); }); });
  serveur.close();
  serveur.closeAllConnections();
  rmSync(maison, { recursive: true, force: true, maxRetries: 3 });
  return { outils: [...outils], textes: [...textes].join('\n'), reponses, sortie, code };
}
