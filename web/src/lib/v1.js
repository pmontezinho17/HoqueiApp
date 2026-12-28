/**
 * **O `/v1` servido a partir do R2** — a fase 1 de "GitHub só código" (decisão do dono a
 * 30/11/2026, ver `docs/02-arquitetura-e-stack.md`, Decisão 8).
 *
 * Até aqui os dados iam dentro de cada publicação do Pages: um golo reenviava o site inteiro
 * (~17 s por volta do ciclo ao vivo), e dois publicadores com árvores diferentes apagavam-se um ao
 * outro — a 29/11 isso pôs resultados de hora e meia antes no ar, duas vezes. Agora cada ficheiro
 * de dados é escrito sozinho no R2, e esta Function serve-o **no mesmo endereço**, porque há
 * builds antigos em cache nos telemóveis que pedem `/v1/...` ao próprio `hoquei.pages.dev`.
 *
 * Este módulo é a parte pura: que chave do R2 corresponde a um caminho, e com que cabeçalhos se
 * responde. Fica fora da Function para ter testes sem a Cloudflare.
 */

/**
 * O caminho de um pedido → a chave no R2, ou `null` se não for um ficheiro de dados.
 *
 * A chave é o caminho sem a barra inicial (`v1/aplisboa/2026-27/agenda.json`), igual ao que o
 * raspador escreve em `web/static/`. Recusa-se o que não pode ser um ficheiro nosso — segmentos
 * vazios, `.`/`..`, e caminhos sem extensão — para que a Function nunca chegue a perguntar ao R2
 * por uma "pasta".
 *
 * @param {string} caminho  o `pathname`, depois do `decodeURIComponent` (o `URL` não o descodifica)
 * @returns {string | null}
 */
export function chaveDoV1(caminho) {
	if (!caminho.startsWith('/v1/')) return null;
	const partes = caminho.slice(1).split('/');
	if (partes.some((p) => p === '' || p === '.' || p === '..')) return null;
	if (!/\.[a-z0-9]+$/i.test(partes[partes.length - 1])) return null;
	return partes.join('/');
}

/**
 * Os cabeçalhos para o browser — **os mesmos que o `_headers` dava aos ficheiros estáticos**,
 * porque o `_headers` não se aplica ao que uma Function responde.
 *
 * - tudo: 20 s com revalidação em fundo (ver o comentário do `/v1/*` no `_headers`);
 * - os calendários das equipas (`team/*.ics`): `text/calendar` e uma hora — o tipo é o que faz o
 *   telemóvel abrir a janela de subscrição em vez de um ficheiro de texto.
 *
 * @param {string} chave
 * @returns {{ 'Content-Type': string, 'Cache-Control': string }}
 */
export function cabecalhosDoV1(chave) {
	if (/\.ics$/i.test(chave)) {
		return { 'Content-Type': 'text/calendar; charset=utf-8', 'Cache-Control': 'public, max-age=3600' };
	}
	const tipo = /\.json$/i.test(chave) ? 'application/json; charset=utf-8' : 'application/octet-stream';
	return { 'Content-Type': tipo, 'Cache-Control': 'public, max-age=20, stale-while-revalidate=600' };
}

/**
 * **Quanto tempo a borda guarda uma cópia**, e é menos do que o browser.
 *
 * Até aqui, uma publicação do Pages ficava visível em toda a borda no próprio instante. Com o R2,
 * cada pedido que não encontre cópia lê o objecto — e por isso guarda-se uma cópia em cada centro
 * de dados, mas só por 5 s: com os 20 s do browser, um golo podia demorar mais 20 s a aparecer a
 * quem tem a app aberta, e o ciclo ao vivo é de 30 s. A app pede `no-cache` durante os jogos, o
 * browser revalida, e quem responde é esta cópia de 5 s.
 */
export const BORDA_SEGUNDOS = 5;

/**
 * O `If-None-Match` de um pedido bate com a etiqueta do objecto?
 *
 * @param {string | null} pedida  o cabeçalho, que pode ter várias, separadas por vírgulas, ou `*`
 * @param {string} etiqueta  o `httpEtag` do R2, com aspas
 */
export function naoMudou(pedida, etiqueta) {
	if (!pedida) return false;
	if (pedida.trim() === '*') return true;
	const limpa = (/** @type {string} */ e) => e.trim().replace(/^W\//, '');
	return pedida.split(',').map(limpa).includes(limpa(etiqueta));
}
