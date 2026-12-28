import { AMBIENTES, ANTES_MS, ERRO_MAX, PULSO_MS, TAREFAS, ambiente, autorizado, corridaPerdida, decidir, erroDaVolta, fimDaCorrida, fimPeloAviso, reinicioDoObjecto, voltaInterrompida, fimDoExec, juntarTerminados, medidaDoEnsaio, planoDaCorrida, planoDaRonda, planoValido, resumoDaCorrida, vigiar, corridaParada, corridaMorta, VIGIA_MS, faltaPlano,
  CORRIDA_CURTA_MS, ENSAIO_AVARIAS, ambienteDaTarefa, ensaioValido, linhaDoRegisto, pausaAntesDeRelancar, veredictoDoEnsaio,
  juntarAoObjecto, medidaDoObjecto, registoDoObjecto, resultadoDoObjecto, tirarDoObjecto, REGISTO_OBJECTO_MS,
  despertarDepoisDe, FICHAS_MS, VOLTA_MS, VOLTA_OCUPADA, OCUPADA_REPETE_MS, depoisDeOcupada, despertadorPerdido, blocoDeVoltas, fimDoBloco, primeiraDoBloco, proximaVolta, resultadoDaVolta } from './src/regras.js';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { aplicarRemendo, juntarRemendos, remendoEmTexto } from './src/remendos.js';
import { lerJson } from '../ficha/src/pyjson.js';
import { FECHO_REPETICOES, FECHO_TECTO_S, FICHA_CADA_MS, depoisDoFecho, fechoPorFazer, planoDoFecho } from './src/regras.js';
import { PONTEIRO_DO_ENSAIO, baldeDoEnsaio, estadoDoJogo, fichaSimulada, fonteDoEnsaio, paginaSimulada, ponteiroDoEnsaio, prefixoDoEnsaio,
  semearAgenda, semearCalendario } from './src/ensaio.js';
import { PONTEIRO_DO_ENSAIO as PONTEIRO_DO_SITE, chaveNoEnsaio } from '../../web/src/lib/v1.js';

let falhas = 0;
const t = async (nome, fn) => {
  try { await fn(); console.log(`  ok   ${nome}`); }
  catch (e) { falhas++; console.log(`  FALHA ${nome}\n       ${e.message}`); }
};

console.log('o Worker do contentor');

await t('só a chave certa lança o contentor', async () => {
  assert.equal(await autorizado('Bearer segredo', 'segredo'), true);
  assert.equal(await autorizado('Bearer segredO', 'segredo'), false);
  assert.equal(await autorizado('segredo', 'segredo'), false);
  assert.equal(await autorizado(null, 'segredo'), false);
});

await t('sem chave configurada no Worker, ninguém entra — nem quem mande uma vazia', async () => {
  assert.equal(await autorizado('Bearer ', ''), false);
  assert.equal(await autorizado('Bearer x', undefined), false);
});

await t('o fim de uma corrida: código 0, código do erro, ou nenhum', () => {
  const i = '2026-12-03T23:00:00.000Z', f = '2026-12-03T23:01:40.000Z';
  assert.deepEqual(fimDaCorrida(i, f, undefined), { estado: 'acabou', codigo: 0, inicio: i, fim: f, segundos: 100 });
  const e = Object.assign(new Error('saiu com 1'), { exitCode: 1 });
  assert.equal(fimDaCorrida(i, f, e).codigo, 1);
  assert.equal(fimDaCorrida(i, f, e).estado, 'falhou');
  assert.equal(fimDaCorrida(i, f, new Error('morreu')).codigo, null);
});

await t('a medida do ensaio é a última linha JSON que ele escreve', () => {
  const linha = '{"codigo": 0, "pedidos_que_faria": 300, "cpu_s": 6.9}';
  assert.deepEqual(medidaDoEnsaio(`aviso qualquer\n${linha}\n`), JSON.parse(linha));
  assert.deepEqual(medidaDoEnsaio('{"ronda": {"codigo": 0}}\n'), { ronda: { codigo: 0 } });
  assert.equal(medidaDoEnsaio('[1]\nnada'), null);
  assert.equal(medidaDoEnsaio(''), null);
  assert.equal(medidaDoEnsaio(undefined), null);
});

await t('o fim de um exec: a medida sempre, e o que disse só quando falha', () => {
  const i = '2026-12-04T00:14:15.000Z', f = '2026-12-04T00:14:24.000Z';
  const bem = fimDoExec(i, f, { exitCode: 0, stdout: '{"pedidos_que_faria": 300}', stderr: 'ruído' });
  assert.equal(bem.estado, 'acabou');
  assert.equal(bem.medida.pedidos_que_faria, 300);
  assert.equal('saida' in bem, false);
  const mal = fimDoExec(i, f, { exitCode: 2, stdout: '', stderr: 'Traceback' });
  assert.equal(mal.estado, 'falhou');
  assert.equal(mal.codigo, 2);
  assert.equal(mal.medida, null);
  assert.equal(mal.saida, 'Traceback');
});

await t('só a ronda abre a internet, e o DEV escreve no balde de testes e em mais nenhum', () => {
  assert.equal(TAREFAS.ensaio.internet, false);
  assert.equal(TAREFAS.ronda.internet, true);
  const env = { OBJECTO: 'dev', R2_CONTA: 'c', R2_CHAVE_ID: 'i', R2_CHAVE_SEGREDO: 's', CHAVE_RONDAS: 'k' };
  const a = TAREFAS.ronda.ambiente(env);
  assert.equal(a.R2_BALDE, 'ok4sticks-dados-testes');
  assert.equal(a.ORIGEM_RONDA, 'testes');
  assert.equal(a.R2_CHAVE_ID, 'i');
  // o ensaio não leva chave nenhuma
  assert.equal(Object.keys(TAREFAS.ensaio.ambiente(env)).some((k) => /CHAVE|R2_/.test(k)), false);
});

const DEV = { OBJECTO: 'dev' };
const PRODUCAO = { OBJECTO: 'producao' };

await t('no DEV o ao vivo segue só os jogos escolhidos, a meio ritmo, e leva a chave para avisar o Worker', () => {
  assert.deepEqual(TAREFAS.aovivo.comando({ jogos: [7, 8] }, DEV).slice(-4), ['--jogos', '7,8', '--intervalo', '2']);
  const a = TAREFAS.aovivo.ambiente({ ...DEV, CHAVE: 'k' });
  assert.equal(a.CHAVE, 'k');
  assert.equal(a.R2_BALDE, 'ok4sticks-dados-testes');
  assert.equal(a.WORKER, 'https://ok4sticks-raspador-dev.torneiopa.workers.dev');
  // horas de vida, e não os 30 min do ensaio
  assert.ok(TAREFAS.aovivo.tecto >= 5 * 3600 && TAREFAS.ensaio.tecto <= 1800);
});

await t('o plano: só jogos com id e hora, e no máximo 20', () => {
  assert.deepEqual(planoValido({ jogos: [{ id: '9', inicio: '2026-12-05T15:00:00Z' }] }),
    [{ id: 9, inicio: '2026-12-05T15:00:00.000Z' }]);
  assert.throws(() => planoValido({ jogos: [] }));
  assert.throws(() => planoValido({ jogos: [{ id: 9 }] }));
  assert.throws(() => planoValido({ jogos: [{ id: -1, inicio: '2026-12-05T15:00:00Z' }] }));
  assert.throws(() => planoValido({ jogos: Array.from({ length: 21 }, (_, i) => ({ id: i + 1, inicio: '2026-12-05T15:00:00Z' })) }));
});

await t('o despertador: acorda 30 min antes, lança na janela, e acaba quando tudo terminou', () => {
  const h = (hhmm, dia = '05') => Date.parse(`2026-12-${dia}T${hhmm}:00Z`);
  const jogos = [{ id: 1, inicio: '2026-12-05T15:00:00Z' }, { id: 2, inicio: '2026-12-06T16:30:00Z' }];
  // de manhã: nada a lançar, acorda às 14:30
  assert.deepEqual(decidir(jogos, [], h('09:00')), { lancar: null, acordar: h('15:00') - ANTES_MS });
  // às 14:35: lança os dois que não terminaram — o `cli aovivo` só segue os de hoje
  assert.deepEqual(decidir(jogos, [], h('14:35')), { lancar: [1, 2], acordar: h('14:35') + PULSO_MS });
  // o de sábado terminou: dorme até domingo às 16:00
  assert.deepEqual(decidir(jogos, [1], h('17:00')), { lancar: null, acordar: h('16:30', '06') - ANTES_MS });
  // sábado à noite, mesmo sem a notícia do fim, a janela de 3 h fechou: dorme até domingo
  assert.equal(decidir(jogos, [], h('18:01')).lancar, null);
  // tudo terminado: o plano acabou
  assert.deepEqual(decidir(jogos, [1, 2], h('19:00', '06')), { lancar: null, acordar: null });
});


await t('modo automático: a ronda da noite pede o --noite, e o ao vivo o --rondas', () => {
  assert.deepEqual(TAREFAS.ronda.comando().slice(-1), ['ronda']);
  assert.deepEqual(TAREFAS.ronda.comando({ noite: true }).slice(-2), ['ronda', '--noite']);
  assert.equal(TAREFAS.aovivo.comando({ jogos: [1, 2] }, DEV).includes('--rondas'), false);
  assert.deepEqual(TAREFAS.aovivo.comando({ jogos: [1, 2], rondas: true }, DEV).slice(-3), ['--intervalo', '2', '--rondas']);
});

await t('o plano da ronda: lista vazia vale, sem plano fica o que havia', () => {
  assert.equal(planoDaRonda({ ronda: { codigo: 0 } }), null);
  assert.equal(planoDaRonda(null), null);
  assert.deepEqual(planoDaRonda({ ronda: { plano: [] } }), []);
  assert.deepEqual(planoDaRonda({ ronda: { plano: [
    { id: 5, inicio: '2026-12-06T14:00:00+00:00' }, { id: 'x', inicio: 'amanhã' }, { id: 6 }] } }),
  [{ id: 5, inicio: '2026-12-06T14:00:00.000Z' }]);
});

await t('os terminados acumulam-se de corrida para corrida', () => {
  // o piloto: a das 15:00 deixou [10100]; a das 20:00, sem ele, os da manhã e os da noite
  assert.deepEqual(juntarTerminados([10100], [10031, 10058, 10176]), [10031, 10058, 10100, 10176]);
  assert.deepEqual(juntarTerminados(undefined, [3, 3, 1]), [1, 3]);
  assert.deepEqual(juntarTerminados([2], undefined), [2]);
});

await t('o histórico guarda pedidos e memória de cada corrida', () => {
  const r = { estado: 'acabou', codigo: 0, inicio: 'i', fim: 'f',
    medida: { aovivo: { pedidos: 175, por_tipo: { ficha: 174 }, memoria_pico_mib: 182.1, voltas: 184, rondas_depois_dos_jogos: 1 } } };
  assert.deepEqual(resumoDaCorrida('aovivo', r), { tarefa: 'aovivo', inicio: 'i', fim: 'f', estado: 'acabou', codigo: 0,
    pedidos: 175, por_tipo: { ficha: 174 }, memoria_pico_mib: 182.1, voltas: 184, rondas_depois_dos_jogos: 1 });
  assert.equal(resumoDaCorrida('ronda', { estado: 'falhou', medida: null }).pedidos, null);
  assert.equal(resumoDaCorrida('ronda', { medida: { ronda: { plano: [{}, {}] } } }).jogos_no_plano, 2);
});

await t('16/12: o erro de uma corrida vai para o histórico, e não só para o ultimo', () => {
  const r = { estado: 'falhou', codigo: 1, inicio: 'i', fim: 'f', saida: 'Traceback\n  ...\nRuntimeError: x\n',
    medida: { aovivo: { codigo: 1, erro: 'RuntimeError: falhou: partido.asp', onde: 'fonte.py:77 em _obter',
      fim: '10 voltas seguidas a falhar', falhas: 10, pedidos: 110 } } };
  const h = resumoDaCorrida('aovivo', r);
  assert.equal(h.erro, 'RuntimeError: falhou: partido.asp');
  assert.equal(h.onde, 'fonte.py:77 em _obter');
  assert.equal(h.motivo, '10 voltas seguidas a falhar');
  assert.equal(h.falhas, 10);
  // sem linha de medida (o processo morreu), fica a última linha do stderr
  assert.equal(resumoDaCorrida('aovivo', { estado: 'falhou', saida: r.saida, medida: null }).erro, 'RuntimeError: x');
  assert.equal(resumoDaCorrida('ronda', { estado: 'falhou', erro: 'x'.repeat(900) }).erro.length, ERRO_MAX);
});

await t('16/12: uma corrida que acabou sem registo fica no histórico com o último aviso', () => {
  assert.equal(corridaPerdida({ estado: 'acabou', inicio: 'a' }, {}), null);
  const p = corridaPerdida({ estado: 'a correr', tarefa: 'aovivo', inicio: '2026-12-16T21:16:54Z' },
    { volta: 180, em: '2026-12-16T22:46:50Z', erro: 'OSError: R2', fim: '10 voltas seguidas a falhar', codigo: 1 });
  assert.equal(p.estado, 'sem registo do fim');
  assert.equal(p.fim, '2026-12-16T22:46:50Z');
  assert.equal(p.voltas, 180);
  assert.equal(p.erro, 'OSError: R2');
  // um aviso mais velho do que a corrida é da anterior, e não conta
  const velho = corridaPerdida({ estado: 'a correr', tarefa: 'aovivo', inicio: '2026-12-16T21:16:54Z' },
    { volta: 9, em: '2026-12-16T21:00:00Z' });
  assert.equal(velho.fim, null);
  assert.match(velho.erro, /não recebeu o fim do exec/);
});

await t('16/12: as voltas que falham ficam na lista de erros; o aviso final não se repete', () => {
  assert.deepEqual(erroDaVolta({ volta: 12, erro: 'E', onde: 'x.py:1 em f', falhas_seguidas: 1 }, 'agora'),
    { em: 'agora', volta: 12, erro: 'E', onde: 'x.py:1 em f', falhas_seguidas: 1 });
  assert.equal(erroDaVolta({ volta: 12, codigo: 0 }, 'agora'), null);
  assert.equal(erroDaVolta({ voltas: 30, erro: 'E', fim: '10 voltas seguidas a falhar' }, 'agora'), null);
});


await t('em produção: o balde de produção, a origem producao, todos os jogos a um pedido por segundo', () => {
  const a = TAREFAS.aovivo.ambiente({ ...PRODUCAO, CHAVE: 'k' });
  assert.equal(a.R2_BALDE, 'ok4sticks-dados');
  assert.equal(a.ORIGEM_RONDA, 'producao');
  assert.equal(a.WORKER, 'https://ok4sticks-raspador.torneiopa.workers.dev');
  const c = TAREFAS.aovivo.comando({ jogos: [7], rondas: true }, PRODUCAO);
  assert.deepEqual(c.slice(-5), ['7', '--intervalo', '1', '--todos', '--rondas']);
  assert.equal(TAREFAS.ronda.ambiente(PRODUCAO).R2_BALDE, 'ok4sticks-dados');
});

await t('um Worker sem OBJECTO, ou com um desconhecido, não lança nada nem escolhe balde', () => {
  assert.throws(() => ambiente({}), /OBJECTO desconhecido/);
  assert.throws(() => ambiente({ OBJECTO: 'producção' }), /OBJECTO desconhecido/);
  assert.throws(() => TAREFAS.ronda.ambiente({ R2_CHAVE_ID: 'i' }), /OBJECTO desconhecido/);
});

await t('os dois ambientes nunca partilham balde, origem nem endereço', () => {
  const [d, p] = [AMBIENTES.dev, AMBIENTES.producao];
  for (const k of ['R2_BALDE', 'ORIGEM_RONDA', 'ENDERECO']) assert.notEqual(d[k], p[k]);
});
await t('17/12: o ao vivo deixa plano novo quando a agenda do bloco mudou, e só aí', () => {
  const um = [{ id: 7, inicio: '2026-12-17T20:00:00+00:00' }];
  assert.deepEqual(planoDaCorrida('aovivo', { aovivo: { plano: um } }), [{ id: 7, inicio: '2026-12-17T20:00:00.000Z' }]);
  assert.equal(planoDaCorrida('aovivo', { aovivo: { voltas: 3 } }), null, 'sem plano fica o que havia');
  assert.equal(planoDaCorrida('aovivo', { ronda: { plano: um } }), null, 'o da ronda não conta como do ao vivo');
});

await t('17/12: o histórico diz as fichas depois dos jogos e o que a agenda decidiu', () => {
  const h = resumoDaCorrida('aovivo', { estado: 'acabou', medida: { aovivo: {
    fichas_depois_dos_jogos: 3, sem_boletim: [7], inicio_do_bloco: { agenda: 'lida' } } } });
  assert.equal(h.fichas_depois_dos_jogos, 3);
  assert.deepEqual(h.sem_boletim, [7]);
  assert.deepEqual(h.inicio_do_bloco, { agenda: 'lida' });
  const n = resumoDaCorrida('ronda', { estado: 'acabou', medida: { ronda: {
    leitura: 'a agenda da fonte bate com a nossa', calendarios: 0 } } });
  assert.equal(n.leitura, 'a agenda da fonte bate com a nossa');
  assert.equal(n.calendarios, 0, 'zero calendários também se diz');
  assert.equal(resumoDaCorrida('aovivo', { medida: { aovivo: { sem_boletim: [] } } }).sem_boletim, undefined);
});

await t('os dois ficheiros do wrangler dizem cada um o seu OBJECTO, e o de produção não reusa o contentor do DEV', async () => {
  const { readFile } = await import('node:fs/promises');
  const dev = await readFile(new URL('./wrangler.toml', import.meta.url), 'utf8');
  const prod = await readFile(new URL('./wrangler.producao.toml', import.meta.url), 'utf8');
  assert.match(dev, /^OBJECTO = "dev"$/m);
  assert.match(prod, /^OBJECTO = "producao"$/m);
  assert.match(dev, /^name = "ok4sticks-raspador-dev"$/m);
  assert.match(prod, /^name = "ok4sticks-raspador"$/m);
  assert.match(prod, /^container = "raspador-producao"$/m);
  assert.doesNotMatch(prod, /^name = "raspador"$/m);
});

await t('18/12: o aviso final fecha a corrida, com os pedidos, quando o fim do exec não chega', () => {
  const ultimo = { estado: 'a correr', tarefa: 'aovivo', inicio: '2026-12-17T19:15:00.000Z', objecto: 'a1' };
  const aviso = { codigo: 0, voltas: 360, fim: 'todos os jogos escolhidos terminaram', pedidos: 246,
    por_tipo: { ficha: 243, clasificacion: 3 }, fichas_depois_dos_jogos: 3,
    inicio_do_bloco: { leitura: 'a agenda da fonte bate com a nossa' } };
  const r = fimPeloAviso(ultimo, aviso, '2026-12-17T22:15:00.519Z');
  assert.equal(r.estado, 'acabou');
  assert.equal(r.fechada_por, 'aviso final');
  const h = resumoDaCorrida('aovivo', r);
  assert.equal(h.pedidos, 246);
  assert.deepEqual(h.por_tipo, { ficha: 243, clasificacion: 3 });
  assert.equal(h.fichas_depois_dos_jogos, 3);
  assert.equal(h.inicio_do_bloco.leitura, 'a agenda da fonte bate com a nossa');
  assert.equal(h.motivo, 'todos os jogos escolhidos terminaram');
  assert.equal(h.fechada_por, 'aviso final');
  // uma corrida que acabou mal continua a dizer que falhou
  const mal = fimPeloAviso(ultimo, { ...aviso, codigo: 1, erro: 'E', onde: 'x.py:1' }, '2026-12-17T22:15:00Z');
  assert.equal(mal.estado, 'falhou');
  assert.equal(resumoDaCorrida('aovivo', mal).erro, 'E');
});

await t('18/12: o aviso final não fecha duas vezes, nem uma corrida que já acabou, nem com um aviso de volta', () => {
  const ultimo = { estado: 'a correr', tarefa: 'aovivo', inicio: '2026-12-17T19:15:00.000Z' };
  assert.equal(fimPeloAviso({ ...ultimo, estado: 'acabou' }, { fim: 'x', codigo: 0 }, '2026-12-17T20:00:00Z'), null);
  assert.equal(fimPeloAviso(ultimo, { volta: 3, codigo: 0 }, '2026-12-17T20:00:00Z'), null);
  // um aviso de antes do início é da corrida anterior
  assert.equal(fimPeloAviso(ultimo, { fim: 'x', codigo: 0 }, '2026-12-17T19:00:00Z'), null);
  assert.equal(fimPeloAviso(undefined, { fim: 'x', codigo: 0 }, '2026-12-17T20:00:00Z'), null);
});

await t('18/12: um aviso que chega a outra instância do objecto conta um reinício', () => {
  const ultimo = { estado: 'a correr', tarefa: 'aovivo', inicio: 'i', objecto: 'a1' };
  assert.equal(reinicioDoObjecto(ultimo, 'a1', 't1'), null);
  const um = reinicioDoObjecto(ultimo, 'b2', 't1');
  assert.deepEqual([um.objecto, um.reinicios, um.reinicio], ['b2', 1, 't1']);
  const dois = reinicioDoObjecto(um, 'c3', 't2');
  // conta-os todos, e guarda a hora do primeiro
  assert.deepEqual([dois.reinicios, dois.reinicio], [2, 't1']);
  // uma corrida lançada antes de 18/12 não tem `objecto`, e não se inventa um reinício
  assert.equal(reinicioDoObjecto({ estado: 'a correr', inicio: 'i' }, 'b2', 't1'), null);
  assert.equal(reinicioDoObjecto({ ...ultimo, estado: 'acabou' }, 'b2', 't1'), null);
  // e os reinícios vão para o histórico, venha o fim de onde vier
  const r = fimPeloAviso(dois, { fim: 'x', codigo: 0 }, 't9');
  assert.equal(resumoDaCorrida('aovivo', r).reinicios, 2);
  assert.equal(corridaPerdida(dois, { em: 't9', volta: 4 }).reinicios, 2);
});

await t('o vigia: a corrida de 19/12 que morreu às 10:54 era relançada até às 10:57, e não às 11:15', () => {
  const ultimo = { estado: 'a correr', tarefa: 'aovivo', inicio: '2026-12-19T08:45:00.000Z' };
  const prog = { em: '2026-12-19T10:54:10.000Z', volta: 260 };
  const pulso = (h, parado_s = 3) => ({ em: `2026-12-19T${h}.000Z`, parado_s });
  const as = (h) => Date.parse(`2026-12-19T${h}Z`);
  // com o pulso a chegar, a ronda depois dos jogos não é morte — pede de segundo a segundo
  assert.equal(vigiar(ultimo, prog, pulso('10:56:40'), as('10:57:00')), null);
  // contentor parado: nem aviso nem pulso há mais de 150 s
  const v = vigiar(ultimo, prog, pulso('10:54:20'), as('10:57:00'));
  assert.match(v.motivo, /sem sinal de vida há 160 s/);
  assert.equal(v.ultimo_sinal, '2026-12-19T10:54:20.000Z');
  // o contentor responde mas o ciclo encravou: o pulso de um fio à parte não o disfarça
  assert.match(vigiar(ultimo, prog, pulso('10:59:50', 320), as('11:00:00')).motivo, /parado há 320 s/);
  assert.equal(vigiar(ultimo, prog, pulso('10:59:50', 290), as('11:00:00')), null);
  assert.ok(VIGIA_MS <= 60 * 1000);
});

await t('o vigia não julga o arranque, as outras tarefas, nem sinais de uma corrida anterior', () => {
  const ultimo = { estado: 'a correr', tarefa: 'aovivo', inicio: '2026-12-19T11:15:00.000Z' };
  const antigo = { em: '2026-12-19T10:54:10.000Z', parado_s: 1 };
  // nos primeiros 5 min não se julga, mesmo sem sinal nenhum
  assert.equal(vigiar(ultimo, null, null, Date.parse('2026-12-19T11:19:00Z')), null);
  // depois disso, os sinais da corrida anterior não contam como vida desta
  assert.match(vigiar(ultimo, antigo, antigo, Date.parse('2026-12-19T11:21:00Z')).motivo, /sem sinal/);
  assert.equal(vigiar({ ...ultimo, tarefa: 'ronda' }, null, null, Date.parse('2026-12-19T12:00:00Z')), null);
  assert.equal(vigiar({ ...ultimo, estado: 'acabou' }, null, null, Date.parse('2026-12-19T12:00:00Z')), null);
});

await t('a corrida parada pelo vigia fica no histórico com o motivo, e não volta a ser contada como perdida', () => {
  const ultimo = { estado: 'a correr', tarefa: 'aovivo', inicio: 'i' };
  const l = corridaParada(ultimo, { em: 'p', volta: 7 }, { motivo: 'sem sinal de vida há 160 s', ultimo_sinal: 's' },
    Date.parse('2026-12-19T10:57:00Z'));
  assert.deepEqual([l.estado, l.fechada_por, l.erro, l.voltas, l.fim],
    ['parada pelo vigia', 'vigia', 'sem sinal de vida há 160 s', 7, '2026-12-19T10:57:00.000Z']);
  assert.equal(corridaPerdida({ ...l, tarefa: 'aovivo' }, null), null);
  assert.equal(resumoDaCorrida('aovivo', l).estado, 'parada pelo vigia');
});

await t('uma corrida "a correr" sem contentor fecha-se logo — a de 19/12 bloqueou a publicação da reparação', () => {
  const ultimo = { estado: 'a correr', tarefa: 'aovivo', inicio: '2026-12-19T19:45:00.000Z' };
  const prog = { em: '2026-12-19T20:30:34.000Z', volta: 89 };
  const l = corridaMorta(ultimo, prog, false, Date.parse('2026-12-19T22:47:24Z'));
  assert.deepEqual([l.estado, l.fechada_por, l.voltas, l.fim], ['sem registo do fim', 'sem contentor', 89, '2026-12-19T20:30:34.000Z']);
  // com o contentor de pé, ou ainda no arranque, não se toca
  assert.equal(corridaMorta(ultimo, prog, true, Date.parse('2026-12-19T22:47:24Z')), null);
  assert.equal(corridaMorta(ultimo, null, false, Date.parse('2026-12-19T19:46:00Z')), null);
  assert.equal(corridaMorta({ ...ultimo, estado: 'acabou' }, prog, false, Date.parse('2026-12-19T22:47:24Z')), null);
  // e depois de fechada, o próximo arranque não a conta outra vez como perdida
  assert.equal(corridaPerdida({ ...l, tarefa: 'aovivo' }, prog), null);
});

await t('as fichas que uma volta não leu ficam nos erros do /estado', () => {
  const e = erroDaVolta({ volta: 12, por_ler: [10558, 10559] }, 't');
  assert.equal(e.erro, 'fichas por ler nesta volta: 10558, 10559');
  assert.equal(erroDaVolta({ volta: 12, por_ler: [] }, 't'), null);
  assert.equal(erroDaVolta({ volta: 12, por_ler: [1], fim: 'x' }, 't'), null);
});

await t('às 07:00 a ronda só se repete se a da noite não deixou plano', () => {
  const as = (d) => Date.parse(d);
  // a ronda das 23:30 entregou plano (mesmo vazio): às 07:00 não se pede nada
  assert.equal(faltaPlano('2026-12-19T23:36:00.000Z', as('2026-12-20T07:00:00Z')), false);
  // a da noite falhou e o último plano é de ontem à noite: corre-se
  assert.equal(faltaPlano('2026-12-18T23:36:00.000Z', as('2026-12-20T07:00:00Z')), true);
  assert.equal(faltaPlano(undefined, as('2026-12-20T07:00:00Z')), true);
});

await t('a ronda avisa o Worker, para o plano chegar mesmo sem o fim do exec', () => {
  const a = TAREFAS.ronda.ambiente({ OBJECTO: 'producao', R2_CONTA: 'c', R2_CHAVE_ID: 'i', R2_CHAVE_SEGREDO: 's', CHAVE_RONDAS: 'k', CHAVE: 'w' });
  assert.equal(a.CHAVE, 'w');
  assert.match(a.WORKER, /^https:\/\//);
});

await t('uma corrida que trabalhou e morreu relança-se já; só a que saiu logo espera 10 min', () => {
  const i = '2026-12-20T15:00:00.000Z';
  // o processo morreu 20 min depois de arrancar, com jogos a decorrer: nada de esperar
  assert.equal(pausaAntesDeRelancar({ tarefa: 'aovivo', inicio: i, fim: '2026-12-20T15:20:00.000Z', estado: 'falhou' }), 0);
  // o tecto das 5 h, a meio de um jogo: também não
  assert.equal(pausaAntesDeRelancar({ tarefa: 'aovivo', inicio: i, fim: '2026-12-20T20:00:00.000Z', estado: 'acabou' }), 0);
  // saiu ao fim de 40 s (sem arquivo, erro no arranque): espera, para não arrancar de 5 em 5 s
  const curta = { tarefa: 'aovivo', inicio: i, fim: '2026-12-20T15:00:40.000Z', estado: 'falhou' };
  assert.equal(pausaAntesDeRelancar(curta), Date.parse(curta.fim) + PULSO_MS);
  assert.equal(pausaAntesDeRelancar({ ...curta, fechada_por: 'vigia' }), 0);
  assert.equal(pausaAntesDeRelancar({ tarefa: 'ronda', inicio: i, fim: curta.fim }), 0);
  assert.equal(CORRIDA_CURTA_MS, 3 * 60 * 1000);
});

await t('os ficheiros que o R2 recusou ficam nos erros, com o sítio', () => {
  const e = erroDaVolta({ volta: 3, por_ler: [], por_enviar: ['v1/a/match/1.json'] }, 't');
  assert.equal(e.erro, 'ficheiros por enviar ao R2: v1/a/match/1.json');
  assert.equal(e.onde, 'contentor: envio ao R2');
  const ambos = erroDaVolta({ volta: 3, por_ler: [7], por_enviar: ['a', 'b', 'c', 'd', 'e', 'f'] }, 't');
  assert.equal(ambos.erro, 'fichas por ler nesta volta: 7; ficheiros por enviar ao R2: a, b, c, d, e e mais 1');
  assert.equal(erroDaVolta({ volta: 3, por_ler: [], por_enviar: [] }, 't'), null);
});

await t('o ensaio de avarias fala com a sua instância, e não existe em produção', () => {
  const env = { OBJECTO: 'dev', R2_CONTA: 'c', R2_CHAVE_ID: 'i', R2_CHAVE_SEGREDO: 's', CHAVE_RONDAS: 'k', CHAVE: 'w' };
  const normal = ambienteDaTarefa(TAREFAS.aovivo, env, undefined);
  assert.equal(normal.ENSAIO_AVARIAS, undefined);
  const e = ambienteDaTarefa(TAREFAS.aovivo, env, { t0: 'x' });
  assert.equal(e.WORKER, `${AMBIENTES.dev.ENDERECO}/${ENSAIO_AVARIAS}`);
  assert.deepEqual(JSON.parse(e.ENSAIO_AVARIAS), { t0: 'x' });
  assert.throws(() => ambienteDaTarefa(TAREFAS.aovivo, { ...env, OBJECTO: 'producao' }, { t0: 'x' }), /não corre em produção/);
});

await t('a configuração do ensaio recusa o que não percebe', () => {
  const base = { t0: '2026-12-20T21:00:00Z', jogos: [{ id: 1, inicio: '2026-12-20T21:02:00Z', duracao_min: 40 }] };
  const c = ensaioValido({ ...base, avarias: [{ nome: 'F5', tipo: 'morrer', de_min: 19, limite_s: 150 }] });
  assert.equal(c.avarias[0].ate_min, 20);
  assert.equal(c.jogos[0].duracao_min, 40);
  assert.throws(() => ensaioValido({ ...base, avarias: [{ nome: 'X', tipo: 'apagar_tudo', de_min: 1, limite_s: 1 }] }), /avaria inválida/);
  assert.throws(() => ensaioValido({ ...base, avarias: [{ nome: 'X', tipo: 'morrer', de_min: 1 }] }), /limite_s/);
  assert.throws(() => ensaioValido({ t0: 'ontem', jogos: base.jogos }), /t0/);
});

// um ensaio de um jogo de 10 min, voltas de 30 em 30 s, com o processo morto ao minuto 5
const ENS = { t0: '2026-12-20T21:00:00.000Z', jogos: [{ id: 7, inicio: '2026-12-20T21:00:00.000Z', duracao_min: 10 }],
  avarias: [{ nome: 'F5', tipo: 'morrer', de_min: 5, ate_min: 6, limite_s: 150 }] };
const seg = (s) => new Date(Date.parse(ENS.t0) + s * 1000).toISOString();
const voltasDe = (segundos) => segundos.map((s, i) => linhaDoRegisto(seg(s), { volta: i + 1, lidos: [7], por_ler: [], por_enviar: [] }));
const normais = [20, 50, 80, 110, 140, 170, 200, 230, 260, 290];
const morte = { tarefa: 'aovivo', inicio: seg(-60), fim: seg(300), estado: 'falhou' };

await t('o veredicto: buracos dentro dos limites, e cada avaria com rasto', () => {
  // morreu aos 300 s, relançado, primeira volta aos 400 s (100 s de buraco, < 150), fim aos 610 s
  const registo = voltasDe([...normais, 400, 430, 460, 490, 520, 550, 580, 610]);
  const v = veredictoDoEnsaio({ config: ENS, registo, historico: [morte], erros: [] });
  assert.equal(v.passou, true, JSON.stringify(v));
  assert.equal(v.jogos[0].pior_buraco.s, 110);
  assert.equal(v.jogos[0].pior_buraco.culpa, 'F5');
});

await t('o veredicto chumba um buraco maior do que o limite, e diz onde', () => {
  const registo = voltasDe([...normais, 480, 510, 540, 570, 610]);
  const v = veredictoDoEnsaio({ config: ENS, registo, historico: [morte], erros: [] });
  assert.equal(v.passou, false);
  assert.equal(v.jogos[0].pior_buraco.s, 190);
  assert.equal(v.jogos[0].pior_buraco.de, seg(290));
});

await t('o veredicto chumba uma avaria sem rasto no /estado, e um jogo que nunca chegou ao fim', () => {
  const registo = voltasDe([...normais, 400, 430, 460, 490, 520, 550, 580, 610]);
  const semRasto = veredictoDoEnsaio({ config: ENS, registo, historico: [], erros: [] });
  assert.equal(semRasto.passou, false);
  assert.equal(semRasto.avarias[0].rasto, false);
  const semFim = veredictoDoEnsaio({ config: ENS, registo: voltasDe([...normais, 400, 430, 460]), historico: [morte], erros: [] });
  assert.equal(semFim.jogos[0].terminado, false);
  assert.equal(semFim.passou, false);
});

// **as avarias da plataforma: disparadas ou não** (28/12/2026). A 24/12 o portátil ficou sem rede, a F7
// não chegou ao objecto, e o veredicto deu-lhe rasto com o reinício da F5
{
  const NO = { ...ENS, no_objecto: true, avarias: [
    { nome: 'F5', tipo: 'volta_morre', de_min: 5, ate_min: 6, limite_s: 120 },
    { nome: 'F7', tipo: 'reiniciar', de_min: 7, ate_min: 8, limite_s: 105 }] };
  const registo = voltasDe([...normais, 320, 350, 380, 410, 440, 470, 500, 530, 560, 590, 620]);
  const reinicioDaF5 = { tarefa: 'aovivo', inicio: seg(-60), fim: seg(620), estado: 'acabou', reinicios: 1 };
  const voltaMorta = { em: seg(310), onde: 'Worker: objecto', erro: 'a volta do objecto que começou às 21:05:00 não acabou: o objecto reiniciou a meio dela' };

  await t('o veredicto: uma avaria da plataforma que não chegou ao objecto chumba como não disparada', () => {
    const v = veredictoDoEnsaio({ config: NO, registo, historico: [reinicioDaF5], erros: [voltaMorta], plataforma: [] });
    const f7 = v.avarias.find((a) => a.nome === 'F7');
    assert.equal(f7.disparada, false);
    assert.equal(f7.rasto, false);                       // o reinício da F5 não passa pela F7
    assert.equal(v.avarias.find((a) => a.nome === 'F5').disparada, true);
    assert.equal(v.passou, false);
  });

  await t('o veredicto: nas voltas do objecto, a F7 recebida passa, e a prova é a volta seguinte a horas', () => {
    const plataforma = [{ tipo: 'reiniciar', em: seg(425) }];
    const v = veredictoDoEnsaio({ config: NO, registo, historico: [reinicioDaF5], erros: [voltaMorta], plataforma });
    assert.equal(v.passou, true, JSON.stringify(v));
    assert.match(v.avarias.find((a) => a.nome === 'F7').exemplo, /reinício pedido às 21:07:05/);
    // fora da janela não conta: um pedido que chegou meia hora depois é outro
    const tarde = veredictoDoEnsaio({ config: NO, registo, historico: [], erros: [voltaMorta], plataforma: [{ tipo: 'reiniciar', em: seg(1800) }] });
    assert.equal(tarde.avarias.find((a) => a.nome === 'F7').disparada, false);
  });

  await t('o veredicto: nas voltas do contentor, a F7 continua a precisar do reinício contado', () => {
    const CO = { ...NO, no_objecto: undefined };
    const plataforma = [{ tipo: 'reiniciar', em: seg(425) }];
    const sem = veredictoDoEnsaio({ config: CO, registo, historico: [], erros: [voltaMorta], plataforma });
    assert.equal(sem.avarias.find((a) => a.nome === 'F7').rasto, false);
    const com = veredictoDoEnsaio({ config: CO, registo, historico: [reinicioDaF5], erros: [voltaMorta], plataforma });
    assert.equal(com.avarias.find((a) => a.nome === 'F7').rasto, true);
  });
}

await t('o veredicto não conta como lida uma volta que não conseguiu enviar o jogo ao R2', () => {
  const registo = voltasDe([...normais, 400, 430, 460, 490, 520, 550, 580, 610]);
  registo[3] = linhaDoRegisto(seg(110), { volta: 4, lidos: [7], por_ler: [], por_enviar: ['v1/x/match/7.json'] });
  registo[4] = linhaDoRegisto(seg(140), { volta: 5, lidos: [7], por_ler: [], por_enviar: ['v1/x/match/7.json'] });
  const v = veredictoDoEnsaio({ config: ENS, registo, historico: [morte], erros: [] });
  assert.equal(v.jogos[0].ok, false);                  // 80 → 170: 90 s, sem avaria nenhuma a cobrir
});

await t('os pulsos entram no registo, e o maior parado fora do encravamento fica no veredicto', () => {
  assert.deepEqual(linhaDoRegisto('t', { parado_s: 12 }), { em: 't', parado_s: 12 });
  const registo = [...voltasDe([...normais, 400, 430, 460, 490, 520, 550, 580, 610]), linhaDoRegisto(seg(100), { parado_s: 41 })];
  assert.equal(veredictoDoEnsaio({ config: ENS, registo, historico: [morte], erros: [] }).parado_max_s, 41);
});

// ─── as voltas curtas (20/12/2026) ───
const AGORA = Date.parse('2026-12-20T11:00:00Z');
const PLANO = { jogos: [{ id: 7, inicio: '2026-12-20T11:00:00Z' }, { id: 8, inicio: '2026-12-20T15:00:00Z' }] };

await t('voltas: com um jogo a decorrer, uma volta agora e a seguinte daqui a 30 s', () => {
  const p = proximaVolta(PLANO, {}, AGORA);
  assert.deepEqual(p.jogos, [7, 8]);
  assert.equal(p.proxima, AGORA + VOLTA_MS);
});

await t('voltas: sem jogos a decorrer, nenhuma volta, e o despertador 30 min antes do próximo', () => {
  const p = proximaVolta(PLANO, { terminados: [7] }, AGORA + 3600 * 1000);
  assert.equal(p.jogos, null);
  assert.equal(p.proxima, Date.parse('2026-12-20T14:30:00Z'));
  assert.equal(proximaVolta({ jogos: [PLANO.jogos[0]] }, { terminados: [7] }, AGORA).proxima, null);
});

await t('voltas: os jogos acabaram mas falta um boletim — uma volta de 5 em 5 min, e não de 30 em 30 s', () => {
  const p = proximaVolta({ jogos: [PLANO.jogos[0]] }, { terminados: [7], fichas_por_fazer: true }, AGORA);
  assert.deepEqual(p.jogos, [7]);
  assert.equal(p.proxima, AGORA + FICHAS_MS);
});

await t('voltas: o comando leva o timeout do sistema, e só o DEV está em voltas', () => {
  const env = { OBJECTO: 'dev' };
  const cmd = TAREFAS.volta.comando({ jogos: [7, 8], rondas: true, tecto_s: 150 }, env);
  assert.deepEqual(cmd.slice(0, 4), ['/usr/bin/timeout', '-k', '10', '150']);
  assert.ok(cmd.includes('volta') && cmd.includes('--rondas') && !cmd.includes('--todos'));
  assert.equal(cmd[cmd.indexOf('--jogos') + 1], '7,8');
  assert.equal(AMBIENTES.dev.voltas, true);
  assert.equal(AMBIENTES.producao.voltas, false, 'produção só passa às voltas depois do ensaio de avarias');
});

const saida = (m) => `ruído\n${JSON.stringify({ volta: m })}\n`;
await t('voltas: uma volta que correu deixa o progresso com o que leu, e nenhum erro', () => {
  const r = resultadoDaVolta({ exitCode: 0, stdout: saida({ codigo: 0, volta: 4, lidos: [7], por_ler: [], terminados: [],
    pedidos: 2, por_tipo: { ficha: 2 }, segundos: 6.1 }), stderr: '' }, 150);
  assert.equal(r.erro, null);
  assert.equal(r.progresso.volta, 4);
  assert.deepEqual(r.progresso.lidos, [7]);
  assert.equal(r.progresso.fim, undefined, 'sem `fim`: não fecha corrida nenhuma');
});

await t('voltas: cada forma de falhar diz o que foi e onde, numa frase', () => {
  const tempo = resultadoDaVolta({ exitCode: 124, stdout: '', stderr: '' }, 150);
  assert.match(tempo.erro.erro, /passou dos 150 s/);
  const morta = resultadoDaVolta({ exitCode: 137, stdout: '', stderr: '' }, 150);
  assert.match(morta.erro.erro, /saiu com 137/);
  const exec = resultadoDaVolta({ exitCode: null, stdout: '', stderr: '', erro: 'Container is not running' }, 150);
  assert.match(exec.erro.erro, /não correu: Container is not running/);
  assert.equal(exec.erro.onde, 'Worker: exec da volta');
  const py = resultadoDaVolta({ exitCode: 1, stdout: saida({ codigo: 1, erro: 'RuntimeError: R2 recusou', onde: 'r2.py:40' }), stderr: '' }, 150);
  assert.equal(py.erro.erro, 'RuntimeError: R2 recusou');
  assert.equal(py.erro.onde, 'r2.py:40');
});

await t('voltas: uma volta que encontra outra a correr não é um erro', () => {
  const r = resultadoDaVolta({ exitCode: VOLTA_OCUPADA, stdout: saida({ codigo: 75 }), stderr: '' }, 150);
  assert.equal(r.ocupada, true);
  assert.equal(r.erro, null);
});

await t('voltas: a que encontrou outra a correr repete daqui a 5 s, e não espera o compasso inteiro', () => {
  // o alarme normal (30 s) chega tarde: a volta perdida com o objecto velho já custou um compasso
  assert.equal(depoisDeOcupada(AGORA + VOLTA_MS, AGORA), AGORA + OCUPADA_REPETE_MS);
  assert.equal(depoisDeOcupada(null, AGORA), AGORA + OCUPADA_REPETE_MS);
  // um alarme que já vem mais cedo fica como está
  assert.equal(depoisDeOcupada(AGORA + 2000, AGORA), null);
  assert.ok(OCUPADA_REPETE_MS < VOLTA_MS);
});

await t('voltas: o bloco aparece "a correr" no /estado e acaba com as contas no histórico', () => {
  assert.equal(primeiraDoBloco(undefined), true);
  assert.equal(primeiraDoBloco({ tarefa: 'aovivo', estado: 'a correr' }), true, 'o ciclo longo não é um bloco de voltas');
  const ok = resultadoDaVolta({ exitCode: 0, stdout: saida({ codigo: 0, volta: 1, a_frio: {}, pedidos: 3, por_tipo: { ficha: 3 }, segundos: 9 }), stderr: '' }, 600);
  let b = blocoDeVoltas(undefined, ok, AGORA, 'abc');
  assert.equal(b.estado, 'a correr');
  assert.equal(b.modo, 'voltas');
  assert.equal(b.objecto, 'abc');
  assert.equal(primeiraDoBloco(b), false);
  b = blocoDeVoltas(b, resultadoDaVolta({ exitCode: 124, stdout: '', stderr: '' }, 150), AGORA + 30000, 'abc');
  b = blocoDeVoltas(b, { ocupada: true }, AGORA + 60000, 'abc');
  const linha = fimDoBloco(b, AGORA + 90000);
  assert.deepEqual([linha.voltas, linha.falhadas, linha.ocupadas, linha.a_frio, linha.pedidos], [2, 1, 1, 1, 3]);
  assert.equal(linha.estado, 'acabou');
  assert.equal(linha.segundos, 90);
});

await t('voltas: o veredicto do ensaio reconhece o rasto das avarias nas voltas', () => {
  const cfg = { t0: seg(0), jogos: [], avarias: [
    { nome: 'F5', tipo: 'morrer', de_min: 1, ate_min: 2, limite_s: 180 },
    { nome: 'F7', tipo: 'reiniciar', de_min: 1, ate_min: 2, limite_s: 75 },
    { nome: 'F8', tipo: 'encravar', de_min: 1, ate_min: 2, limite_s: 200 },
  ] };
  const erros = [
    { em: seg(70), erro: 'a volta saiu com 137: morta (kill -9, memória, ou o contentor destruído)' },
    { em: seg(80), erro: 'o objecto do Worker reiniciou a meio do bloco (1.º reinício); a volta seguinte correu na instância nova' },
    { em: seg(90), erro: 'a volta passou dos 150 s e foi parada' },
  ];
  // a F7 é da plataforma: só conta se o objecto a recebeu (28/12/2026)
  const v = veredictoDoEnsaio({ config: cfg, registo: [], historico: [], erros, plataforma: [{ tipo: 'reiniciar', em: seg(75) }] });
  assert.deepEqual(v.avarias.map((a) => a.rasto), [true, true, true]);
});

await t('o despertador perdido: com plano e sem despertador, ou atrasado, acorda-se e diz-se porquê', () => {
  const plano = { jogos: [] };
  assert.match(despertadorPerdido(plano, null, null, AGORA), /perdido/);
  assert.match(despertadorPerdido(plano, AGORA - 120000, null, AGORA), /120 s atrasado/);
  assert.equal(despertadorPerdido(plano, AGORA - 30000, null, AGORA), null, 'meio minuto é o compasso normal');
  assert.equal(despertadorPerdido(plano, AGORA + 60000, null, AGORA), null);
  assert.equal(despertadorPerdido({ ...plano, acabou: 'x' }, null, null, AGORA), null, 'um plano acabado não tem despertador');
  assert.equal(despertadorPerdido(undefined, null, null, AGORA), null);
  // a primeira volta de um bloco pode levar minutos; enquanto corre, o despertador pode passar da hora
  assert.equal(despertadorPerdido(plano, AGORA - 300000, { inicio: new Date(AGORA - 310000).toISOString() }, AGORA), null);
  assert.match(despertadorPerdido(plano, AGORA - 900000, { inicio: new Date(AGORA - 905000).toISOString() }, AGORA), /atrasado/);
});

await t('o ensaio aceita a avaria do despertador perdido, e reconhece o rasto dela', () => {
  const c = ensaioValido({ t0: '2026-12-20T11:00:00Z', jogos: [{ id: 1, inicio: '2026-12-20T11:03:00Z', duracao_min: 40 }],
    avarias: [{ nome: 'F9', tipo: 'perder_alarme', de_min: 36, limite_s: 150 }] });
  const erros = [{ em: '2026-12-20T11:36:40Z', erro: 'o despertador estava perdido com um plano em curso: marcado outra vez' }];
  const v = veredictoDoEnsaio({ config: c, registo: [], historico: [], erros,
    plataforma: [{ tipo: 'perder_alarme', em: '2026-12-20T11:36:05Z' }] });
  assert.equal(v.avarias[0].rasto, true);
  // sem o registo da chegada, o mesmo erro não chega: podia ser de outro despertador
  assert.equal(veredictoDoEnsaio({ config: c, registo: [], historico: [], erros }).avarias[0].disparada, false);
});


console.log('\na volta dentro do objecto (passo 2b.2)');

await t('só o DEV corre a volta no objecto; produção nem tem o balde ligado', async () => {
  assert.equal(AMBIENTES.dev.voltaNoObjecto, true);
  assert.equal(AMBIENTES.producao.voltaNoObjecto, false);
  const fs = await import('node:fs');
  assert.match(fs.readFileSync(new URL('./wrangler.toml', import.meta.url), 'utf8'), /\[\[r2_buckets\]\]\s*\nbinding = "BALDE"\s*\nbucket_name = "ok4sticks-dados-testes"/);
  assert.doesNotMatch(fs.readFileSync(new URL('./wrangler.producao.toml', import.meta.url), 'utf8'), /r2_buckets|BALDE/);
});

const voltaJs = (extra = {}) => ({
  escritos: { 'match/10377.json': '{}', 'meta.json': '{}' }, pedidos: 2, falhados: 1,
  porTipo: { ficha: 2 }, provasTocadas: [37], motivos: { 10379: 'tempo esgotado aos 10 s' },
  linhas: { a_decorrer: '2', por_ler: '10379', lidos: '10377', por_vir: '0', proximo: '' }, ...extra,
});

await t('a medida da volta do objecto passa pelo mesmo caminho que a do contentor', () => {
  const m = medidaDoObjecto({ volta: 7, r: voltaJs(), terminados: [10377], segundos: 3.14159 });
  assert.equal(m.codigo, 0);
  assert.deepEqual(m.lidos, [10377]);
  assert.deepEqual(m.por_ler, [10379]);
  assert.equal(m.mudaram, 2);
  assert.equal(m.segundos, 3.1);
  const r = resultadoDoObjecto(m);
  assert.equal(r.erro, null);
  assert.deepEqual(r.progresso.terminados, [10377]);
  assert.deepEqual(r.progresso.provas_a_fechar, [37]);
  // as contas do bloco vêem os pedidos dela como viam os do contentor
  const b = blocoDeVoltas({}, r, Date.parse('2026-12-20T21:00:00Z'), 'x');
  assert.equal(b.pedidos, 2);
  assert.deepEqual(b.por_tipo, { ficha: 2 });
});

await t('uma ficha que ficou por ler leva o motivo até ao /estado', () => {
  const r = resultadoDoObjecto(medidaDoObjecto({ volta: 7, r: voltaJs(), segundos: 1 }));
  const e = erroDaVolta(r.progresso, '2026-12-20T21:00:00Z');
  assert.match(e.erro, /fichas por ler nesta volta: 10379 \(tempo esgotado aos 10 s\)/);
  // a do contentor, sem motivos, continua a dizer só o número
  assert.match(erroDaVolta({ volta: 1, por_ler: [5] }, 'x').erro, /fichas por ler nesta volta: 5$/);
});

await t('uma volta do objecto que rebenta fica como falhada, com o sítio', () => {
  const m = medidaDoObjecto({ volta: 8, segundos: 0.2, erro: { erro: 'R2 indisponível', onde: 'Worker: volta no objecto' } });
  const r = resultadoDoObjecto(m);
  assert.deepEqual(r.erro, { erro: 'R2 indisponível', onde: 'Worker: volta no objecto' });
  assert.equal(blocoDeVoltas({}, r, 0, 'x').falhadas, 1);
});

await t('a lista do objecto: junta sem repetir, e só sai o que a ronda levou', () => {
  const l = juntarAoObjecto(['match/1.json'], ['meta.json', 'match/1.json']);
  assert.deepEqual(l, ['match/1.json', 'meta.json']);
  // uma volta escreveu o match/2 enquanto a ronda corria: fica para a próxima tarefa
  assert.deepEqual(tirarDoObjecto([...l, 'match/2.json'], l), ['match/2.json']);
  assert.deepEqual(tirarDoObjecto(undefined, ['x']), []);
});

await t('os pedidos vão à consola de 10 em 10 min, e no fim do bloco', () => {
  const t0 = Date.parse('2026-12-20T20:00:00Z');
  let r = registoDoObjecto(undefined, { ficha: 3 }, 0, t0, 'testes');
  assert.equal(r.carga, null);
  r = registoDoObjecto(r.acumulado, { ficha: 2 }, 1, t0 + 60000, 'testes');
  assert.equal(r.carga, null);
  r = registoDoObjecto(r.acumulado, { ficha: 1 }, 0, t0 + REGISTO_OBJECTO_MS, 'testes');
  assert.deepEqual(r.carga, { origem: 'testes', quando: '2026-12-20T20:10:00+00:00', por_tipo: { ficha: 6 }, falhados: 1, corrida: null });
  // nada pedido: nada se manda, nem no fim do bloco (uma linha de zeros era uma ronda que não houve)
  assert.equal(registoDoObjecto(r.acumulado, {}, 0, t0 + 2 * REGISTO_OBJECTO_MS, 'testes', true).carga, null);
  r = registoDoObjecto(undefined, { ficha: 1 }, 0, t0, 'testes', true);
  assert.deepEqual(r.carga.por_tipo, { ficha: 1 });
});

await t('o fim de um ensaio com um plano aberto marca o despertador (21:31 de 20/12/2026)', () => {
  const plano = { jogos: [{ id: 1, inicio: '2026-12-20T20:00:00Z' }] };
  assert.equal(despertarDepoisDe('ensaio', { plano }), true, 'foi o caso: o objecto ficou sem despertador');
  assert.equal(despertarDepoisDe('ronda', { plano }), true);
  assert.equal(despertarDepoisDe('ensaio', { noitePendente: true }), true);
  assert.equal(despertarDepoisDe('aovivo', {}), true, 'como sempre foi');
  // sem nada por fazer, não se acorda por acordar
  assert.equal(despertarDepoisDe('ensaio', {}), false);
  assert.equal(despertarDepoisDe('ensaio', { plano: { ...plano, acabou: '2026-12-20T21:31:00Z' } }), false);
});

console.log('\no fecho dos jogos, chamado pelo objecto (passo 2b.3)');

await t('os remendos do Python, aplicados pelo objecto, dão o mesmo ficheiro byte a byte', () => {
  const casos = JSON.parse(readFileSync(new URL('../../data-samples/remendos-esperados.json', import.meta.url), 'utf8'));
  assert.equal(casos.length, 3);
  for (const c of casos) {
    // o caminho todo: a linha do contentor, o texto guardado no objecto, e a cópia do armazenamento
    const guardado = structuredClone(remendoEmTexto(lerJson(c.linha).fecho.remendos));
    const junto = juntarRemendos([guardado]);
    assert.equal(aplicarRemendo(c.chave, c.antes, junto[c.chave]), c.depois, c.descricao);
  }
});

await t('remendos guardados em objecto perdiam os decimais — por isso vão em texto', () => {
  const r = lerJson('{"comp/7.json": {"classificacao": [{"racio": 0.0}]}}');
  const copia = structuredClone(r);              // o que o armazenamento do objecto faria
  assert.notEqual(aplicarRemendo('comp/7.json', '{}', copia['comp/7.json']), '{\n "classificacao": [\n  {\n   "racio": 0.0\n  }\n ]\n}');
  assert.equal(aplicarRemendo('comp/7.json', '{}', juntarRemendos([structuredClone(remendoEmTexto(r))])['comp/7.json']),
    '{\n "classificacao": [\n  {\n   "racio": 0.0\n  }\n ]\n}');
});

await t('dois fechos seguidos: o mais novo ganha, campo a campo e jogo a jogo', () => {
  const j = juntarRemendos([remendoEmTexto({ 'agenda.json': { jogos: { 1: { merito: 1 } } }, 'meta.json': { tabelas_incompletas: [] } }),
    remendoEmTexto({ 'agenda.json': { jogos: { 2: { merito: 2 } } }, 'meta.json': { tabelas_incompletas: [7] } })]);
  assert.deepEqual(j['agenda.json'], { jogos: { 1: { merito: 1 }, 2: { merito: 2 } } });
  assert.deepEqual(j['meta.json'], { tabelas_incompletas: [7] });
});

const T0 = Date.parse('2026-12-21T20:00:00Z');
const comp = (i) => ({ 10099: 468, 10182: 475 })[i];
const passo = (e, jogos, terminados, agora, automatico = true) =>
  planoDoFecho(e, { jogos, terminados, compDe: comp, agora, automatico });

await t('um jogo que se viu a decorrer e acabou fecha a prova dele, uma vez', () => {
  let p = passo(undefined, [10099, 10182], [], T0);
  assert.equal(p.lancar, null);
  p = passo(p.estado, [10099, 10182], [10099], T0 + 100 * 60000);
  assert.deepEqual(p.lancar, { provas: [468], fichas: [], acabados: [10099] });
  assert.equal(p.porFazer, true, 'com o fecho a correr, o bloco não acaba');
  // a volta seguinte, com o fecho ainda a correr: nada de novo, e não se lança outro
  const q = passo(p.estado, [10099, 10182], [10099], T0 + 101 * 60000);
  assert.equal(q.lancar, null);
});

await t('um jogo que já vinha terminado do início do bloco não se fecha outra vez', () => {
  const p = passo(undefined, [10099], [10099], T0);
  assert.equal(p.lancar, null);
  assert.deepEqual(p.estado.ja, [10099]);
});

await t('com um fecho a correr, o jogo que acaba fica pendente para o seguinte', () => {
  let p = passo(undefined, [10099, 10182], [], T0);
  p = passo(p.estado, [10099, 10182], [10099], T0 + 60000);
  p = passo(p.estado, [10099, 10182], [10099, 10182], T0 + 90000);
  assert.equal(p.lancar, null);
  assert.deepEqual(p.estado.provas, [475]);
  const e = depoisDoFecho(p.estado, { concluidos: [] });
  const q = passo(e, [10099, 10182], [10099, 10182], T0 + 120000);
  assert.deepEqual(q.lancar, { provas: [475], fichas: [], acabados: [10182] });
});

await t('a ficha à espera do boletim: de 10 em 10 min, quatro no máximo, e pára quando chega', () => {
  let p = passo(undefined, [10099], [], T0);
  p = passo(p.estado, [10099], [10099], T0);
  let e = depoisDoFecho(p.estado, { concluidos: [] });
  assert.equal(passo(e, [10099], [10099], T0 + FICHA_CADA_MS - 1000).lancar, null, 'antes dos 10 min, nada');
  for (let n = 1; n <= 4; n++) {
    const q = passo(e, [10099], [10099], T0 + n * FICHA_CADA_MS);
    assert.deepEqual(q.lancar?.fichas, [10099], `a ${n}.ª`);
    e = depoisDoFecho(q.estado, { concluidos: [] });
  }
  assert.equal(passo(e, [10099], [10099], T0 + 9 * FICHA_CADA_MS).lancar, null, 'a 5.ª não se pede');
  assert.equal(fechoPorFazer(e, true), false);
  // e o boletim chegou à primeira: pára aí
  p = passo(undefined, [10099], [], T0);
  p = passo(p.estado, [10099], [10099], T0);
  e = depoisDoFecho(p.estado, { concluidos: [10099] });
  assert.equal(passo(e, [10099], [10099], T0 + FICHA_CADA_MS).lancar, null);
  assert.equal(fechoPorFazer(e, true), false);
});

await t('sem o modo automático não se pede ficha nenhuma depois do jogo, como no contentor', () => {
  let p = passo(undefined, [10099], [], T0, false);
  p = passo(p.estado, [10099], [10099], T0, false);
  assert.deepEqual(p.lancar.fichas, []);
  const e = depoisDoFecho(p.estado, {});
  assert.equal(passo(e, [10099], [10099], T0 + FICHA_CADA_MS, false).lancar, null);
  assert.equal(fechoPorFazer(e, false), false);
});

await t('um fecho que passou do tecto dá-se por perdido, e as provas dele voltam a fechar-se', () => {
  let p = passo(undefined, [10099], [], T0, false);
  p = passo(p.estado, [10099], [10099], T0, false);
  const q = passo(p.estado, [10099], [10099], T0 + (FECHO_TECTO_S + 61) * 1000, false);
  assert.match(q.perdido, /não acabou em 10 min/);
  assert.deepEqual(q.lancar.provas, [468]);
});

await t('uma instância nova entre duas voltas do objecto não é um reinício; uma volta deixada a meio é (21/12/2026)', () => {
  assert.equal(voltaInterrompida(undefined, 'b2'), null, 'a volta anterior acabou: a marca foi apagada');
  assert.equal(voltaInterrompida({ inicio: '2026-12-21T21:00:00Z', objecto: 'b2', no_objecto: true }, 'b2'), null);
  assert.match(voltaInterrompida({ inicio: '2026-12-21T21:00:00Z', objecto: 'a1', no_objecto: true }, 'b2'), /21:00:00 não acabou/);
  // a marca de uma volta do contentor é do `reinicioDoObjecto`, como antes
  assert.equal(voltaInterrompida({ inicio: '2026-12-21T21:00:00Z', objecto: 'a1' }, 'b2'), null);
});

// ─── o ensaio de avarias com as voltas dentro do objecto (22/12/2026) ───

await t('o jogo simulado do objecto é o do avarias.py, minuto a minuto (valores tirados do Python a 22/12/2026)', () => {
  const T = Date.parse('2026-12-22T10:00:00Z');
  const j = { inicio: new Date(T).toISOString(), duracao_min: 40 };
  const py = { '-1': [null, 'Jogo sem começar', null, null, [0, 0]], '5.5': [null, '1ª Parte (13:30)', '1ª Parte', '13:30', [1, 0]],
    '19.5': [null, 'Intervalo', 'Intervalo', null, [4, 3]], '25.25': [null, '2ª Parte (14:45)', '2ª Parte', '14:45', [6, 4]],
    '39.99': [null, '2ª Parte (0:00)', '2ª Parte', '0:00', [9, 6]], 40: ['Jogo Terminado', 'Jogo Terminado', null, null, [10, 6]],
    41: ['Jogo Terminado', 'Jogo Terminado', null, null, [10, 6]] };
  for (const [m, [estado, situacao, periodo, relogio, golos]] of Object.entries(py)) {
    const e = estadoDoJogo(j, T + Number(m) * 60000);
    // a única diferença, de propósito: antes do apito o objecto diz "sem começar" (ver `estadoDoJogo`)
    assert.deepEqual(e, { estado: Number(m) < 0 ? 'Jogo sem começar' : estado, situacao, periodo, relogio, golos }, `ao minuto ${m}`);
  }
  assert.equal(prefixoDoEnsaio({ t0: '2026-12-22T10:31:00.000Z' }), 'ensaio-avarias/2026-12-22T1031/', 'o mesmo prefixo que o Python');
});

await t('a APL simulada: cada avaria na sua janela, do seu jogo, e a morte a meio da volta uma vez só', async () => {
  const T = Date.parse('2026-12-22T10:00:00Z');
  const config = { t0: new Date(T).toISOString(), jogos: [{ id: 1, inicio: new Date(T).toISOString(), duracao_min: 40 }, { id: 2, inicio: new Date(T).toISOString(), duracao_min: 40 }],
    avarias: [{ nome: 'F1', tipo: 'ficha_erro', de_min: 6, ate_min: 8, jogo: 1 }, { nome: 'F2', tipo: 'ficha_lenta', de_min: 9, ate_min: 10, jogo: 2 },
      { nome: 'F3', tipo: 'apl_em_baixo', de_min: 12, ate_min: 14 }, { nome: 'F5', tipo: 'volta_morre', de_min: 19, ate_min: 20 }] };
  let agora = T, dormido = 0, abortos = 0;
  const feitas = new Set();
  const pedir = fonteDoEnsaio(config, { agora: () => agora, dormir: async (ms) => { dormido += ms; },
    umaVez: async (a) => !feitas.has(a.nome) && !!feitas.add(a.nome), abortar: async () => { abortos += 1; } });
  const em = async (min, id) => { agora = T + min * 60000; try { return await pedir(id); } catch (e) { return e; } };
  assert.equal(JSON.parse(await em(5, 1)).situacao, '1ª Parte (14:00)');
  const f1 = await em(7, 1);
  assert.match(f1.message, /HTTP 404/); assert.equal(f1.fonteMal, false);
  assert.equal(typeof (await em(7, 2)), 'string', 'o F1 é só do jogo 1');
  const f2 = await em(9.5, 2);
  assert.match(f2.message, /tempo esgotado/); assert.equal(f2.fonteMal, true); assert.equal(dormido, 10000);
  assert.equal((await em(13, 1)).fonteMal, true, 'a APL em baixo é de todos');
  assert.equal(typeof (await em(8, 1)), 'string', 'a janela é [de, ate)');
  await em(19.1, 1); await em(19.5, 2);
  assert.equal(abortos, 1, 'o objecto morre uma vez, e não em cada pedido da janela');
  assert.match((await em(5, 99)).message, /HTTP 404/, 'um jogo fora do ensaio não existe');
});

await t('o balde do ensaio: tudo debaixo do prefixo, o PUT do F4 recusa, e a leitura do F8 encrava uma vez', async () => {
  const T = Date.parse('2026-12-22T10:00:00Z');
  const config = { t0: new Date(T).toISOString(), jogos: [],
    avarias: [{ nome: 'F4', tipo: 'r2_falha', de_min: 16, ate_min: 17, chave: 'match/3.json' }, { nome: 'F8', tipo: 'r2_encrava', de_min: 35, ate_min: 36, segundos: 420 }] };
  const real = new Map();
  let agora = T + 16.5 * 60000, dormido = 0;
  const feitas = new Set();
  const b = baldeDoEnsaio({ get: async (k) => real.get(k) ?? null, put: async (k, v) => void real.set(k, v) }, config, 'P/',
    { agora: () => agora, dormir: async (ms) => { dormido += ms; }, umaVez: async (a) => !feitas.has(a.nome) && !!feitas.add(a.nome) });
  await assert.rejects(b.put('match/3.json', 'x'), /500 simulado pelo ensaio \(F4\)/);
  await b.put('match/4.json', 'y');
  assert.deepEqual([...real.keys()], ['P/match/4.json']);
  agora = T + 35.2 * 60000;
  assert.equal(await b.get('match/4.json'), 'y');
  await b.get('match/4.json');
  assert.equal(dormido, 420000, 'encrava uma vez');
});

await t('a semente do ensaio: os jogos marcados para a hora dele em Lisboa, sem resultado nem marca ao vivo', () => {
  const agenda = { jogos: [{ id: 1, data: '2026-12-20', hora: '15:00', comp: 7, gc: 3, gf: 1, ao_vivo: true, situacao: 'x', periodo: 'y', relogio: 'z' },
    { id: 2, data: '2026-12-20', hora: '16:00', comp: 7, gc: 0, gf: 0 }, { id: 3, data: '2026-12-21', hora: '17:00', comp: 9, gc: 1, gf: 1 }] };
  const config = { jogos: [{ id: 1, inicio: '2026-12-22T15:03:00.000Z' }, { id: 3, inicio: '2026-07-01T10:05:00.000Z' }] };
  const s = semearAgenda(agenda, config);
  const j = lerJson(s.texto).jogos;
  assert.deepEqual(j[0], { id: 1, data: '2026-12-22', hora: '15:03', comp: 7, gc: null, gf: null });
  assert.equal(j[2].hora, '11:05', 'no Verão, Lisboa é UTC+1');
  assert.deepEqual(j[1], agenda.jogos[1], 'os outros jogos ficam como estavam');
  assert.deepEqual(s.comps, [7, 9]);
  assert.ok(!s.texto.includes('\n'), 'a agenda escreve-se compacta, como o Python');
  assert.throws(() => semearAgenda(agenda, { jogos: [{ id: 1, inicio: config.jogos[0].inicio }, { id: 99, inicio: config.jogos[0].inicio }] }), /só 1 de 2/);
});

await t('o calendário semeado: os jogos do ensaio à hora dele, sem resultado; os outros como estavam', () => {
  const comp = { competicao: 'X', jogos: [{ id: 1, data: '2027-01-09', hora: '14:45:00', golos_casa: 2, golos_fora: 1, ao_vivo: true },
    { id: 2, data: '2027-01-09', hora: '16:30:00', golos_casa: null, golos_fora: null, ao_vivo: false }] };
  const texto = semearCalendario(structuredClone(comp), { jogos: [{ id: 1, inicio: '2026-12-23T18:15:00.000Z' }] });
  const j = lerJson(texto).jogos;
  assert.deepEqual(j[0], { id: 1, data: '2026-12-23', hora: '18:15:00', golos_casa: null, golos_fora: null, ao_vivo: false });
  assert.deepEqual(j[1], comp.jogos[1]);
  assert.ok(texto.includes('\n'), 'escreve-se como a volta, com uma indentação');
});

await t('o site do ensaio: o ponteiro diz o prefixo, e a chave é a mesma dos dois lados', () => {
  const config = { t0: '2026-12-23T18:00:00.000Z', jogos: [{ id: 1 }, { id: 2 }] };
  assert.equal(PONTEIRO_DO_ENSAIO, PONTEIRO_DO_SITE, 'quem escreve e quem lê o ponteiro usam a mesma chave');
  const p = ponteiroDoEnsaio(config);
  assert.deepEqual(p, { prefixo: 'ensaio-avarias/2026-12-23T1800/', t0: config.t0, jogos: 2 });
  // o que a volta escreve (`baldeDosDados`: prefixo + `v1/aplisboa/2026-27/` + chave) é o que o site pede
  assert.equal(chaveNoEnsaio('v1/aplisboa/2026-27/agenda.json', p), 'ensaio-avarias/2026-12-23T1800/v1/aplisboa/2026-27/agenda.json');
});

await t('a ficha simulada sem equipas fica sem nomes, para a volta lhe pôr os do calendário', () => {
  const j = { id: 5, inicio: '2026-12-23T18:00:00.000Z', duracao_min: 70 };
  const f = fichaSimulada(paginaSimulada(j, Date.parse('2026-12-23T18:10:00Z')), 5);
  assert.equal(f.casa, ''); assert.equal(f.fora, '');
  assert.equal(f.golos_casa, 2);
  // a forma do `FichaJogo` do Python, listas incluídas: sem elas a ficha da app abria em branco (24/12)
  assert.deepEqual(Object.keys(f), ['id', 'competicao', 'casa', 'fora', 'golos_casa', 'golos_fora', 'estado',
    'data', 'hora', 'recinto', 'arbitros', 'faltas', 'situacao', 'periodo', 'relogio', 'equipas', 'cronologia', 'boletim']);
  assert.deepEqual([f.equipas, f.cronologia, f.arbitros, f.faltas], [[], [], [], [null, null]]);
});

await t('a configuração do ensaio aceita as voltas no objecto e o espaçamento de produção, e recusa o resto', () => {
  const base = { t0: '2026-12-22T10:00:00Z', jogos: [{ id: 1, inicio: '2026-12-22T10:03:00Z', duracao_min: 20 }] };
  const c = ensaioValido({ ...base, no_objecto: true, intervalo: 1,
    avarias: [{ nome: 'F5', tipo: 'volta_morre', de_min: 19, limite_s: 120 }, { nome: 'F8', tipo: 'r2_encrava', de_min: 35, segundos: 420, limite_s: 240 }] });
  assert.equal(c.no_objecto, true); assert.equal(c.intervalo, 1);
  assert.equal('no_objecto' in ensaioValido(base), false, 'sem pedir, o ensaio é o do contentor');
  assert.throws(() => ensaioValido({ ...base, intervalo: 5 }), /intervalo/);
  assert.throws(() => ensaioValido({ ...base, intervalo: 0 }), /intervalo/);
  // o sábado tem 30 jogos: o limite de 20 é só o do plano feito à mão (o primeiro não arrancou por isso)
  const trinta = Array.from({ length: 30 }, (_, i) => ({ id: i + 1, inicio: '2026-12-22T10:03:00Z', duracao_min: 20 }));
  assert.equal(ensaioValido({ ...base, jogos: trinta }).jogos.length, 30);
  assert.throws(() => planoValido({ jogos: trinta }), /1 a 20/, 'o plano à mão continua a 20');
});

await t('o veredicto reconhece o rasto das avarias novas: a volta a meio, o tecto e o fecho destruído', () => {
  const T0 = '2026-12-22T10:00:00.000Z';
  const em = (min) => new Date(Date.parse(T0) + min * 60000).toISOString();
  const config = { t0: T0, jogos: [], avarias: [{ nome: 'F5', tipo: 'volta_morre', de_min: 19, limite_s: 120 },
    { nome: 'F6', tipo: 'destruir', de_min: 25, ate_min: 33, limite_s: 75 }, { nome: 'F8', tipo: 'r2_encrava', de_min: 35, limite_s: 240 }] };
  const erros = [{ em: em(19.6), erro: 'a volta do objecto que começou às 10:19:10 não acabou: o objecto reiniciou a meio dela' },
    { em: em(27), erro: 'o exec do fecho não correu: Container is not running' },
    { em: em(37), erro: 'a volta do objecto passou dos 120 s e foi abandonada; a seguinte corre à hora' }];
  const v = veredictoDoEnsaio({ config, registo: [], historico: [], erros, plataforma: [{ tipo: 'destruir', em: em(26) }] });
  assert.deepEqual(v.avarias.map((a) => a.rasto), [true, true, true], JSON.stringify(v.avarias));
  assert.equal(veredictoDoEnsaio({ config, registo: [], historico: [], erros: [] }).avarias.some((a) => a.rasto), false);
});

await t('um fecho que falha devolve as provas ao seguinte, duas vezes, e depois desiste e diz quais (22/12/2026)', () => {
  const emCurso = { vistos: [], ja: [], fins: {}, tentativas: {}, concluidos: [], provas: [9], acabados: [], em_curso: { inicio: 1, provas: [468, 475], fichas: [] } };
  let e = depoisDoFecho(emCurso, null);
  assert.deepEqual(e.provas, [9, 468, 475]); assert.equal(e.em_curso, null); assert.equal(e.desistidas, undefined);
  e = depoisDoFecho({ ...e, provas: [], em_curso: { inicio: 2, provas: [468], fichas: [] } }, { codigo: 1 });
  assert.deepEqual(e.provas, [468], 'um fecho que saiu com erro também');
  e = depoisDoFecho({ ...e, provas: [], em_curso: { inicio: 3, provas: [468], fichas: [] } }, undefined);
  assert.deepEqual(e.provas, [], `à ${FECHO_REPETICOES + 1}.ª falha desiste`);
  assert.deepEqual(e.desistidas, [468]);
  assert.deepEqual(depoisDoFecho(emCurso, { codigo: 0, concluidos: [1] }).provas, [9], 'um fecho que correu não devolve nada');
});

if (falhas) { console.log(`\n${falhas} falha(s)`); process.exit(1); }
console.log('\ntudo certo');
