import { describe, expect, it } from 'vitest';
import { onRequestGet } from '../../functions/consola.js';

/**
 * As duas acções da consola — forçar uma leitura e ensaiar o aviso — passam pela ligação de
 * serviço desde 29/11/2026, porque o observador deixou de as aceitar sem chave a quem chega
 * pelo `workers.dev` (ver `podeAgir` no `worker/observador`).
 */
describe('as acções da consola chegam ao observador pela ligação de serviço', () => {
	const pedir = (acao: string) =>
		new Request(`https://hoquei.pages.dev/consola?chave=certa&acao=${acao}`);

	it('usa a ligação, com o endereço interno que o observador reconhece', async () => {
		const pedidos: string[] = [];
		const env = {
			CHAVE_CONTAGENS: 'certa',
			OBSERVADOR_LIGACAO: {
				fetch: async (endereco: RequestInfo | URL) => {
					pedidos.push(String(endereco));
					return new Response('{"ok":true}');
				}
			}
		};
		const r = await onRequestGet({ request: pedir('ensaio'), env });
		expect(r.status).toBe(200);
		expect(pedidos).toEqual(['https://observador/verificar-aviso']);
	});

	it('sem a ligação, um 401 do observador diz o que falta em vez de um 502 mudo', async () => {
		const original = globalThis.fetch;
		globalThis.fetch = async () => new Response('chave errada', { status: 401 });
		try {
			const r = await onRequestGet({ request: pedir('observar'), env: { CHAVE_CONTAGENS: 'certa' } });
			expect(r.status).toBe(502);
			expect((await r.json()).erro).toMatch(/OBSERVADOR_LIGACAO/);
		} finally {
			globalThis.fetch = original;
		}
	});
});
