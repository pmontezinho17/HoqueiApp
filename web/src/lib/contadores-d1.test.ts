import { describe, expect, it } from 'vitest';
// os próprios ficheiros que correm na Cloudflare, não uma cópia da sua lógica
import { onRequest } from '../../functions/_middleware.js';
import { onRequestGet as contar } from '../../functions/contar.js';
import { onRequestGet as ler } from '../../functions/contagens.js';

/**
 * As escritas dos contadores, agora que são SQL.
 *
 * **Porque é que isto vale um teste e as chaves do KV não valiam:** uma chave errada perdia
 * uma contagem, e uma contagem perdida não é motivo para nada. Uma instrução SQL errada
 * atira — e, pior, uma instrução *certa mas incompleta* escreve na linha errada em silêncio.
 * O que estes testes fixam é a forma do comando: o `ON CONFLICT` que faz a soma, e os valores
 * que lhe são ligados pela ordem certa.
 *
 * Foi verificado assim, e não com um `wrangler pages dev`, porque isto fica a correr para
 * sempre: um servidor local a mão prova uma vez e não protege o próximo que passar aqui.
 */

const TELEMOVEL =
	'Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36';

/** Um D1 de mentira que guarda o que lhe mandaram, e nada mais. */
function d1Falso({ atira = false } = {}) {
	/** @type {{ sql: string; valores: unknown[] }[]} */
	const escritas: { sql: string; valores: unknown[] }[] = [];
	const declaracao = (sql: string) => ({
		bind: (...valores: unknown[]) => ({
			sql,
			valores,
			run: async () => {
				if (atira) throw new Error('D1_ERROR: sem ligação');
				escritas.push({ sql, valores });
				return { success: true };
			}
		})
	});
	// o `batch` guarda as declarações pela ordem em que lhe chegam, como o D1 as aplica
	const batch = async (ds: { sql: string; valores: unknown[] }[]) => {
		if (atira) throw new Error('D1_ERROR: sem ligação');
		for (const d of ds) escritas.push({ sql: d.sql, valores: d.valores });
		return ds.map(() => ({ success: true }));
	};
	return { escritas, prepare: declaracao, batch };
}

/**
 * O contexto que a Cloudflare passa a uma Function, com o `waitUntil` a ser coleccionável.
 *
 * O `env` sai daqui com o tipo que a Function declara. O duplo de D1 só implementa o que
 * estes caminhos usam — `prepare`/`bind`/`run` e `batch` — e não as dezenas de métodos de um
 * `D1Database` a sério; forçar o tipo aqui, num ficheiro de teste, é mais honesto do que
 * alargar a assinatura da Function para caber num duplo.
 */
function contexto(url: string, env: unknown, cabecalhos: Record<string, string> = {}) {
	const esperas: Promise<unknown>[] = [];
	return {
		pedido: {
			// um telemóvel a sério por omissão: sem `User-Agent` é robô desde 31/12/2026
			request: new Request(`https://hoquei.pages.dev${url}`, {
				headers: { 'User-Agent': TELEMOVEL, ...cabecalhos }
			}),
			env: env as { DADOS?: import('@cloudflare/workers-types').D1Database },
			next: async () => new Response('ok'),
			waitUntil: (p: Promise<unknown>) => void esperas.push(p)
		},
		// a contagem corre **depois** de a resposta sair: é isso que o `waitUntil` garante, e
		// é por isso que o teste tem de esperar por ele à mão
		acabar: () => Promise.all(esperas)
	};
}

describe('o contador de ecrãs escreve na tabela visita', () => {
	it('soma um à linha do dia e do ecrã, sem a substituir', async () => {
		const bd = d1Falso();
		const { pedido, acabar } = contexto('/clube', { DADOS: bd }, { 'Sec-Fetch-Mode': 'navigate' });
		const r = await onRequest(pedido);
		await acabar();

		expect(r.status).toBe(200);
		expect(bd.escritas).toHaveLength(1);
		// a soma tem de estar no comando: um `INSERT` simples rebentava na segunda visita e um
		// `REPLACE` punha o contador a 1 outra vez
		expect(bd.escritas[0].sql).toMatch(/ON CONFLICT \(dia, ecra\) DO UPDATE SET n = n \+ 1/);
		expect(bd.escritas[0].valores[1]).toBe('/clube');
		// a data de Lisboa, com os dois dígitos: 'AAAA-MM-DD'
		expect(bd.escritas[0].valores[0]).toMatch(/^\d{4}-\d{2}-\d{2}$/);
	});

	it('sem ligação à base de dados serve a página e não conta', async () => {
		const { pedido, acabar } = contexto('/clube', {}, { 'Sec-Fetch-Mode': 'navigate' });
		const r = await onRequest(pedido);
		await acabar();
		expect(r.status).toBe(200);
	});

	it('um erro da base de dados não chega ao ecrã de ninguém', async () => {
		const bd = d1Falso({ atira: true });
		const { pedido, acabar } = contexto('/jogo/1', { DADOS: bd }, { 'Sec-Fetch-Mode': 'navigate' });
		const r = await onRequest(pedido);
		await expect(acabar()).resolves.toBeDefined();
		expect(r.status).toBe(200);
	});
});

describe('o contador de aparelhos escreve na tabela aparelho', () => {
	it('um aparelho novo soma um ao total e um aos novos', async () => {
		const bd = d1Falso();
		const { pedido, acabar } = contexto('/contar?novo=1', { DADOS: bd });
		const r = await contar(pedido);
		await acabar();

		expect(r.status).toBe(204);
		expect(bd.escritas[0].sql).toMatch(/total = total \+ 1, novos = novos \+ \?/);
		// o `1` aparece duas vezes de propósito: uma no `VALUES` do primeiro aparelho do dia,
		// outra no `DO UPDATE` dos seguintes
		expect(bd.escritas[0].valores.slice(1)).toEqual([1, 1]);
	});

	it('um aparelho conhecido soma ao total e não aos novos', async () => {
		const bd = d1Falso();
		const { pedido, acabar } = contexto('/contar?novo=0', { DADOS: bd });
		await contar(pedido);
		await acabar();
		expect(bd.escritas[0].valores.slice(1)).toEqual([0, 0]);
	});

	/**
	 * A hora entra na mesma `batch` que o dia. Se as duas escritas se separassem, a soma das
	 * horas deixava de bater com o total do dia e nenhum dos dois números seria de confiar.
	 */
	it('a mesma entrada grava também a hora, na mesma ida à base de dados', async () => {
		const bd = d1Falso();
		const { pedido, acabar } = contexto('/contar?novo=1', { DADOS: bd });
		await contar(pedido);
		await acabar();

		// três desde 21/10/2026: o dia, a hora e o tipo de aparelho, todas na mesma `batch`
		expect(bd.escritas).toHaveLength(3);
		expect(bd.escritas[1].sql).toMatch(/INSERT INTO entrada_hora/);
		const [dia, hora, novos, volta] = bd.escritas[1].valores as [string, number, number, number];
		expect(dia).toBe(bd.escritas[0].valores[0]); // o mesmo dia nas duas linhas
		expect(hora).toBeGreaterThanOrEqual(0);
		expect(hora).toBeLessThanOrEqual(23);
		// um aparelho é novo **ou** de volta, nunca os dois nem nenhum
		expect(novos + volta).toBe(1);
		expect(novos).toBe(1);
	});

	it('um aparelho conhecido conta na coluna de quem volta', async () => {
		const bd = d1Falso();
		const { pedido, acabar } = contexto('/contar?novo=0', { DADOS: bd });
		await contar(pedido);
		await acabar();
		const [, , novos, volta] = bd.escritas[1].valores as [string, number, number, number];
		expect([novos, volta]).toEqual([0, 1]);
	});

	it('responde 204 sem corpo mesmo sem base de dados ligada', async () => {
		const { pedido } = contexto('/contar?novo=1', {});
		const r = await contar(pedido);
		expect(r.status).toBe(204);
		expect(await r.text()).toBe('');
	});
});

describe('o endereço de leitura das contagens', () => {
	/** Um D1 de mentira que responde a um `batch` com as linhas que lhe dermos. */
	// três consultas desde 21/10/2026: visitas, aparelhos e tipos de aparelho
	const d1Lido = (visitas: unknown[], aparelhos: unknown[], tipos: unknown[] = []) =>
		({
			prepare: () => ({ bind: () => ({}) }),
			batch: async () => [{ results: visitas }, { results: aparelhos }, { results: tipos }]
		}) as unknown as import('@cloudflare/workers-types').D1Database;

	it('sem chave não admite que existe', async () => {
		const r = await ler({
			request: new Request('https://hoquei.pages.dev/contagens'),
			env: { CHAVE_CONTAGENS: 'certa', DADOS: d1Lido([], []) }
		});
		// 404 e não 403: um 403 confirmava o endereço a quem o andasse a sondar
		expect(r.status).toBe(404);
	});

	it('multiplica as aberturas por 10 e deixa os ecrãs como estão', async () => {
		const r = await ler({
			request: new Request('https://hoquei.pages.dev/contagens?chave=certa&dias=2'),
			env: {
				CHAVE_CONTAGENS: 'certa',
				DADOS: d1Lido(
					[
						{ dia: '2026-10-08', ecra: 'aberturas', n: 69 },
						{ dia: '2026-10-08', ecra: '/clube', n: 18 }
					],
					[{ dia: '2026-10-08', total: 14, novos: 12 }],
					[
						{ dia: '2026-10-08', tipo: 'ios', n: 9 },
						{ dia: '2026-10-08', tipo: 'android', n: 4 },
						{ dia: '2026-10-08', tipo: 'computador', n: 1 }
					]
				)
			}
		});
		const d = (
			await r.json()
		) as { dias: Record<string, Record<string, number>> };
		// a amostra é 1 em 10: guardar 69 e mostrar 69 seria mentir por omissão
		expect(d.dias['2026-10-08'].aberturas).toBe(690);
		expect(d.dias['2026-10-08']['/clube']).toBe(18);
		expect(d.dias['2026-10-08'].aparelhos).toBe(14);
		expect(d.dias['2026-10-08'].novos).toBe(12);
		// e os tipos, cuja soma bate com o total porque entram na mesma escrita
		expect(d.dias['2026-10-08'].ios).toBe(9);
		expect(d.dias['2026-10-08'].android).toBe(4);
		expect(d.dias['2026-10-08'].computador).toBe(1);
		expect(9 + 4 + 1).toBe(d.dias['2026-10-08'].aparelhos);
	});
});

describe('o tipo de aparelho entra na mesma escrita', () => {
	/**
	 * Pedido do dono a 21/10/2026. Entra na mesma `batch` que o total pela mesma razão que a
	 * hora: assim a soma dos quatro rótulos de um dia é, por construção, o total desse dia.
	 */
	it('grava o rótulo do User-Agent, e não a cadeia', async () => {
		const bd = d1Falso();
		const { pedido, acabar } = contexto('/contar?novo=1', { DADOS: bd }, {
			'User-Agent':
				'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 Safari/604.1'
		});
		await contar(pedido);
		await acabar();

		const linha = bd.escritas.find((e) => /INSERT INTO aparelho_tipo/.test(e.sql));
		expect(linha, 'o tipo de aparelho não foi gravado').toBeTruthy();
		expect(linha!.valores[1]).toBe('ios');
		// a cadeia do User-Agent não pode aparecer em escrita nenhuma
		for (const e of bd.escritas)
			for (const v of e.valores) expect(String(v)).not.toContain('AppleWebKit');
	});

	it('sem User-Agent não conta nada, em vez de gravar `outro`', async () => {
		// Gravava `outro` até 31/12/2026. Todos os browsers mandam o cabeçalho; quem não o manda
		// é um programa — ver o pico de 29/12 no `nomeDoRobo`.
		const bd = d1Falso();
		const { pedido, acabar } = contexto('/contar?novo=0', { DADOS: bd }, { 'User-Agent': '' });
		const r = await contar(pedido);
		await acabar();
		expect(r.status).toBe(204);
		expect(bd.escritas).toHaveLength(0);
	});
});

/**
 * **O pico de 29/12/2026, no próprio contador.** 925 dos 995 "aparelhos" desse dia eram um
 * indexador, e as sessões subiram com eles (1 025). Um robô responde 204 como toda a gente —
 * não se lhe diz nada — e não escreve em tabela nenhuma.
 */
describe('o /contar não conta robôs', () => {
	const BING =
		'Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm) Chrome/116.0 Safari/537.36';

	for (const url of ['/contar?novo=1', '/contar?novo=0', '/contar?sessao=1'])
		it(`${url} com um robô não escreve`, async () => {
			const bd = d1Falso();
			const { pedido, acabar } = contexto(url, { DADOS: bd }, { 'User-Agent': BING });
			const r = await contar(pedido);
			await acabar();
			expect(r.status).toBe(204);
			expect(bd.escritas).toHaveLength(0);
		});

	it('e uma página aberta por um robô escreve na tabela robo, não na visita', async () => {
		const bd = d1Falso();
		const { pedido, acabar } = contexto(
			'/jogo/123',
			{ DADOS: bd },
			{ 'User-Agent': BING, 'Sec-Fetch-Mode': 'navigate' }
		);
		const r = await onRequest(pedido);
		await acabar();
		expect(r.status).toBe(200);
		expect(bd.escritas).toHaveLength(1);
		expect(bd.escritas[0].sql).toMatch(/INSERT INTO robo .*ON CONFLICT \(dia, nome\) DO UPDATE SET n = n \+ 1/s);
		expect(bd.escritas[0].valores[1]).toBe('bingbot');
	});
});
