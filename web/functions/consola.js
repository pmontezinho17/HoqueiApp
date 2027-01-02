/**
 * A consola, em `hoquei.pages.dev/consola`.
 *
 * ## Porque é que mudou de casa
 *
 * Esteve no Worker observador, cujo endereço era `…torneiopa.workers.dev` até janeiro de 2027. O `torneiopa` era o
 * subdomínio de uma aplicação anterior do dono, e a Cloudflare dá **um** subdomínio
 * `workers.dev` por conta — não um por projecto. As saídas reais eram uma segunda conta, que
 * partia as ligações por elas serem por conta, ou um domínio próprio, que está adiado
 * (B9.27). Mudar a página de casa custa isto.
 *
 * ## O que corre aqui e o que corre lá
 *
 * Aqui só se **desenha**. Os dados chegam já prontos do `/api` do observador, numa resposta
 * só. A alternativa era esta Function ir ela própria à base de dados e à GitHub — e aí
 * passavam a existir dois sítios a saber como se lêem as medições, mais um segredo da GitHub
 * guardado no projecto de Pages. Um salto a mais dentro da Cloudflare é mais barato do que
 * duas verdades sobre os mesmos números.
 *
 ## Fechada à chave, e a chave cola-se uma vez
 *
 * No Worker a consola era pública: o endereço não se adivinhava e o que ela mostra são
 * resultados de jogos, que são públicos. Em `hoquei.pages.dev/consola` adivinha-se à
 * primeira — e aqui já se vê quantas pessoas usam a app, que é outra coisa. Fica atrás da
 * mesma `CHAVE_CONTAGENS` que fecha o `/contagens`.
 *
 * **A chave não se escreve no endereço a cada visita.** A primeira versão exigia
 * `?chave=…` sempre, e eu respondi ao dono que um favorito resolvia. Ele perguntou duas
 * vezes, e tinha razão: um favorito resolve *reescrever*, não resolve **abrir a consola de
 * cabeça**, que é o que se faz quando se está num pavilhão com o telemóvel na mão.
 *
 * Agora `/consola` sem chave devolve uma caixa. Cola-se a chave uma vez, ela fica no
 * `localStorage` desse browser, e a partir daí o endereço simples basta.
 *
 * **O que isto custa, e é honesto dizê-lo:** antes, sem chave, isto respondia 404 e escondia
 * que existia. Agora quem adivinhar o caminho fica a saber que há aqui uma consola. Entrar
 * continua a exigir a chave — a diferença é entre uma porta sem campainha e uma porta com
 * fechadura, e a fechadura é a mesma.
 *
 * **Sem cookie**, de propósito: a `/privacidade` promete zero cookies e essa promessa não se
 * gasta nisto. O `localStorage` fica enumerado nessa página, no mesmo commit, com a nota de
 * que só existe em quem abra a consola de manutenção.
 */

/** O endereço do `/api`. Em `vars` para não ficar escrito em dois sítios quando mudar. */
const OBSERVADOR = 'https://hoquei-observador.ok4sticks.workers.dev';

/** Onde o browser guarda a chave da consola. Enumerada na `/privacidade`. */
const GUARDADA = 'ok4sticks:consola:chave';

/**
 * A caixa onde se cola a chave, uma vez.
 *
 * Serve-se do servidor e não do SvelteKit porque isto não é uma rota da app — e por isso é
 * HTML à mão, com o mínimo: dois temas, uma caixa, um botão. Sem dependências e sem build.
 *
 * @param {boolean} errada se a chave que chegou estava errada
 */
function porta(errada) {
	const html = `<!doctype html>
<html lang="pt-PT"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Consola — OK4Sticks</title>
<style>
 :root { color-scheme: light dark;
   --fundo:#f6f7f8; --cartao:#fff; --texto:#15181c; --suave:#6b7480; --borda:#dde1e6;
   --acento:#0f7a52; --mal:#b3261e }
 @media (prefers-color-scheme: dark) { :root {
   --fundo:#101216; --cartao:#171a1f; --texto:#e8eaed; --suave:#9aa3af; --borda:#282d35;
   --acento:#2ea37a; --mal:#f2b8b5 } }
 body { margin:0; min-height:100vh; display:grid; place-items:center;
   background:var(--fundo); color:var(--texto);
   font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; padding:24px }
 form { background:var(--cartao); border:1px solid var(--borda); border-radius:14px;
   padding:24px; width:100%; max-width:26rem; box-sizing:border-box }
 h1 { font-size:1rem; margin:0 0 4px }
 p { color:var(--suave); font-size:.82rem; margin:0 0 16px }
 p.erro { color:var(--mal) }
 input { width:100%; box-sizing:border-box; padding:11px 12px; font:inherit;
   color:var(--texto); background:var(--fundo); border:1px solid var(--borda);
   border-radius:9px }
 input:focus { outline:2px solid var(--acento); outline-offset:1px }
 button { width:100%; margin-top:12px; padding:12px; font:inherit; font-weight:600;
   min-height:44px; color:#fff; background:var(--acento); border:0; border-radius:9px;
   cursor:pointer }
</style>
</head><body>
<form id="f">
  <h1>Consola</h1>
  <p${errada ? ' class="erro"' : ''}>${
		errada
			? 'Essa chave não serve. Cola a que está em <code>CHAVE_CONTAGENS</code>.'
			: 'Cola a chave uma vez. Fica guardada neste browser e não voltas a precisar dela.'
	}</p>
  <input id="k" type="password" autocomplete="off" autocapitalize="off" spellcheck="false"
    placeholder="chave" aria-label="Chave da consola" required>
  <button type="submit">Entrar</button>
</form>
<script>
 var G = ${JSON.stringify(GUARDADA)};
 // A chave errada apaga-se **antes** de se voltar a pedir: sem isto, uma chave mudada no
 // painel punha este browser a tentar a antiga a cada visita, para sempre.
 if (${errada ? 'true' : 'false'}) { try { localStorage.removeItem(G); } catch (e) {} }
 else {
   try {
     var g = localStorage.getItem(G);
     if (g) location.replace('?chave=' + encodeURIComponent(g));
   } catch (e) {}
 }
 document.getElementById('f').addEventListener('submit', function (e) {
   e.preventDefault();
   var v = document.getElementById('k').value.trim();
   if (!v) return;
   try { localStorage.setItem(G, v); } catch (err) {}
   location.replace('?chave=' + encodeURIComponent(v));
 });
</script>
</body></html>`;
	return new Response(html, {
		// 200 e não 401: não há autenticação HTTP aqui, e um 401 fazia o browser abrir a sua
		// própria caixa de utilizador e palavra-passe por cima desta.
		status: 200,
			headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' }
		}
	);
}

import { pagina } from '../src/lib/consola.js';
import { periodoPedido } from '../src/lib/periodo.js';

/**
 * @param {{ request: Request, env: { CHAVE_CONTAGENS?: string, OBSERVADOR?: string, OBSERVADOR_LIGACAO?: { fetch: typeof fetch }, DADOS?: import("@cloudflare/workers-types").D1Database } }} contexto
 */
export async function onRequestGet({ request, env }) {
	const url = new URL(request.url);

	if (!env?.CHAVE_CONTAGENS) {
		// 503 e não 404: aqui a falta de chave é uma configuração por fazer, e esconder isso
		// faria alguém procurar o erro na Function em vez de no painel
		return new Response('A consola não tem chave configurada neste projecto.', {
			status: 503,
			headers: { 'Content-Type': 'text/plain; charset=utf-8' }
		});
	}

	const chave = url.searchParams.get('chave');
	if (!chave) return porta(false);
	if (chave !== env.CHAVE_CONTAGENS) {
		// A caixa outra vez, a dizer que a chave está errada. **Não é um 403 nem um ciclo:**
		// a página apaga a chave guardada antes de voltar a pedir, senão uma chave mudada no
		// painel punha o browser a tentar a antiga para sempre.
		return porta(true);
	}

	// ── As acções ─────────────────────────────────────────────────────────────────────────
	//
	// **A consola deixa de ser só de leitura.** O dono pediu-o a 10/10/2026, e a razão dele é
	// a certa: *"não quero estar sempre dependente de ti para tirar screenshots e enviar-te
	// para depois analisares e corrigires"*. Duas coisas que ele pode fazer sozinho:
	//
	// * **forçar uma leitura** — resolve a avaria que já aconteceu duas vezes, um relógio que
	//   não acorda o observador;
	// * **ensaiar o aviso** — percorre a cadeia inteira até ao email, que é a única forma de
	//   saber que ela está de pé. Aprendido à força: falhou em três pontos diferentes em dois
	//   dias, e cada um deles só apareceu a percorrer o caminho até ao fim.
	//
	// Atrás da mesma chave que o resto, e com a Function a servir de ponte: assim o endereço
	// do Worker continua fora do browser.
	//
	// **Pela ligação de serviço desde 29/11/2026.** O observador deixou de aceitar estas duas
	// acções de quem chega pelo `workers.dev` sem chave (ver `podeAgir` no observador), e a
	// ligação `OBSERVADOR_LIGACAO` é a porta que não obriga a copiar um segredo para este
	// projecto. Quem a põe é o dono, no painel do projecto de Pages; enquanto não estiver, os
	// botões dizem-no em vez de falharem com um 502 que não explica nada.
	const acao = url.searchParams.get('acao');
	if (acao === 'observar' || acao === 'ensaio') {
		const caminho = acao === 'observar' ? '/observar' : '/verificar-aviso';
		try {
			const r = env.OBSERVADOR_LIGACAO
				? await env.OBSERVADOR_LIGACAO.fetch(`https://observador${caminho}`, {
						headers: { 'Cache-Control': 'no-cache' }
					})
				: await fetch(`${env.OBSERVADOR ?? OBSERVADOR}${caminho}`, {
						headers: { 'Cache-Control': 'no-cache' }
					});
			if (r.status === 401) {
				return new Response(
					JSON.stringify({
						ok: false,
						erro:
							'o observador pediu chave: falta a ligação de serviço OBSERVADOR_LIGACAO ' +
							'(hoquei-observador) no projecto de Pages — ver worker/observador/README.md'
					}),
					{ status: 502, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } }
				);
			}
			return new Response(await r.text(), {
				status: r.ok ? 200 : 502,
				headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' }
			});
		} catch (e) {
			return new Response(JSON.stringify({ ok: false, erro: String(e).slice(0, 200) }), {
				status: 502,
				headers: { 'Content-Type': 'application/json; charset=utf-8' }
			});
		}
	}

	const dia = url.searchParams.get('dia');
	const api = `${env.OBSERVADOR ?? OBSERVADOR}/api${dia ? `?dia=${encodeURIComponent(dia)}` : ''}`;

	let dados;
	try {
		const r = await fetch(api, { headers: { 'Cache-Control': 'no-cache' } });
		if (!r.ok) throw new Error(`HTTP ${r.status}`);
		dados = await r.json();
	} catch (e) {
		// Uma consola em branco não diz nada a quem a abre às 22:00 de um sábado. Diz-se o
		// que falhou e onde, que é o que permite ir ver.
		return new Response(
			`<!doctype html><meta charset="utf-8"><title>Consola — sem dados</title>` +
				`<body style="font:16px/1.5 system-ui;max-width:40rem;margin:4rem auto;padding:0 1rem">` +
				`<h1>A consola não conseguiu ler as medições.</h1>` +
				`<p>O <code>/api</code> do observador respondeu <b>${String(e).replace(/[<&]/g, '')}</b>.</p>` +
				`<p>Os dados do site <b>não dependem disto</b>: a app serve ficheiros estáticos do CDN ` +
				`e continua a funcionar. O que está em baixo é a medição.</p>`,
			{ status: 502, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
		);
	}

	// Recarregar a página recarrega o endereço actual, com a chave incluída, e por isso continua
	// a passar a porta. (Era o `meta refresh` de 60 s que o fazia, até 22/11/2026.)
	//
	// A chave vai também para a página, porque os links dos dias anteriores têm de a levar: um
	// link sem ela dava 404 a quem já estava dentro.
	// A vista vem do endereço e não de estado no cliente, para recarregar a página a preservar
	const pedida = url.searchParams.get('vista');
	return new Response(
		pagina({
			...dados,
			chave: url.searchParams.get('chave') ?? undefined,
			vista: pedida === 'sistema' ? 'sistema' : 'utilizadores',
			periodo: await lerPeriodo(env, url.searchParams)
		}),
		{
			headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' }
		}
	);
}

/**
 * **A série dos aparelhos para o período pedido**, lida da base de dados — ver `periodo.js`
 * para o porquê de não vir do observador.
 *
 * Duas idas à base de dados, quantos dias se peçam: o primeiro dia com contador (para o
 * atalho "tudo") e as linhas do período, numa `batch`. Se falhar, devolve `null` e a consola
 * desenha os sete dias do observador como sempre — uma medição a menos nunca pode tirar a
 * consola do ar.
 *
 * @param {{ DADOS?: import("@cloudflare/workers-types").D1Database }} env
 * @param {URLSearchParams} params
 */
async function lerPeriodo(env, params) {
	if (!env.DADOS) return null;
	const hoje = new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Lisbon' });
	// Primeiro sem saber onde começa o "tudo": pede-se desde sempre e corta-se depois.
	const largo = periodoPedido(params, hoje, '0000-01-01');
	try {
		const bd = /** @type {{ batch: (d: unknown[]) => Promise<[
		 *   { results: { primeiro: string | null }[] },
		 *   { results: { dia: string, total: number, novos: number }[] },
		 *   { results: { dia: string, tipo: string, n: number }[] }
		 * ]> }} */ (/** @type {unknown} */ (env.DADOS));
		const [min, aparelhos, tipos] = await bd.batch([
			env.DADOS.prepare('SELECT MIN(dia) AS primeiro FROM aparelho'),
			env.DADOS.prepare(
				'SELECT dia, total, novos FROM aparelho WHERE dia BETWEEN ? AND ?'
			).bind(largo.de, largo.ate),
			env.DADOS.prepare(
				'SELECT dia, tipo, n FROM aparelho_tipo WHERE dia BETWEEN ? AND ?'
			).bind(largo.de, largo.ate)
		]);
		const primeiro = min.results?.[0]?.primeiro ?? null;
		/** @type {Record<string, Record<string, number>>} */
		const ent = {};
		for (const r of aparelhos.results ?? []) ent[r.dia] = { aparelhos: r.total, novos: r.novos };
		for (const r of tipos.results ?? []) (ent[r.dia] ??= {})[r.tipo] = r.n;
		const periodo = { ...periodoPedido(params, hoje, primeiro), primeiro, ent };
		return { ...periodo, robos: await lerRobos(env.DADOS, periodo.de, periodo.ate) };
	} catch {
		return null;
	}
}

/**
 * Os robôs do período, os que mais páginas abriram primeiro. Ver a tabela `robo` no
 * `dados/esquema.sql`.
 *
 * **Fora da `batch` de cima, de propósito.** A tabela nasceu a 31/12/2026 e tem de ser criada
 * à mão nas duas bases; se o código chegar primeiro, uma `batch` com ela lá dentro falhava
 * inteira e a consola perdia o gráfico dos aparelhos por causa de uma linha de robôs.
 *
 * @param {import("@cloudflare/workers-types").D1Database} bd
 * @param {string} de
 * @param {string} ate
 * @returns {Promise<{ nome: string, n: number }[]>}
 */
async function lerRobos(bd, de, ate) {
	try {
		const r = await bd
			.prepare(
				'SELECT nome, SUM(n) AS n FROM robo WHERE dia BETWEEN ? AND ? GROUP BY nome ORDER BY n DESC LIMIT 8'
			)
			.bind(de, ate)
			.all();
		return /** @type {{ nome: string, n: number }[]} */ (r.results ?? []);
	} catch {
		return [];
	}
}
