/**
 * Testes das duas funções puras, que é onde vive a lógica: `node teste.mjs`.
 *
 * Sem rede e sem KV de propósito — o que pode estar errado é a comparação de retratos, e
 * essa testa-se com objectos.
 */
import assert from 'node:assert';
import { diferencas, emLisboa, retrato } from './src/index.js';

const agenda = {
	jogos: [
		{ id: 1, data: '2026-10-08', hora: '20:00:00', casa: 'A', fora: 'B', gc: null, gf: null },
		{ id: 2, data: '2026-10-08', hora: '20:30:00', casa: 'C', fora: 'D', gc: 1, gf: 0, ao_vivo: true,
		  situacao: '1ª Parte (4:12)' },
		{ id: 3, data: '2026-10-09', hora: '20:00:00', casa: 'E', fora: 'F', gc: null, gf: null }
	]
};

const hoje = retrato(agenda, '2026-10-08');
assert.deepStrictEqual(Object.keys(hoje), ['1', '2'], 'só os jogos do dia pedido');
assert.strictEqual(hoje[2].v, true);
assert.strictEqual(hoje[1].h, '20:00');

// primeira leitura: cada jogo é um evento, e o carimbo também
const primeira = diferencas(undefined, hoje, undefined, 'carimbo-1');
assert.strictEqual(primeira.filter((e) => e.tipo === 'jogo').length, 2);
assert.strictEqual(primeira.filter((e) => e.tipo === 'publicacao').length, 1);

// nada mudou: nenhum evento, e é isto que poupa as escritas no KV
assert.deepStrictEqual(diferencas(hoje, hoje, 'carimbo-1', 'carimbo-1'), []);

// um golo
const depois = JSON.parse(JSON.stringify(hoje));
depois[2].gc = 2;
const golo = diferencas(hoje, depois, 'carimbo-1', 'carimbo-2');
assert.strictEqual(golo.length, 2, 'o golo e a publicação nova');
const r = golo.find((e) => e.tipo === 'resultado');
assert.strictEqual(r.de, '1-0');
assert.strictEqual(r.para, '2-0');

// o apito final apaga a marca de ao vivo
const fim = JSON.parse(JSON.stringify(depois));
fim[2].v = false;
fim[2].s = null;
const apito = diferencas(depois, fim, 'carimbo-2', 'carimbo-2');
assert.deepStrictEqual(apito, [{ tipo: 'ao_vivo', id: 2, aceso: false, situacao: null }]);

// a situação a mudar sem a marca mudar é um evento mais fraco, e não se confunde com o apito
const meio = JSON.parse(JSON.stringify(depois));
meio[2].s = '2ª Parte (1:00)';
assert.strictEqual(diferencas(depois, meio, 'c', 'c')[0].tipo, 'situacao');

// a data em Lisboa, não em UTC: às 23:30 de Londres já é o dia seguinte em Lisboa
assert.strictEqual(emLisboa(new Date('2026-10-08T22:30:00Z')).dia, '2026-10-08');
assert.strictEqual(emLisboa(new Date('2026-10-08T23:30:00Z')).dia, '2026-10-09');

console.log('observador: 11 asserções, todas passaram');

// ─── os deltas de pedidos ─────────────────────────────────────────────────────────────
import { deltas } from './src/index.js';

// primeira leitura do dia: tudo o que o total diz é novo
assert.deepStrictEqual(deltas(undefined, { ficha: 12, calendario: 3 }, false), {
	ficha: 12,
	calendario: 3
});

// leitura seguinte, mais pedidos: só a diferença, e só do que cresceu
assert.deepStrictEqual(
	deltas({ ficha: 12, calendario: 3 }, { ficha: 20, calendario: 3 }, true),
	{ ficha: 8 }
);

// nada mudou: nada a somar
assert.deepStrictEqual(
	deltas({ ficha: 22, calendario: 3 }, { ficha: 22, calendario: 3 }, true),
	{}
);

// uma corrida nova parte de um ficheiro mais antigo e o total **desce**: conta-se o valor
// novo inteiro, e não uma diferença negativa
assert.deepStrictEqual(deltas({ ficha: 22 }, { ficha: 5 }, true), { ficha: 5 });

// dia novo: o total anterior era de ontem e não se subtrai
assert.deepStrictEqual(deltas({ ficha: 22 }, { ficha: 4 }, false), { ficha: 4 });

// **A passagem da meia-noite**, que foi onde isto se partiu a 10/10/2026.
//
// O `meta.json` publicado traz o contador do dia a que os pedidos pertencem. Quando o dia do
// observador já virou e o do contador ainda não, os dois não coincidem — e a pergunta certa
// não é "é hoje?" mas "é o mesmo dia do contador de antes?".
assert.deepStrictEqual(
	deltas({ ficha: 20 }, { ficha: 22 }, true),
	{ ficha: 2 },
	'mesmo dia no contador: subtrai-se'
);
assert.deepStrictEqual(
	deltas({ ficha: 233 }, { ficha: 77 }, false),
	{ ficha: 77 },
	'dia novo no contador: o total novo é todo novo'
);

console.log('observador: deltas de pedidos, 7 asserções, todas passaram');

// ─── um jogo acabado não está a decorrer ───────────────────────────────────────────────
import { saude } from './src/index.js';

const ag2 = (jogos) => ({ jogos });
const jg = (hora, extra = {}) => ({ id: 1, data: '2026-10-08', hora, gc: null, gf: null, ...extra });

// 22:35, jogo das 20:00 **acabado**: nada a decorrer, logo a publicação velha não é problema
let sa = saude(ag2([jg('20:00', { gc: 3, gf: 1 })]), '2026-10-08', '22:35',
	'2026-10-08T21:26:00Z', Date.parse('2026-10-08T21:35:00Z'));
assert.strictEqual(sa.a_decorrer, 0, 'um jogo com resultado e sem marca já acabou');
assert.strictEqual(sa.publicacao_velha, false);
assert.strictEqual(sa.estado, 'verde', 'era isto que ficava vermelho todas as noites');

// o mesmo jogo, ainda marcado como ao vivo: está a decorrer, e aí 9 minutos sem publicar é mau
sa = saude(ag2([jg('20:00', { gc: 3, gf: 1, ao_vivo: true })]), '2026-10-08', '21:00',
	'2026-10-08T19:51:00Z', Date.parse('2026-10-08T20:00:00Z'));
assert.strictEqual(sa.a_decorrer, 1);
assert.strictEqual(sa.publicacao_velha, true);
assert.strictEqual(sa.estado, 'vermelho');

// um jogo sem resultado dentro da janela continua a contar como a decorrer
sa = saude(ag2([jg('20:00')]), '2026-10-08', '20:30', '2026-10-08T19:29:00Z',
	Date.parse('2026-10-08T19:30:00Z'));
assert.strictEqual(sa.a_decorrer, 1);

// e duas horas depois sem resultado é o alarme que se quer mesmo
sa = saude(ag2([jg('20:00')]), '2026-10-08', '22:10', '2026-10-08T21:09:00Z',
	Date.parse('2026-10-08T21:10:00Z'));
assert.deepStrictEqual(sa.sem_resultado, [1]);
assert.strictEqual(sa.estado, 'vermelho');

console.log('observador: saúde, 8 asserções, todas passaram');

// ── as idas à APL, registadas por quem as fez (B9.31) ──────────────────────────────────
import { agruparIdas, validarRonda } from './src/index.js';

const agora = Date.parse('2026-10-30T03:00:00Z');
// a ronda das 00:30 de 30/10/2026: pediu, não publicou, e conta
let ra = validarRonda(
	{ origem: 'producao', quando: '2026-10-30T02:44:51+00:00',
	  por_tipo: { calendario: 37, competiciones: 2 }, falhados: 0, corrida: '40993445344' },
	agora
);
assert.deepStrictEqual(ra, {
	dia: '2026-10-30', hora: '02:44:51', origem: 'producao', total: 39, falhados: 0,
	por_tipo: { calendario: 37, competiciones: 2 }, corrida: '40993445344'
});
// a hora é a de Lisboa: no verão, 23:30 UTC já é o dia seguinte
ra = validarRonda({ origem: 'aovivo', quando: '2026-10-10T23:30:00Z', por_tipo: { ficha: 3 } },
	Date.parse('2026-10-11T00:00:00Z'));
assert.strictEqual(ra.dia, '2026-10-11');
assert.strictEqual(ra.hora, '00:30:00');

// o que não tem a forma de uma ronda não entra
const base = { origem: 'producao', quando: '2026-10-30T02:44:51Z', por_tipo: { ficha: 1 } };
assert.strictEqual(validarRonda({ ...base, origem: 'portatil' }, agora), null, 'origem desconhecida');
// as ligas nacionais contam à parte, com o mesmo servidor por trás
// e o hp.fpp.pt, que é outro servidor, com origens suas (21/11/2026)
for (const o of ['producao_fpp', 'aovivo_fpp', 'testes_fpp', 'aovivo_hp', 'testes_hp'])
	assert.strictEqual(validarRonda({ ...base, origem: o }, agora)?.origem, o, o);
assert.strictEqual(validarRonda({ ...base, por_tipo: {} }, agora), null, 'sem pedidos');
assert.strictEqual(validarRonda({ ...base, por_tipo: { ficha: 0 } }, agora), null, 'só zeros');
assert.strictEqual(validarRonda({ ...base, por_tipo: { ficha: 1.5 } }, agora), null, 'não inteiro');
assert.strictEqual(validarRonda({ ...base, por_tipo: { ficha: 99999 } }, agora), null, 'absurdo');
assert.strictEqual(validarRonda({ ...base, por_tipo: { 'DROP TABLE': 1 } }, agora), null, 'tipo esquisito');
assert.strictEqual(validarRonda({ ...base, quando: '2026-10-20T00:00:00Z' }, agora), null, 'velho de mais');
assert.strictEqual(validarRonda(null, agora), null);

const idas = agruparIdas([
	{ hora: '02:44:51', origem: 'producao', total: 39, por_tipo: '{"calendario":37,"competiciones":2}' },
	{ hora: '21:00:30', origem: 'aovivo', total: 3, por_tipo: '{"ficha":3}' },
	{ hora: '21:01:00', origem: 'aovivo', total: 2, por_tipo: '{"ficha":2}' },
	{ hora: '21:10:00', origem: 'testes', total: 40, por_tipo: '{"calendario":37,"competiciones":2,"clasificacion":1}' }
]);
assert.deepStrictEqual(idas.horas[2], { calendario: 37, competiciones: 2 });
assert.deepStrictEqual(idas.horas[21], { ficha: 5, calendario: 37, competiciones: 2, clasificacion: 1 });
assert.strictEqual(idas.rondas, 4);
assert.deepStrictEqual(idas.por_origem.aovivo, { rondas: 2, pedidos: 5 });

console.log('observador: idas à APL, 15 asserções, todas passaram');

// --- os totais das rondas (22/11/2026), contra um SQLite verdadeiro -----------------------
import { DatabaseSync } from 'node:sqlite';
import { SQL_TOTAIS, dosTotais } from './src/index.js';

const bd = new DatabaseSync(':memory:');
bd.exec(`CREATE TABLE ronda_fonte (id INTEGER PRIMARY KEY AUTOINCREMENT, dia TEXT NOT NULL,
  hora TEXT NOT NULL, origem TEXT NOT NULL, total INTEGER NOT NULL, falhados INTEGER NOT NULL
  DEFAULT 0, por_tipo TEXT NOT NULL, corrida TEXT)`);
for (const q of SQL_TOTAIS.criar) bd.exec(q);
const origens = ['producao', 'aovivo', 'testes_fpp', 'testes_hp'];
const tiposDe = (o) => (o === 'testes_hp' ? ['jogos_do_dia', 'timeline'] : ['ficha', 'calendario']);
const rondasGuardadas = [];
let semente = 7;
const acaso = (n) => ((semente = (semente * 1103515245 + 12345) % 2147483648) % n);
const inserir = bd.prepare(
	'INSERT INTO ronda_fonte (dia, hora, origem, total, por_tipo) VALUES (?, ?, ?, ?, ?)'
);
function umaRonda(dia) {
	const origem = origens[acaso(origens.length)];
	const por_tipo = Object.fromEntries(tiposDe(origem).map((t) => [t, 1 + acaso(9)]));
	const total = Object.values(por_tipo).reduce((a, b) => a + b, 0);
	const hora = `${String(acaso(24)).padStart(2, '0')}:${String(acaso(60)).padStart(2, '0')}:00`;
	inserir.run(dia, hora, origem, total, JSON.stringify(por_tipo));
	rondasGuardadas.push({ dia, hora, origem, total, por_tipo: JSON.stringify(por_tipo) });
	return { dia, hora, origem, total, por_tipo };
}
const diasDoTeste = ['2026-11-20', '2026-11-21', '2026-11-22'];
// antes da publicação: rondas só na ronda_fonte, e a primeira depois reconstrói tudo
for (let i = 0; i < 300; i++) umaRonda(diasDoTeste[acaso(2)]);
const reconstruir = () =>
	SQL_TOTAIS.reconstruir.forEach((q, i, todas) =>
		i === todas.length - 1 ? bd.prepare(q).run('agora') : bd.exec(q)
	);
reconstruir();
// duas a reconstruir ao mesmo tempo dão o mesmo: a reconstrução apaga antes de somar
reconstruir();
assert.ok(bd.prepare(SQL_TOTAIS.marca).get(), 'a marca fica');
// depois: cada ronda soma-se
for (let i = 0; i < 200; i++) {
	const r = umaRonda(diasDoTeste[acaso(3)]);
	for (const [tipo, n] of Object.entries(r.por_tipo))
		bd.prepare(SQL_TOTAIS.somarHora).run(r.dia, Number(r.hora.slice(0, 2)), r.origem, tipo, n);
	bd.prepare(SQL_TOTAIS.somarDia).run(r.dia, r.origem, r.total);
}
for (const dia of diasDoTeste) {
	const esperado = agruparIdas(rondasGuardadas.filter((r) => r.dia === dia));
	const lido = dosTotais(
		bd.prepare(SQL_TOTAIS.horasDoDia).all(dia),
		bd.prepare(SQL_TOTAIS.origensDoDia).all(dia)
	);
	assert.deepStrictEqual(JSON.parse(JSON.stringify(lido)), JSON.parse(JSON.stringify(esperado)), `o dia ${dia}`);
}
// e os dias anteriores dão o mesmo que o json_each sobre a ronda_fonte
const antigo = bd
	.prepare(
		`SELECT r.dia AS dia, j.key AS tipo, SUM(j.value) AS n FROM ronda_fonte r,
		 json_each(r.por_tipo) j WHERE r.dia IN (?, ?, ?) GROUP BY r.dia, j.key ORDER BY 1, 2`
	)
	.all(...diasDoTeste);
const novo = bd
	.prepare(`${SQL_TOTAIS.porDia('?, ?, ?')} ORDER BY 1, 2`)
	.all(...diasDoTeste);
assert.deepStrictEqual(JSON.parse(JSON.stringify(novo)), JSON.parse(JSON.stringify(antigo)));
assert.strictEqual(dosTotais([], []), null, 'um dia sem rondas é null, como antes');

console.log('observador: totais das rondas, 6 asserções, todas passaram');

// ─── Quem pode mandar fazer (podeAgir) ───────────────────────────────────────────────────
//
// O `timingSafeEqual` é da Cloudflare e não existe no Node; aqui basta comparar os bytes.
import { podeAgir } from './src/index.js';
crypto.subtle.timingSafeEqual ??= (a, b) => a.byteLength === b.byteLength && a.every((x, i) => x === b[i]);
{
	const env = { CHAVE_RONDAS: 'segredo' };
	const de = (endereco, cabecalhos = {}) => new Request(endereco, { headers: cabecalhos });
	const fora = 'https://hoquei-observador.torneiopa.workers.dev/verificar-aviso';

	assert.strictEqual(await podeAgir(de('https://observador/observar'), env), true,
		'a ligação de serviço do relógio entra sem chave');
	assert.strictEqual(await podeAgir(de(fora), env), false, 'de fora, sem chave, não entra');
	assert.strictEqual(await podeAgir(de(fora, { Authorization: 'Bearer errado' }), env), false);
	assert.strictEqual(await podeAgir(de(fora, { Authorization: 'Bearer segredo' }), env), true,
		'as Actions entram com a CHAVE_RONDAS');
	assert.strictEqual(await podeAgir(de(fora, { Authorization: 'Bearer ' }), {}), false,
		'um Worker sem a chave posta não abre a porta a ninguém de fora');
	console.log('observador: podeAgir, 5 asserções, todas passaram');
}
