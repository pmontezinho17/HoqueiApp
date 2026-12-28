import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import {
	BORDA_SEGUNDOS,
	cabecalhosDoV1,
	chaveDoV1,
	naoMudou
} from './v1.js';
import { onRequest } from '../../functions/v1/[[caminho]].js';

/**
 * O `/v1` servido do R2 (fase 1 de "GitHub só código", 30/11/2026). O que estes testes guardam é
 * a promessa aos builds antigos: o mesmo endereço, o mesmo conteúdo, os mesmos cabeçalhos que os
 * ficheiros estáticos tinham.
 */
describe('a chave do R2', () => {
	it('é o caminho sem a barra inicial', () => {
		expect(chaveDoV1('/v1/aplisboa/2026-27/agenda.json')).toBe('v1/aplisboa/2026-27/agenda.json');
		expect(chaveDoV1('/v1/aplisboa/2026-27/team/abc.ics')).toBe('v1/aplisboa/2026-27/team/abc.ics');
	});

	it('recusa o que não pode ser um ficheiro nosso', () => {
		for (const c of ['/v1/', '/v1/aplisboa/', '/v1/aplisboa//agenda.json', '/v1/../x.json',
			'/v1/aplisboa/./x.json', '/v1/aplisboa/2026-27', '/v2/x.json', '/consola'])
			expect(chaveDoV1(c), c).toBe(null);
	});

	it('serve cada ficheiro da árvore publicada', () => {
		/** O raspador escreve em `web/static/v1`, e o envio para o R2 usa o caminho a partir de `web/static`. */
		const raiz = new URL('../../static/', import.meta.url).pathname;
		const ficheiros: string[] = [];
		const andar = (d: string) => {
			for (const n of readdirSync(d)) {
				const c = join(d, n);
				if (statSync(c).isDirectory()) andar(c);
				else ficheiros.push(c.slice(raiz.length - 1));
			}
		};
		andar(join(raiz, 'v1'));
		expect(ficheiros.length).toBeGreaterThan(100);
		const recusados = ficheiros.filter((f) => chaveDoV1(f) !== f.slice(1));
		expect(recusados).toEqual([]);
	});
});

describe('os cabeçalhos são os que o _headers dava ao estático', () => {
	const headers = readFileSync(new URL('../../static/_headers', import.meta.url), 'utf-8');

	it('os dados: 20 s com revalidação em fundo', () => {
		const cc = cabecalhosDoV1('v1/aplisboa/2026-27/meta.json')['Cache-Control'];
		expect(headers).toContain(`Cache-Control: ${cc}`);
		expect(cabecalhosDoV1('v1/aplisboa/2026-27/meta.json')['Content-Type']).toMatch(/^application\/json/);
	});

	it('os calendários: text/calendar e uma hora', () => {
		const c = cabecalhosDoV1('v1/aplisboa/2026-27/team/x.ics');
		expect(headers).toContain(`Content-Type: ${c['Content-Type']}`);
		expect(headers).toContain(`Cache-Control: ${c['Cache-Control']}`);
	});
});

describe('If-None-Match', () => {
	it('bate com a etiqueta, com ou sem W/, numa lista, ou com *', () => {
		expect(naoMudou('"abc"', '"abc"')).toBe(true);
		expect(naoMudou('W/"abc"', '"abc"')).toBe(true);
		expect(naoMudou('"x", "abc"', '"abc"')).toBe(true);
		expect(naoMudou('*', '"abc"')).toBe(true);
		expect(naoMudou('"x"', '"abc"')).toBe(false);
		expect(naoMudou(null, '"abc"')).toBe(false);
	});
});

describe('a Function', () => {
	const guardados = new Map<string, Response>();
	let leituras = 0;
	const objectos: Record<string, string> = { 'v1/aplisboa/2026-27/meta.json': '{"generated_at":"r2"}' };
	const r2 = {
		async get(chave: string) {
			leituras++;
			const corpo = objectos[chave];
			if (corpo === undefined) return null;
			return {
				body: corpo,
				httpEtag: '"e1"',
				uploaded: new Date('2026-11-30T12:00:00Z'),
				json: async () => JSON.parse(corpo)
			};
		}
	};
	const ASSETS = { fetch: async () => new Response('estatico', { headers: { 'X-De': 'estatico' } }) };
	const esperas: Promise<unknown>[] = [];
	const contexto = (url: string, env: object, h: Record<string, string> = {}) => ({
		request: new Request(url, { headers: h }),
		env: env as never,
		waitUntil: (p: Promise<unknown>) => void esperas.push(p)
	});

	beforeEach(() => {
		guardados.clear();
		leituras = 0;
		(globalThis as unknown as { caches: unknown }).caches = {
			default: {
				match: async (r: Request) => guardados.get(r.url)?.clone(),
				put: async (r: Request, resp: Response) => void guardados.set(r.url, resp)
			}
		};
	});
	afterEach(() => {
		delete (globalThis as unknown as { caches?: unknown }).caches;
	});

	it('sem a ligação ao R2, serve o estático — publicá-la não muda nada até a ligação existir', async () => {
		const r = await onRequest(contexto('https://hoquei.pages.dev/v1/aplisboa/2026-27/meta.json', { ASSETS }));
		expect(await r.text()).toBe('estatico');
	});

	it('com a ligação, serve o R2 com os cabeçalhos do contrato', async () => {
		const r = await onRequest(
			contexto('https://hoquei.pages.dev/v1/aplisboa/2026-27/meta.json', { ASSETS, DADOS_V1: r2 })
		);
		expect(await r.text()).toBe('{"generated_at":"r2"}');
		expect(r.headers.get('X-Dados')).toBe('r2');
		expect(r.headers.get('ETag')).toBe('"e1"');
		expect(r.headers.get('Cache-Control')).toBe('public, max-age=20, stale-while-revalidate=600');
		expect(r.headers.get('Content-Type')).toMatch(/^application\/json/);
	});

	it('a borda guarda 5 s, e o segundo pedido não lê o R2 — nem com outro ?t=', async () => {
		const env = { ASSETS, DADOS_V1: r2 };
		await onRequest(contexto('https://hoquei.pages.dev/v1/aplisboa/2026-27/meta.json?t=1', env));
		await Promise.all(esperas);
		const guardada = guardados.get('https://hoquei.pages.dev/v1/aplisboa/2026-27/meta.json');
		expect(guardada?.headers.get('Cache-Control')).toBe(`public, max-age=${BORDA_SEGUNDOS}`);
		const r = await onRequest(contexto('https://hoquei.pages.dev/v1/aplisboa/2026-27/meta.json?t=2', env));
		expect(await r.text()).toBe('{"generated_at":"r2"}');
		expect(r.headers.get('Cache-Control')).toBe('public, max-age=20, stale-while-revalidate=600');
		expect(leituras).toBe(1);
	});

	it('responde 304 a quem já tem a versão', async () => {
		const r = await onRequest(
			contexto('https://hoquei.pages.dev/v1/aplisboa/2026-27/meta.json', { ASSETS, DADOS_V1: r2 },
				{ 'If-None-Match': '"e1"' })
		);
		expect(r.status).toBe(304);
		expect(r.headers.get('ETag')).toBe('"e1"');
	});

	it('um endereço mal codificado é o estático, e não um 500', async () => {
		const r = await onRequest(
			contexto('https://hoquei.pages.dev/v1/aplisboa/%zz.json', { ASSETS, DADOS_V1: r2 })
		);
		expect(await r.text()).toBe('estatico');
	});

	it('o que o R2 ainda não tem vem do estático, e não um 404', async () => {
		const r = await onRequest(
			contexto('https://hoquei.pages.dev/v1/aplisboa/2026-27/agenda.json', { ASSETS, DADOS_V1: r2 })
		);
		expect(await r.text()).toBe('estatico');
	});

	it('o anfitrião não escolhe os dados: o antigo site do ensaio serve o mesmo que os outros', async () => {
		// o site do ensaio (23/12 a 28/12/2026) servia o ensaio de avarias mais recente pelo ponteiro
		// `ensaio-avarias/actual.json`; apagou-se depois de o dono o validar. Com o ponteiro ainda no
		// balde, nenhum anfitrião pode voltar a lê-lo
		objectos['ensaio-avarias/actual.json'] = JSON.stringify({ prefixo: 'ensaio-avarias/2026-12-23T1800/' });
		objectos['ensaio-avarias/2026-12-23T1800/v1/aplisboa/2026-27/agenda.json'] = '{"jogos":"do ensaio"}';
		objectos['v1/aplisboa/2026-27/agenda.json'] = '{"jogos":"do balde"}';
		try {
			for (const h of ['ensaio.hoquei.pages.dev', 'testes.hoquei.pages.dev', 'hoquei.pages.dev']) {
				guardados.clear();
				const r = await onRequest(
					contexto(`https://${h}/v1/aplisboa/2026-27/agenda.json`, { ASSETS, DADOS_V1: r2 })
				);
				expect(await r.text(), h).toBe('{"jogos":"do balde"}');
				expect(r.headers.get('X-Dados'), h).toBe('r2');
			}
		} finally {
			delete objectos['ensaio-avarias/actual.json'];
			delete objectos['ensaio-avarias/2026-12-23T1800/v1/aplisboa/2026-27/agenda.json'];
			delete objectos['v1/aplisboa/2026-27/agenda.json'];
		}
	});
});
