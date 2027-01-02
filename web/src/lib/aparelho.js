/**
 * Que **tipo** de aparelho abriu a app: iOS, Android, computador, ou outro.
 *
 * ## Porque é que isto existe, e o que mudou com isto
 *
 * O dono perguntou a 21/10/2026 se dava para distinguir *"se iPhone se Android, ou se outra
 * coisa como um PC por exemplo"*, e disse que achava que já via isso no painel da Cloudflare.
 * Via — porque o projecto Pages tinha a **Web Analytics** ligada e a Cloudflare injectava o
 * `beacon.min.js` em todas as páginas, coisa que a `/privacidade` diz pelo nome que não existe
 * aqui. O beacon sai; a pergunta fica, e tem resposta sem terceiros.
 *
 * **Isto é a primeira vez que o projecto guarda alguma coisa sobre o aparelho de quem visita.**
 * Até aqui o `contar.js` dizia, em comentário, que não lia *"nem IP, nem cabeçalhos, nem
 * identificador"*. Passa a ler **um** cabeçalho, o `User-Agent`, e a guardar dele **um de quatro
 * rótulos**. A decisão de atravessar essa linha é do dono, de 21/10/2026, e a política de
 * privacidade foi reescrita no mesmo commit — senão a página passava a mentir, que é
 * exactamente o que acabámos de encontrar do lado do beacon.
 *
 * ## O que isto não é
 *
 * Não é um identificador e não se aproxima de um. O que fica guardado é uma contagem por dia e
 * por rótulo — `2026-10-21 · ios · 47` — e não há nada que ligue uma visita a outra, nem sequer
 * dentro do mesmo dia. O `User-Agent` é lido, usado para escolher o rótulo, e deitado fora: não
 * se guarda a cadeia, que essa sim é quase um identificador quando se junta a um IP.
 *
 * ## Os limites, ditos à frente
 *
 * **O iPad conta como computador.** Desde o iPadOS 13 o Safari do iPad anuncia-se como
 * `Macintosh` por omissão, e distingui-lo exige adivinhar pelo toque — coisa que o servidor não
 * vê. Preferir um rótulo errado e honesto a um certo e inventado: quem quiser saber dos iPads
 * tem de perguntar de outra maneira.
 *
 * **A ordem dos testes importa.** Um Android anuncia-se como `Linux`, por isso o Android vem
 * antes; e um `iPhone` também diz `Mobile Safari`, por isso o iOS vem antes de tudo.
 *
 * ## Em JavaScript e não em TypeScript, de propósito
 *
 * Isto é lido pela app **e** pela Pages Function `contar.js`, e as Functions importam `.js` do
 * `src/lib` tal e qual — é o que o `ambiente.js` já faz, pela mesma razão e com o mesmo aviso
 * escrito. Um `.ts` aqui partia a Function em produção, e nenhum teste da app o apanhava porque
 * os testes correm sobre o código-fonte e não sobre o que a Cloudflare serve.
 *
 * **`outro` não é lixo.** São televisões, consolas, leitores de ecrã em sistemas que não se
 * reconhecem, e robôs que executem JavaScript. Se um dia crescer, é sinal de que a lista de
 * padrões envelheceu — e é por isso que existe como rótulo e não como silêncio.
 */

/** @typedef {'ios' | 'android' | 'computador' | 'outro'} TipoDeAparelho */

/** @type {{ id: TipoDeAparelho, rotulo: string }[]} */
export const TIPOS = [
	{ id: 'ios', rotulo: 'iPhone' },
	{ id: 'android', rotulo: 'Android' },
	{ id: 'computador', rotulo: 'Computador' },
	{ id: 'outro', rotulo: 'Outro' }
];

/**
 * O rótulo deste `User-Agent`.
 *
 * Ausente, vazio ou irreconhecível dá `outro` — nunca lança, porque isto corre dentro de um
 * contador e uma contagem nunca pode derrubar um pedido.
 *
 * @param {string | null | undefined} ua
 * @returns {TipoDeAparelho}
 */
export function tipoDeAparelho(ua) {
	const s = (ua ?? '').trim().toLowerCase();
	if (!s) return 'outro';
	// o iPhone também diz "mobile safari" e o iPod também é iOS
	if (/iphone|ipod|ios/.test(s)) return 'ios';
	// antes do Linux, porque um Android anuncia-se como Linux
	if (/android/.test(s)) return 'android';
	// o iPad cai aqui de propósito — ver o comentário no topo
	if (/windows|macintosh|mac os x|cros|x11|linux/.test(s)) return 'computador';
	return 'outro';
}

/**
 * **Se isto é um robô, o nome que ele dá a si próprio; se é uma pessoa, `null`.**
 *
 * ## Porque é que isto existe
 *
 * A 29/12/2026 a consola disse **995 aparelhos, 940 pela primeira vez** — o normal destes dias
 * eram 70 a 76. O dono viu *"quase 1000 novas pessoas"*. Não eram: **925 eram `outro`**, todos
 * novos, uma sessão cada, 864 deles entre a 01:00 e as 04:00, e 1 534 páginas de jogo abertas
 * uma vez cada. No dia 28 tinha havido uma primeira leva, às 22:00: 129 `outro` e 100
 * "computadores" contra 1 a 6 num dia normal. Gente real nesses dois dias: os ~70 de sempre.
 * Um indexador a percorrer o site, com o JavaScript a correr e a memória limpa a cada página.
 *
 * Os contadores só excluíam os **nossos** agentes. Havia uma lista de "não é gente" no
 * `_middleware.js`, mas só servia a porta dos sites de ramo. Esta função é essa lista, num
 * sítio só, e os três contadores — aparelhos, sessões e ecrãs — passam a usá-la.
 *
 * ## As duas regras
 *
 * 1. **Anuncia-se como robô**: `Googlebot`, `bingbot`, `GPTBot`, `ClaudeBot`, `AhrefsBot`,
 *    `HeadlessChrome`, `curl`... Guarda-se esse nome, que é o de um programa e não o de uma
 *    pessoa.
 * 2. **Não diz em que sistema corre.** Todos os browsers de pessoas dizem iPhone, Android,
 *    Windows, Mac ou Linux; o que fica em `outro` não é um telemóvel. Medido em 66 dias de
 *    contador: **1 056 `outro`, dos quais 1 054 a 28 e 29/12**. O preço de deixar de os contar
 *    como gente é, portanto, perto de zero — duas visitas em dois meses, que podiam ser uma
 *    consola ou uma televisão.
 *
 * `cubot` fica de fora da regra 1 de propósito: é uma marca de telemóveis Android, e o modelo
 * aparece no `User-Agent` (`Android 10; CUBOT X30`).
 *
 * Não é segurança: um robô que se disfarce de iPhone passa. É só não contar como pessoa o que
 * de certeza não é.
 *
 * @param {string | null | undefined} ua
 * @returns {string | null}
 */
export function nomeDoRobo(ua) {
	const s = (ua ?? '').trim();
	if (!s) return 'sem-user-agent';
	const baixo = s.toLowerCase();

	const anunciado = baixo.match(/([a-z][a-z0-9_-]*?(?:bot|crawler|spider|slurp))(?![a-z])/);
	if (anunciado && anunciado[1] !== 'cubot') return limparNome(anunciado[1]);

	// estes trazem um sistema no `User-Agent` e por isso não caem na regra 2
	const conhecido = baixo.match(
		/(headlesschrome|phantomjs|lighthouse|python-[a-z]+|node-fetch|curl|wget|[a-z-]*monitor[a-z-]*)/
	);
	if (conhecido) return limparNome(conhecido[1]);

	if (tipoDeAparelho(s) === 'outro') return limparNome(produtoDe(baixo));
	return null;
}

/**
 * O nome de quem não se anunciou: o que vem depois de `compatible;`, senão o primeiro item
 * entre parênteses de um `Mozilla/5.0 (...)`, senão o primeiro produto. `Mozilla` sozinho não
 * diz nada — todos os browsers o dizem desde os anos 90.
 *
 * @param {string} baixo
 */
function produtoDe(baixo) {
	const compativel = baixo.match(/compatible;\s*([^;/)\s]+)/);
	if (compativel) return compativel[1];
	const parenteses = baixo.match(/^mozilla\/[\d.]+\s*\(([^;)]+)/);
	if (parenteses) return parenteses[1];
	return baixo.split(/[/\s;(]/)[0];
}

/**
 * Cortado e limpo porque entra numa chave primária e vem de fora: um `User-Agent` inventado
 * não pode escrever uma chave de 2 KB nem caracteres que estraguem a consola.
 *
 * @param {string} nome
 */
function limparNome(nome) {
	return nome.replace(/[^a-z0-9._-]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40) || 'desconhecido';
}
