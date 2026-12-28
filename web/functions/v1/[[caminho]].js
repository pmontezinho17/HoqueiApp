/**
 * `GET /v1/...` — os dados, lidos do R2 (fase 1 de "GitHub só código", 30/11/2026).
 *
 * O porquê e as regras estão em `src/lib/v1.js`. Aqui fica só o encaminhamento:
 *
 * 1. **Sem a ligação `DADOS_V1`, o ficheiro estático**, como até aqui. É o que permite publicar
 *    esta Function antes de o R2 ter os dados: **o que se serve** não muda até a ligação ser
 *    acrescentada no painel do Pages. **O que se conta muda logo**: com o `_routes.json` novo, cada
 *    pedido ao `/v1` é uma invocação, com ou sem ligação — e é por isso que isto só chega a produção
 *    depois do plano pago (revisão de 30/11/2026).
 * 2. **Uma cópia de 5 s em cada centro de dados** (`BORDA_SEGUNDOS`), para que mil telemóveis a
 *    pedir o mesmo `meta.json` não sejam mil leituras ao R2.
 * 3. **O objecto do R2**, com os cabeçalhos que o `_headers` dava ao estático.
 * 4. **Se o R2 não o tiver, o estático**: durante a passagem há ficheiros que ainda só existem no
 *    build, e um 404 aqui seria um ecrã vazio num telemóvel.
 *
 * Cada pedido aqui conta para os pedidos incluídos no plano pago dos Workers — 10 milhões por mês,
 * e $0,30 por milhão a mais. **No plano grátis isto não pode ir a produção**: são 100 000 por dia,
 * e esgotá-los faz a Cloudflare servir só os estáticos, que foi a queda de 13/10/2026.
 */
import {
	BORDA_SEGUNDOS,
	PONTEIRO_DO_ENSAIO,
	SITE_DO_ENSAIO,
	cabecalhosDoV1,
	chaveDoV1,
	chaveNoEnsaio,
	naoMudou
} from '../../src/lib/v1.js';

/**
 * @param {{ request: Request,
 *           env: { DADOS_V1?: import("@cloudflare/workers-types").R2Bucket,
 *                  ASSETS: { fetch: (r: Request) => Promise<Response> } },
 *           waitUntil: (p: Promise<unknown>) => void }} contexto
 * @returns {Promise<Response>}
 */
export async function onRequest({ request, env, waitUntil }) {
	const estatico = () => env.ASSETS.fetch(request);
	if (request.method !== 'GET' && request.method !== 'HEAD') return estatico();
	if (!env.DADOS_V1) return estatico();

	const url = new URL(request.url);
	// um `%zz` mal escrito faz o `decodeURIComponent` lançar: isso é um 404 do estático, e não um 500
	let chave = null;
	try {
		chave = chaveDoV1(decodeURIComponent(url.pathname));
	} catch {
		/* segue para o estático */
	}
	if (!chave) return estatico();

	// a chave da cache é o caminho sem a pergunta: um `?t=` de quem quer fugir à cache do browser
	// não deve ser uma cópia nova na borda, nem uma leitura nova ao R2
	const naBorda = new Request(`${url.origin}${url.pathname}`);
	const cache = /** @type {any} */ (caches).default;
	let copia = await cache.match(naBorda);

	if (!copia) {
		// **no site do ensaio, primeiro o ficheiro do ensaio**, e só depois o do site de testes: o
		// ensaio só tem o que a volta e o fecho escreveram (a agenda, as fichas, os calendários das
		// provas dele); as equipas, os clubes e o resto vêm do site de testes. Ver `SITE_DO_ENSAIO`
		let objecto = null;
		if (url.hostname === SITE_DO_ENSAIO) {
			const ponteiro = await env.DADOS_V1.get(PONTEIRO_DO_ENSAIO);
			let noEnsaio = null;
			try {
				noEnsaio = ponteiro ? chaveNoEnsaio(chave, await ponteiro.json()) : null;
			} catch {
				/* um ponteiro estragado: servem-se os dados do site de testes */
			}
			if (noEnsaio) objecto = await env.DADOS_V1.get(noEnsaio);
		}
		const doEnsaio = !!objecto;
		objecto ??= await env.DADOS_V1.get(chave);
		if (!objecto) return estatico();
		const h = new Headers(cabecalhosDoV1(chave));
		h.set('ETag', objecto.httpEtag);
		h.set('Last-Modified', objecto.uploaded.toUTCString());
		// para se ver de onde veio cada ficheiro no site do ensaio, sem abrir o balde
		h.set('X-Dados', doEnsaio ? 'r2-ensaio' : 'r2');
		// o `ReadableStream` dos tipos da Cloudflare e o do DOM são o mesmo objecto em runtime e
		// tipos diferentes para o TypeScript
		copia = new Response(/** @type {any} */ (objecto.body), { headers: h });
		const paraGuardar = copia.clone();
		const hb = new Headers(paraGuardar.headers);
		hb.set('Cache-Control', `public, max-age=${BORDA_SEGUNDOS}`);
		waitUntil(cache.put(naBorda, new Response(paraGuardar.body, { headers: hb })));
	}

	// o browser recebe os cabeçalhos dele, e não os 5 s da borda
	const h = new Headers(copia.headers);
	const { 'Cache-Control': paraBrowser } = cabecalhosDoV1(chave);
	h.set('Cache-Control', paraBrowser);
	if (naoMudou(request.headers.get('If-None-Match'), h.get('ETag') ?? '')) {
		return new Response(null, { status: 304, headers: h });
	}
	return new Response(request.method === 'HEAD' ? null : copia.body, { status: 200, headers: h });
}
