import { TAREFAS, autorizado, fimDaCorrida, fimDoExec, medidaDoEnsaio } from './src/regras.js';
import assert from 'node:assert/strict';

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

await t('só a ronda abre a internet, e escreve no balde de testes e em mais nenhum', () => {
  assert.equal(TAREFAS.ensaio.internet, false);
  assert.equal(TAREFAS.ronda.internet, true);
  const env = { R2_CONTA: 'c', R2_CHAVE_ID: 'i', R2_CHAVE_SEGREDO: 's', CHAVE_RONDAS: 'k' };
  const a = TAREFAS.ronda.ambiente(env);
  assert.equal(a.R2_BALDE, 'ok4sticks-dados-testes');
  assert.equal(a.ORIGEM_RONDA, 'testes');
  assert.equal(a.R2_CHAVE_ID, 'i');
  // o ensaio não leva chave nenhuma
  assert.equal(Object.keys(TAREFAS.ensaio.ambiente(env)).some((k) => /CHAVE|R2_/.test(k)), false);
});

if (falhas) { console.log(`\n${falhas} falha(s)`); process.exit(1); }
console.log('\ntudo certo');
