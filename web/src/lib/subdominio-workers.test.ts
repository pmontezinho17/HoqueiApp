import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

/**
 * **Todos os endereços `workers.dev` do repositório usam o mesmo subdomínio, e é o da conta.**
 *
 * A Cloudflare dá **um** subdomínio `workers.dev` por conta. Até janeiro de 2027 o desta conta
 * era `torneiopa`, de uma aplicação anterior do dono, e passou a `ok4sticks` a pedido dele.
 * Mudá-lo no painel faz os endereços antigos deixarem de responder, sem redireccionamento, e
 * o repositório tinha o nome escrito em 20 ficheiros: workflows, o raspador, o observador, a
 * consola, um script. Um que ficasse para trás era um ciclo ao vivo a falhar num dia de jogos.
 *
 * Este teste não prova que o subdomínio da conta é este — isso só se vê a pedir aos Workers
 * depois da troca. Prova que ninguém escreve outro, nem o antigo, num ficheiro novo.
 */
const SUBDOMINIO = 'ok4sticks';

describe('os endereços dos Workers', () => {
	const raiz = new URL('../../../', import.meta.url);
	const ficheiros = execFileSync('git', ['ls-files', '.github', 'worker', 'scripts', 'scraper', 'web/functions', 'web/src'], {
		cwd: raiz,
		encoding: 'utf-8'
	})
		.split('\n')
		.filter((f) => f && !f.endsWith('subdominio-workers.test.ts'));
	const encontrados = ficheiros.flatMap((f) =>
		[...readFileSync(new URL(f, raiz), 'utf-8').matchAll(/https:\/\/[a-z0-9-]+\.([a-z0-9-]+)\.workers\.dev/g)].map(
			(m) => ({ f, subdominio: m[1] })
		)
	);

	it('encontra endereços, senão este teste não diz nada', () => {
		expect(encontrados.length).toBeGreaterThan(20);
	});

	it(`usam todos o subdomínio da conta, ${SUBDOMINIO}`, () => {
		const outros = encontrados.filter((e) => e.subdominio !== SUBDOMINIO);
		expect(outros, JSON.stringify(outros)).toEqual([]);
	});
});
