// **A volta do objecto, de ponta a ponta, contra a de Python** (20/12/2026, passo 2b.2 da Decisão 9
// no `docs/02`). O `teste-volta.mjs` do `worker/ficha` prova que a função `volta` escreve o mesmo que
// o `cli aovivo`; isto prova que o **objecto** a usa bem: que lê do balde, pede à APL pelo `fetch`,
// descodifica o Windows-1252, escreve no balde o que mudou, guarda a lista do que escreveu, e deixa no
// `/estado` a mesma medida. Corre o `Raspador` verdadeiro do `src/index.js`, com um balde, um
// armazenamento e uma APL de mentira, sobre os casos de `data-samples/voltas-esperadas/`.
//
// O `cloudflare:workers` não existe fora da Cloudflare: um gancho de módulos do Node troca-o por uma
// classe vazia. Não há esbuild nem miniflare neste projecto, e não fazem falta para isto.
//
//     cd worker/ficha && npm ci && cd ../raspador && node teste-objecto.mjs
import { registerHooks } from 'node:module';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import assert from 'node:assert/strict';

registerHooks({
  resolve(especificador, contexto, seguinte) {
    if (especificador === 'cloudflare:workers') {
      return { shortCircuit: true,
        url: 'data:text/javascript,export class DurableObject { constructor(ctx, env) { this.ctx = ctx; this.env = env; } }' };
    }
    return seguinte(especificador, contexto);
  },
});
const { Raspador } = await import('./src/index.js');
const { PREFIXO_DADOS } = await import('./src/regras.js');

const raiz = new URL('../../', import.meta.url).pathname;
const pasta = join(raiz, 'data-samples/voltas-esperadas');
const UNICODE_PARA_CP1252 = new Map(Array.from({ length: 32 }, (_, i) => 0x80 + i)
  .map((b) => [new TextDecoder('windows-1252').decode(new Uint8Array([b])).codePointAt(0), b]));

/** a página como a APL a manda: os bytes em Windows-1252, com as trocas do caso */
function bytesDaPagina(p) {
  let html = new TextDecoder('windows-1252').decode(readFileSync(join(raiz, 'data-samples/paginas', p.amostra)));
  for (const [antes, depois] of p.trocas || []) html = html.replaceAll(antes, depois);
  return Uint8Array.from(html, (ch) => {
    const c = ch.codePointAt(0);
    return c < 0x80 || (c >= 0xa0 && c < 0x100) ? c : UNICODE_PARA_CP1252.get(c) ?? 0x3f;
  });
}

function objecto(caso, objectoEnv, contentor = { running: false, destroy: async () => undefined }, pendentes = []) {
  const guardado = new Map();
  const balde = new Map(Object.entries(caso.antes).map(([k, v]) => [`${PREFIXO_DADOS}/${k}`, v]));
  const postos = {};
  const ctx = {
    storage: {
      get: async (k) => structuredClone(guardado.get(k)),
      put: async (k, v) => void guardado.set(k, structuredClone(v)),
      delete: async (k) => void guardado.delete(k),
      deleteAll: async () => void guardado.clear(),
      getAlarm: async () => null, setAlarm: async () => undefined,
    },
    container: contentor,
    blockConcurrencyWhile: (fn) => fn(),
    waitUntil: (p) => void pendentes.push(p),
  };
  const env = {
    OBJECTO: objectoEnv,
    BALDE: {
      get: async (k) => (balde.has(k) ? { text: async () => balde.get(k) } : null),
      _chaves: () => balde.keys(),
      put: async (k, v, o) => {
        assert.equal(o?.httpMetadata?.contentType, 'application/json; charset=utf-8', `o tipo de ${k}`);
        balde.set(k, v);
        postos[k.slice(PREFIXO_DADOS.length + 1)] = v;
      },
    },
  };
  return { r: new Raspador(ctx, env), guardado, postos };
}

const pedidos = [];
globalThis.fetch = async (url, init) => {
  const id = /partido\.asp\?id=(\d+)$/.exec(String(url))?.[1];
  assert.ok(id, `só se pede a ficha: ${url}`);
  assert.match(init.headers['User-Agent'], /^hoqueiAPP\/0\.1 \(\+https:\/\/hoquei\.pages\.dev\)$/);
  pedidos.push(Number(id));
  const p = globalThis.casoActual.paginas[id];
  if (!p) return new Response('', { status: 404 });
  if (p.falha === 'rede') throw new TypeError('fetch failed');
  if (p.falha !== undefined) return new Response('', { status: Number(p.falha) });
  return new Response(bytesDaPagina(p));
};
// o espaçamento entre pedidos é a sério no objecto; aqui não se espera por ele. Os tempos longos — o
// tecto da volta (120 s) e o encravamento do ensaio (420 s) — correm mil vezes mais depressa, para o
// tecto se poder ver a disparar
const setTimeoutVerdadeiro = globalThis.setTimeout;
globalThis.setTimeout = (fn, ms = 0) => (ms >= 60000 ? setTimeoutVerdadeiro(fn, ms / 1000) : (fn(), 0));
const agoraVerdadeiro = Date.now;

const casos = readdirSync(pasta).filter((f) => f.endsWith('.json')).sort();
let falhas = 0;
console.log(`a volta do objecto, de ponta a ponta, contra a de Python (${casos.length} casos)`);
for (const f of casos) {
  const c = JSON.parse(readFileSync(join(pasta, f), 'utf8'));
  globalThis.casoActual = c;
  pedidos.length = 0;
  Date.now = () => Date.parse(c.agora);
  const erros = [];
  try {
    // sem `so_jogos`, o caso correu sobre os jogos todos da agenda, sem o `--todos` (que lê mesmo os
    // que não estão na janela): é o DEV com a lista inteira do plano
    const { r, guardado, postos } = objecto(c, 'dev');
    guardado.set('voltas_do_objecto', c.opcoes.ronda - 1);
    const jogos = c.opcoes.so_jogos ?? JSON.parse(c.antes['agenda.json']).jogos.map((j) => j.id);
    await r.voltaNoObjecto(jogos);
    // só conta o que mudou: reescrever o calendário com o mesmo texto não é diferença
    const mudados = Object.fromEntries(Object.entries(postos).filter(([k, v]) => c.antes[k] !== v));
    for (const k of new Set([...Object.keys(mudados), ...Object.keys(c.depois)])) {
      if (!(k in mudados)) erros.push(`${k}: o Python escreveu, o objecto não`);
      else if (!(k in c.depois)) erros.push(`${k}: o objecto escreveu, o Python não`);
      else if (mudados[k] !== c.depois[k]) erros.push(`${k}: texto diferente`);
    }
    const lista = guardado.get('do_objecto') ?? [];
    for (const k of Object.keys(postos)) if (!lista.includes(k)) erros.push(`${k} escrito e fora da lista do objecto`);
    const p = guardado.get('progresso');
    const num = (s) => String(s ?? '').split(',').filter(Boolean).map(Number);
    if (!p) erros.push('não ficou progresso no /estado');
    else {
      if (JSON.stringify(p.lidos) !== JSON.stringify(num(c.linhas.lidos))) erros.push(`lidos ${p.lidos} ≠ ${c.linhas.lidos}`);
      if (JSON.stringify(p.por_ler) !== JSON.stringify(num(c.linhas.por_ler))) erros.push(`por_ler ${p.por_ler} ≠ ${c.linhas.por_ler}`);
      if (p.a_decorrer !== Number(c.linhas.a_decorrer)) erros.push(`a_decorrer ${p.a_decorrer} ≠ ${c.linhas.a_decorrer}`);
      if (p.volta !== c.opcoes.ronda) erros.push(`volta ${p.volta} ≠ ${c.opcoes.ronda}`);
      for (const i of p.por_ler) if (!p.motivos?.[i]) erros.push(`a ficha ${i} ficou por ler sem motivo`);
    }
    const bloco = guardado.get('ultimo');
    if (bloco?.modo !== 'voltas' || bloco.pedidos !== pedidos.length) {
      erros.push(`o bloco conta ${bloco?.pedidos} pedidos, e a APL recebeu ${pedidos.length}`);
    }
  } catch (e) {
    erros.push(`rebentou: ${e?.stack ?? e}`);
  }
  if (erros.length) {
    falhas++;
    console.log(`  DIFERENTE ${f} — ${c.descricao}`);
    for (const e of erros) console.log(`       ${e}`);
  } else console.log(`  igual  ${f}`);
}

// **O fecho, de ponta a ponta** (passo 2b.3): a volta vê o 1001 acabar, o objecto lança o fecho
// (num contentor de mentira, que responde com a linha que o Python escreveria), guarda os remendos, e
// a volta seguinte aplica-os ao calendário no balde — sem perder o resultado que a volta escreveu.
{
  const c = JSON.parse(readFileSync(join(pasta, '05-terminou.json'), 'utf8'));
  globalThis.casoActual = c;
  Date.now = () => Date.parse(c.agora);
  const erros = [];
  const comandos = [];
  const linha = JSON.stringify({ fecho: { codigo: 0, provas: [50], fichas: [], enviados: ['scorers/50.json'], por_enviar: [],
    concluidos: [], segundos: 12.5 } }).replace('"concluidos"',
    '"remendos": {"comp/50.json": {"classificacao": [{"grupo": "A", "linhas": [{"equipa": "X", "racio": 0.0}]}]}}, "concluidos"');
  const bytes = (t) => new TextEncoder().encode(t);
  const contentor = {
    running: false, images: { base: 'imagem' },
    start() { this.running = true; }, setInactivityTimeout: async () => undefined, monitor: async () => undefined,
    exec: async (cmd) => { comandos.push(cmd.join(' ')); return { output: async () => ({ exitCode: 0, stdout: bytes(`aviso\n${linha}\n`), stderr: bytes('') }) }; },
    destroy: async function () { this.running = false; },
  };
  const pendentes = [];
  const { r, guardado } = objecto(c, 'dev', contentor, pendentes);
  guardado.set('voltas_do_objecto', c.opcoes.ronda - 1);
  // a volta anterior viu o 1001 a decorrer
  guardado.set('fecho', { vistos: [1001, 1002], ja: [], fins: {}, tentativas: {}, concluidos: [], provas: [], acabados: [], em_curso: null });
  const jogos = JSON.parse(c.antes['agenda.json']).jogos.map((j) => j.id);
  try {
    await r.voltaNoObjecto(jogos, false);
    await Promise.all(pendentes);
    if (!comandos.length || !/fecho --provas 50 --fichas {2}--acabados 1001/.test(comandos[0])) erros.push(`o fecho não se lançou como devia: ${comandos[0]}`);
    if ((guardado.get('remendos') ?? []).length !== 1) erros.push('os remendos não ficaram guardados');
    if (guardado.get('fecho')?.em_curso) erros.push('o fecho ficou em curso depois de acabar');
    if (guardado.get('ultimo_fecho')?.erro) erros.push(`o fecho deu erro: ${guardado.get('ultimo_fecho').erro}`);
    if (!(guardado.get('do_objecto') ?? []).includes('scorers/50.json')) erros.push('os marcadores enviados pelo fecho não entraram na lista');
    if (contentor.running) erros.push('o contentor do fecho ficou de pé');
    // a volta seguinte aplica-os
    await r.voltaNoObjecto(jogos, false);
    const texto = await r.env.BALDE.get(`${PREFIXO_DADOS}/comp/50.json`).then((o) => o.text());
    if (!texto.includes('"racio": 0.0')) erros.push('o remendo não chegou ao calendário, ou perdeu o decimal');
    if (texto !== c.depois['comp/50.json'].replace(/"classificacao": \[[\s\S]*?\n \]/, () => '"classificacao": [\n  {\n   "grupo": "A",\n   "linhas": [\n    {\n     "equipa": "X",\n     "racio": 0.0\n    }\n   ]\n  }\n ]')) {
      erros.push('o calendário não é o da volta com a tabela do fecho por cima');
    }
    if ((guardado.get('remendos') ?? []).length) erros.push('os remendos ficaram por aplicar');
  } catch (e) {
    erros.push(`rebentou: ${e?.stack ?? e}`);
  }
  if (erros.length) {
    falhas++;
    console.log('  DIFERENTE o fecho de ponta a ponta');
    for (const e of erros) console.log(`       ${e}`);
  } else console.log('  igual  o fecho de ponta a ponta: lançado, remendado, e o resultado da volta fica');
}

// **Os reinícios que não eram** (21/12/2026): 377 em 382 voltas, porque a Cloudflare descarrega o
// objecto entre duas voltas. Cada volta corre numa instância nova, como em produção correria; só a
// volta que outra instância deixou a meio conta.
{
  const c = JSON.parse(readFileSync(join(pasta, '02-nada-mudou.json'), 'utf8'));
  globalThis.casoActual = c;
  Date.now = () => Date.parse(c.agora);
  const jogos = JSON.parse(c.antes['agenda.json']).jogos.map((j) => j.id);
  const erros = [];
  const { r, guardado } = objecto(c, 'dev');
  guardado.set('voltas_do_objecto', c.opcoes.ronda - 1);
  guardado.set('ultimo', { tarefa: 'aovivo', modo: 'voltas', estado: 'a correr', inicio: '2026-12-21T19:30:00Z', objecto: 'primeira' });
  try {
    for (const arranque of ['segunda', 'terceira', 'quarta']) {
      r.arranque = arranque;
      await r.voltaNoObjecto(jogos, false);
    }
    const ditos = (guardado.get('erros') ?? []).filter((x) => /reinici/.test(x.erro));
    if (ditos.length) erros.push(`três voltas em três instâncias deram ${ditos.length} erro(s) de reinício`);
    if (guardado.get('ultimo')?.reinicios) erros.push(`contou ${guardado.get('ultimo').reinicios} reinício(s)`);
    // e a volta que ficou a meio noutra instância conta, uma vez
    guardado.set('volta_em_curso', { inicio: '2026-12-21T21:00:00.000Z', objecto: 'quarta', jogos, no_objecto: true });
    r.arranque = 'quinta';
    await r.voltaNoObjecto(jogos, false);
    const agora = (guardado.get('erros') ?? []).filter((x) => /não acabou/.test(x.erro));
    if (agora.length !== 1) erros.push(`a volta deixada a meio deu ${agora.length} erro(s), e devia dar 1`);
    if (guardado.get('ultimo')?.reinicios !== 1) erros.push(`a volta deixada a meio contou ${guardado.get('ultimo')?.reinicios} reinício(s)`);
  } catch (e) {
    erros.push(`rebentou: ${e?.stack ?? e}`);
  }
  if (erros.length) {
    falhas++;
    console.log('  DIFERENTE os reinícios do objecto');
    for (const e of erros) console.log(`       ${e}`);
  } else console.log('  igual  os reinícios do objecto: uma instância nova por volta não é erro; a volta deixada a meio é');
}

// **O ensaio de avarias com as voltas dentro do objecto** (22/12/2026): semeia os ficheiros soltos
// debaixo do prefixo dele sem tocar nos do DEV, segue os jogos com a APL simulada sem um único `fetch`,
// o R2 a recusar deixa o ficheiro por enviar, o fecho leva a configuração do ensaio, um fecho que falha
// repete-se, e uma leitura do R2 que encrava é abandonada no tecto.
{
  const c = JSON.parse(readFileSync(join(pasta, '05-terminou.json'), 'utf8'));
  const erros = [];
  const T = Date.parse('2026-12-22T10:00:00Z');
  const config = { t0: new Date(T).toISOString(), no_objecto: true, intervalo: 1,
    jogos: [{ id: 1001, inicio: new Date(T + 3 * 60000).toISOString(), duracao_min: 10 },
      { id: 1002, inicio: new Date(T + 3 * 60000).toISOString(), duracao_min: 10 }],
    avarias: [{ nome: 'F4', tipo: 'r2_falha', de_min: 4, ate_min: 5, limite_s: 135, jogo: 1002, chave: 'match/1002.json' },
      { nome: 'F8', tipo: 'r2_encrava', de_min: 16, segundos: 420, limite_s: 240 }] };
  const prefixo = `ensaio-avarias/2026-12-22T1000/${PREFIXO_DADOS}/`;
  const envs = [];
  let execs = 0;
  const contentor = {
    running: false, images: { base: 'imagem' },
    start() { this.running = true; }, setInactivityTimeout: async () => undefined, monitor: async () => undefined,
    exec: async (cmd, o) => {
      envs.push(o.env);
      execs += 1;
      // o primeiro fecho morre com o contentor destruído (o F6 do ensaio): o `exec` recusa as 120
      // tentativas do `tentar`; o segundo fecho corre
      if (execs <= 120) throw new Error('Container is not running');
      const linha = JSON.stringify({ fecho: { codigo: 0, provas: [50], fichas: [], enviados: [], por_enviar: [], concluidos: [], segundos: 3 } });
      return { output: async () => ({ exitCode: 0, stdout: new TextEncoder().encode(`${linha}\n`), stderr: new Uint8Array() }) };
    },
    destroy: async function () { this.running = false; },
  };
  const pendentes = [];
  const fetchAntes = globalThis.fetch;
  let fetches = 0;
  globalThis.fetch = async (url) => { fetches += 1; throw new Error(`o ensaio pediu à rede: ${url}`); };
  try {
    Date.now = () => T;
    const { r, guardado } = objecto(c, 'dev', contentor, pendentes);
    r.env.CHAVE_RONDAS = 'chave-da-consola';
    const doDev = await r.env.BALDE.get(`${PREFIXO_DADOS}/agenda.json`).then((o) => o.text());
    const inicio = await r.comecarEnsaio(config);
    if (inicio.erro) throw new Error(inicio.erro);
    if (inicio.semeado?.jogos !== 2) erros.push(`semeou ${inicio.semeado?.jogos} jogos`);
    const agenda = JSON.parse(await r.env.BALDE.get(`${prefixo}agenda.json`).then((o) => o.text()));
    const j1 = agenda.jogos.find((j) => j.id === 1001);
    if (j1.data !== '2026-12-22' || j1.hora !== '10:03' || j1.gc !== null) erros.push(`o 1001 semeado ficou ${JSON.stringify(j1)}`);
    if (await r.env.BALDE.get(`${PREFIXO_DADOS}/agenda.json`).then((o) => o.text()) !== doDev) erros.push('a agenda do DEV mudou');
    if (await r.env.BALDE.get(`${prefixo}match/1001.json`)) erros.push('a ficha do 1001 foi copiada, e cada jogo começa sem ela');
    const volta = async (min) => { Date.now = () => T + min * 60000; await r.voltaNoObjecto([1001, 1002], min === 3.5); await Promise.all(pendentes.splice(0)); };
    await volta(3.5);
    await volta(4.5);
    const reg = guardado.get('registo') ?? [];
    if (!reg.at(-1)?.por_enviar?.some((k) => k.endsWith('match/1002.json'))) erros.push(`o R2 a recusar não deixou o 1002 por enviar: ${JSON.stringify(reg.at(-1))}`);
    await volta(5.5);
    const f2 = await r.env.BALDE.get(`${prefixo}match/1002.json`);
    if (!f2) erros.push('o 1002 não chegou ao balde do ensaio depois do F4');
    else if (!/2ª Parte|1ª Parte|Intervalo/.test(await f2.text())) erros.push('a ficha do 1002 não é a simulada');
    // o fim dos jogos: o fecho lança-se, morre, e repete-se na volta seguinte
    await volta(13.5);
    await volta(14);
    if (execs !== 121) erros.push(`o exec do fecho foi chamado ${execs} vez(es): 120 recusas e uma que corre`);
    if (!envs.every((e) => e.ENSAIO_AVARIAS && /\/ensaio-avarias$/.test(e.WORKER))) erros.push('o fecho do ensaio não levou a configuração nem a instância dele');
    if (!(guardado.get('erros') ?? []).some((e) => /não correu/.test(e.erro))) erros.push('o fecho que morreu não ficou nos erros');
    if (guardado.get('fecho')?.provas?.length) erros.push(`ficaram provas por fechar: ${guardado.get('fecho').provas}`);
    // uma leitura do R2 que encrava: o tecto abandona a volta
    const t0 = performance.now();
    await volta(16.2);
    if (!(guardado.get('erros') ?? []).some((e) => /passou dos 120 s/.test(e.erro))) erros.push('a volta encravada não foi abandonada no tecto');
    // o tecto, a mil vezes, é 0,12 s; o encravamento, 0,42 s — a volta tem de sair antes deste
    if (performance.now() - t0 > 400) erros.push(`o tecto não disparou a tempo (${Math.round(performance.now() - t0)} ms)`);
    if (guardado.get('volta_em_curso')) erros.push('a volta abandonada ficou marcada como em curso');
    // nem à consola: os pedidos simulados pareceriam pedidos à APL (a chave da consola está posta)
    if (fetches) erros.push(`o ensaio fez ${fetches} pedido(s) à rede`);
    // as avarias da plataforma ficam registadas ao chegar ao objecto, e o relatório leva-as
    // (28/12/2026); uma desconhecida não fica
    const destruida = await r.avaria('destruir');
    if (destruida.feito !== 'destruir') erros.push(`o destruir respondeu ${JSON.stringify(destruida)}`);
    if (!(await r.avaria('nada')).erro) erros.push('uma avaria desconhecida não deu erro');
    const recebidas = guardado.get('plataforma') ?? [];
    if (recebidas.length !== 1 || recebidas[0].tipo !== 'destruir' || !recebidas[0].em) erros.push(`as avarias recebidas ficaram ${JSON.stringify(recebidas)}`);
    if ((await r.relatorioDoEnsaio()).plataforma?.[0]?.tipo !== 'destruir') erros.push('o relatório não leva as avarias recebidas');
    if ([...r.env.BALDE._chaves()].some((k) => k.startsWith(PREFIXO_DADOS) && /match\/100[12]/.test(k) && k !== `${PREFIXO_DADOS}/match/1001.json` && k !== `${PREFIXO_DADOS}/match/1002.json`)) erros.push('o ensaio escreveu fora do prefixo dele');
  } catch (e) {
    erros.push(`rebentou: ${e?.stack ?? e}`);
  } finally {
    globalThis.fetch = fetchAntes;
  }
  if (erros.length) {
    falhas++;
    console.log('  DIFERENTE o ensaio com as voltas no objecto');
    for (const e of erros) console.log(`       ${e}`);
  } else console.log('  igual  o ensaio com as voltas no objecto: semeado à parte, sem rede, R2 a recusar, fecho repetido, tecto, avarias recebidas');
}

Date.now = agoraVerdadeiro;
if (falhas) { console.log(`\n${falhas} caso(s) diferente(s)`); process.exit(1); }
console.log('\ntudo igual');
