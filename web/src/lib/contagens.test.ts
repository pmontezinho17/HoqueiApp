import { describe, expect, it } from 'vitest';
// JavaScript puro e tipado por JSDoc: é o próprio ficheiro que corre na Cloudflare
import { AMOSTRA, ecraDe, oQueContar } from '../../functions/_middleware.js';

const pedido = (url: string, cabecalhos: Record<string, string> = {}, method = 'GET') =>
	new Request(`https://hoquei.pages.dev${url}`, { method, headers: cabecalhos });

const navegacao = (url: string) => pedido(url, { 'Sec-Fetch-Mode': 'navigate' });

/**
 * Testa o **próprio ficheiro** que corre na Cloudflare, e não uma cópia da sua lógica: é
 * importado de `functions/`. Uma segunda implementação para testar não testa nada.
 */
describe('o que o contador do servidor conta', () => {
	it('agrega os segmentos variáveis: uma equipa não é uma chave', () => {
		expect(ecraDe('/equipa/sub-13/parede-fc-a')).toBe('/equipa');
		expect(ecraDe('/jogo/9547')).toBe('/jogo');
		expect(ecraDe('/competicoes/sub-17')).toBe('/competicoes');
		expect(ecraDe('/')).toBe('/');
		expect(ecraDe('/index.html')).toBe('/');
		// as rotas pré-renderizadas chegam com `.html` e são o mesmo ecrã
		expect(ecraDe('/clube.html')).toBe('/clube');
		expect(ecraDe('/qualquer-coisa')).toBe('outro');
	});

	it('conta a navegação de quem abre um ecrã', () => {
		expect(oQueContar(navegacao('/clube'))).toBe('/clube');
		expect(oQueContar(pedido('/mais', { Accept: 'text/html,*/*' }))).toBe('/mais');
	});

	it('não conta ficheiros de dados nem imagens', () => {
		expect(oQueContar(pedido('/v1/aplisboa/2026-27/agenda.json'))).toBe(null);
		expect(oQueContar(pedido('/emblemas/123.png'))).toBe(null);
		expect(oQueContar(pedido('/v1/aplisboa/2026-27/team/sub-13--caco-b.ics'))).toBe(null);
	});

	/**
	 * O `meta.json` é o único sinal que atravessa o service worker — ver o comentário do
	 * `_middleware.js`. Conta-se 1 em `AMOSTRA` para não mandar dezenas de milhar de escritas
	 * à mesma linha da tabela num sábado cheio — era um tecto do KV e hoje é uma escolha.
	 */
	/**
	 * **O `/v1/*` já não conta nada, e foi uma troca deliberada a 13/10/2026.**
	 *
	 * Este ramo amostrava 1 em 10 dos pedidos ao `meta.json` como sinal de "alguém tem a app
	 * aberta". Para isso o `_routes.json` mandava **todos** os pedidos pelas Functions, e no
	 * plano grátis cada um conta para as 100 000 invocações diárias da conta. Esgotá-las faz a
	 * Cloudflare ignorar as Functions e servir só os estáticos — a avaria que o dono encontrou
	 * duas vezes nesse dia. Um contador de aberturas que derruba o site é um mau negócio.
	 *
	 * O sinal volta pelo lado do cliente, que já é quem decide quando avisa o `/contar`.
	 *
	 * **Desde 30/11/2026 o `/v1/*` volta a passar pelo middleware**, a caminho da Function que o lê
	 * do R2 (`functions/v1/`), e com o plano pago dos Workers. Por isso o `null` daqui deixou de ser
	 * redundante: é ele que impede cada sondagem de dados de escrever na D1.
	 */
	it('um pedido de dados não conta, mesmo passando pelo middleware', () => {
		const p = pedido('/v1/aplisboa/2026-27/meta.json');
		expect(oQueContar(p, () => 0)).toBe(null);
		expect(oQueContar(p, () => 0.99)).toBe(null);
	});

	it('e nenhum outro ficheiro de dados, de qualquer época', () => {
		for (const c of [
			'/v1/aplisboa/2027-28/meta.json',
			'/v1/aplisboa/2026-27/agenda.json',
			'/v1/aplisboa/2026-27/match/9539.json'
		])
			expect(oQueContar(pedido(c), () => 0), c).toBe(null);
	});

	it('um POST não conta nada', () => {
		expect(oQueContar(pedido('/clube', { 'Sec-Fetch-Mode': 'navigate' }, 'POST'))).toBe(null);
	});
});

/**
 * O instrumento não se mede a si mesmo.
 *
 * O Worker observador lê o `meta.json` de minuto a minuto durante as janelas de jogos e o
 * `scripts/observar.py` lê-o de 20 em 20 segundos. Ambos atravessam esta Function, e até
 * 09/10/2026 contavam como aberturas: das 150 estimadas desse dia, ~50 eram o nosso próprio
 * observador. Um número que cresce quando se olha mais para ele não serve para nada.
 */
describe('os nossos próprios agentes não contam', () => {
	/**
	 * Mede-se numa **navegação** e não num pedido de dados: desde 13/10/2026 o `/v1/*` não
	 * passa pelo middleware, por isso um `meta.json` já não contava de qualquer maneira e o
	 * teste deixaria de medir a regra do agente.
	 */
	const nosso = (ua: string) =>
		oQueContar(
			new Request('https://hoquei.pages.dev/clube', {
				headers: { 'User-Agent': ua, 'Sec-Fetch-Mode': 'navigate' }
			}),
			() => 0
		);

	it('o observador, o script de observação e a sonda ficam de fora', () => {
		expect(nosso('hoqueiAPP-observador/1.0 (+https://github.com/pmontezinho17/HoqueiApp)')).toBe(null);
		expect(nosso('hoqueiAPP-research/0.1')).toBe(null);
		expect(nosso('hoqueiAPP-ci')).toBe(null);
		expect(nosso('hoqueiAPP/0.1')).toBe(null);
	});

	it('um telemóvel a sério continua a contar', () => {
		expect(nosso('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)')).toBe('/clube');
		// e sem User-Agent nenhum também conta: não se presume que seja nosso
		expect(nosso('')).toBe('/clube');
	});

	it('o prefixo é o que manda, e não o nome inteiro', () => {
		// um agente nosso que ainda não exista, com o mesmo prefixo, já fica de fora
		expect(nosso('hoqueiAPP-qualquer-coisa-nova/9')).toBe(null);
		// e um agente de fora que mencione o nome no fim não é nosso
		expect(nosso('AlgumBot/1.0 (compatible; hoqueiAPP)')).toBe('/clube');
	});

	it('as navegações de um agente nosso também não contam', () => {
		expect(
			oQueContar(
				new Request('https://hoquei.pages.dev/clube', {
					headers: { 'User-Agent': 'hoqueiAPP-observador/1.0', 'Sec-Fetch-Mode': 'navigate' }
				})
			)
		).toBe(null);
	});
});

/**
 * A consola não é a aplicação.
 *
 * Medido a 09/10/2026, no dia em que ela passou a ser servida pelo site: das 164 navegações
 * do dia, **143 eram recargas da consola** — e o painel "ecrãs abertos hoje" dizia 164 como
 * se fossem pessoas. É a irmã da regra do `User-Agent`: um contador que conta quem o vai ler
 * não mede nada.
 */
describe('os caminhos que não são a aplicação', () => {
	it('a consola e os endereços de contagem não contam', () => {
		expect(ecraDe('/consola')).toBe(null);
		expect(ecraDe('/contagens')).toBe(null);
		expect(ecraDe('/contar')).toBe(null);
		expect(oQueContar(navegacao('/consola'))).toBe(null);
	});

	it('o /ajuda conta, e com nome próprio em vez de cair em "outros"', () => {
		// nasceu a 09/10 e ficou de fora da lista nesse dia: ia tudo para "outros"
		expect(ecraDe('/ajuda')).toBe('/ajuda');
		expect(oQueContar(navegacao('/ajuda'))).toBe('/ajuda');
	});
});
