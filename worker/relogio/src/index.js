/**
 * O relógio externo: acorda a ronda ao vivo quando há jogos, porque o agendador da GitHub
 * não o faz. E vigia a cadeia toda, porque o pior modo de falha não é falhar — é falhar em
 * silêncio.
 *
 * Medido a 04/10/2026, um sábado inteiro de jogos: das 8 corridas agendadas de `dados.yml`
 * saíram 2, das 3 de `aovivo.yml` saíram **zero**. E não é atraso de fila — o tempo entre a
 * criação e o arranque de cada corrida era 0 s. A GitHub não atrasa as corridas agendadas,
 * simplesmente não as cria. Os `cron` da Cloudflare criam.
 *
 * Desde 24/11/2026 é o único agendador: a rede de `cron` que ficava na `aovivo.yml`, no
 * `dados.yml` e no `saude.yml` saiu, porque não apanhava nada (ver as `RONDAS`).
 *
 * O Worker não lê nem escreve dados de ninguém, e nunca toca na APL. Só olha para aquilo
 * que nós próprios publicamos e, se for preciso, bate à porta da API da GitHub.
 */

/**
 * Quem dizemos que somos quando olhamos para o que nós próprios publicámos.
 *
 * O contacto é o site e não o repositório, desde 10/12/2026: pela Decisão 8 (fase 4) o
 * repositório fecha-se, e um repositório privado responde 404 a quem visite o endereço —
 * ver `scraper/src/hoquei/agente.py`.
 *
 * **O prefixo `hoqueiAPP` é o que o contador de produção reconhece** (`NOSSO`, em
 * `web/functions/_middleware.js`) para não contar os nossos próprios agentes como visitas.
 * Até 10/12/2026 a leitura da agenda ia como `hoquei-relogio`, que não casa com esse
 * prefixo. Os pedidos à API da GitHub, mais abaixo, continuam com o nome curto: não passam
 * pelo nosso site nem pela fonte, e ali o `User-Agent` só existe porque a GitHub o exige.
 */
const UA = 'hoqueiAPP-relogio (+https://hoquei.pages.dev)';

/** minutos antes da hora marcada a partir dos quais vale a pena já estar acordado */
const ANTES = 45;
/** minutos depois da hora marcada em que ainda se acredita que o jogo possa estar a decorrer */
const DEPOIS = 180;

/**
 * Minutos depois do apito inicial a partir dos quais um jogo **tem** de ter resultado.
 *
 * Em hóquei em patins o jogo mais longo são duas partes de 25 minutos: com intervalos e o
 * tempo que a mesa leva a fechar a ficha, 70 a 80 minutos decorridos. Noventa dá folga sem
 * dormir em cima do problema.
 *
 * O número saiu de uma medição, não de um palpite. Com 120 minutos, corri o cão de guarda
 * contra a fotografia real de 04/10 às 18:14 — a cadeia partida, cinco jogos sem resultado
 * — e ele **não disparava**: o mais antigo tinha 104 minutos. Com 90 dispara às 18:00,
 * catorze minutos antes de o dono do projecto reparar. O custo de um falso positivo é uma
 * ronda completa a mais, que é inofensiva; o custo de um falso negativo é uma tarde de
 * resultados errados.
 */
const MADURO = 90;
/** a partir de que idade os nossos próprios dados são suspeitos (minutos) */
const DADOS_VELHOS = 40;
/** espera mínima entre dois socorros, para não martelar a fonte (minutos) */
const DESCANSO = 45;

export function agoraEmLisboa(quando = new Date()) {
	// `sv-SE` dá "2026-10-04 19:30" — ISO sem ter de montar a data campo a campo, e com o
	// fuso certo, que em Portugal muda duas vezes por ano
	const [data, hora] = new Intl.DateTimeFormat('sv-SE', {
		timeZone: 'Europe/Lisbon',
		year: 'numeric', month: '2-digit', day: '2-digit',
		hour: '2-digit', minute: '2-digit', hour12: false,
	}).format(quando).split(' ');
	return { data, hora, minutos: emMinutos(hora), instante: quando.getTime() };
}

export const emMinutos = (hm) => Number(hm.slice(0, 2)) * 60 + Number(hm.slice(3, 5));

/**
 * Os jogos que justificam ter alguém acordado agora.
 *
 * Um jogo conta se está marcado a decorrer, ou se ainda não tem resultado e a hora dele
 * cai na janela. Um jogo já com resultado e sem marca não precisa de ninguém.
 */
export function precisamDeCobertura(jogos, agora) {
	const razoes = [];
	for (const j of jogos) {
		if (j.data !== agora.data || !j.hora) continue;
		if (j.ao_vivo) {
			razoes.push(`${j.hora.slice(0, 5)} ${j.casa}–${j.fora} a decorrer`);
			continue;
		}
		if (j.gc !== null && j.gc !== undefined) continue;
		const delta = emMinutos(j.hora) - agora.minutos;
		if (delta <= ANTES && delta >= -DEPOIS) {
			razoes.push(`${j.hora.slice(0, 5)} ${j.casa}–${j.fora} daqui a ${delta} min`);
		}
	}
	return razoes;
}

/**
 * Jogos que já deviam ter acabado e continuam sem resultado — o sinal de que a cadeia
 * partiu em silêncio.
 *
 * Não basta isto para dar o alarme: a fonte também pode simplesmente ainda não ter
 * publicado, e nesse caso correr outra ronda não traz nada. Por isso o socorro só sai
 * quando os **nossos** dados também estão velhos. Se publicámos há cinco minutos e o jogo
 * continua sem resultado, o problema não é nosso.
 */
export function emFalta(jogos, agora) {
	return jogos
		.filter((j) => j.data === agora.data && j.hora && !j.ao_vivo)
		.filter((j) => j.gc === null || j.gc === undefined)
		.filter((j) => agora.minutos - emMinutos(j.hora) >= MADURO)
		.map((j) => `${j.hora.slice(0, 5)} ${j.casa}–${j.fora} sem resultado há ${agora.minutos - emMinutos(j.hora)} min`);
}

/** idade em minutos do que está publicado, a partir do `meta.json` */
export function idadeDosDados(meta, agora) {
	const t = Date.parse(meta?.generated_at ?? '');
	return Number.isFinite(t) ? Math.round((agora.instante - t) / 60000) : Infinity;
}

async function nosso(url) {
	const r = await fetch(`${url}?t=${Date.now()}`, {
		headers: { 'user-agent': UA },
	});
	if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
	return r;
}

async function decidir(env, quando) {
	const agora = agoraEmLisboa(quando);
	let texto, meta;
	try {
		texto = await (await nosso(env.AGENDA)).text();
		meta = await (await nosso(env.META)).json();
	} catch (e) {
		return { agora, erro: String(e.message ?? e), razoes: [], atraso: [] };
	}

	// Varrimento barato antes do caro: na maior parte dos dias não há jogo nenhum, e aí não
	// vale a pena pagar o `JSON.parse` de 280 KB — o plano gratuito dá 10 ms de CPU por
	// invocação, e são ~100 invocações por dia.
	if (!texto.includes(`"data": "${agora.data}"`) && !texto.includes(`"data":"${agora.data}"`)) {
		return { agora, razoes: [], atraso: [], nota: 'sem jogos hoje' };
	}
	const jogos = JSON.parse(texto).jogos;
	return {
		agora,
		razoes: precisamDeCobertura(jogos, agora),
		atraso: emFalta(jogos, agora),
		idade: idadeDosDados(meta, agora),
	};
}

const cabecalhos = (env) => ({
	authorization: `Bearer ${env.GITHUB_TOKEN}`,
	accept: 'application/vnd.github+json',
	'x-github-api-version': '2022-11-28',
	'user-agent': 'hoquei-relogio',
});

/**
 * Vigia produção, e manda a verificação a sério quando ela não responde.
 *
 * ## Porque é que isto saiu da GitHub e veio para aqui
 *
 * A vigia vivia no `saude.yml`, de quinze em quinze minutos. **Medido a 15/10/2026: a última
 * corrida dela foi às 07:01 e às 08:46 ainda não tinha havido outra** — uma hora e três
 * quartos sem vigia, precisamente na manhã em que produção estava a servir só ficheiros
 * estáticos. Quem deu por isso foi o dono, ao abrir a app. É o mesmo agendador que num sábado
 * de jogos criou 2 de 8 rondas, e é a razão de este Worker existir.
 *
 * Aqui o `cron` dispara. Das últimas 60 rondas ao vivo, 31 foram lançadas por ele.
 *
 * ## Uma sonda, não uma segunda verificação
 *
 * Este Worker faz **um** pedido e compara **um** número. As sete verificações a sério ficam
 * onde estavam, no `scripts/verificar_producao.py`, e são elas que dizem o que está mal e
 * abrem o registo. Reescrevê-las aqui em JavaScript seria ter duas implementações da mesma
 * pergunta, a divergir no dia em que alguém corrige uma só.
 *
 * O `/contar` é a sonda certa, e não por acaso: é um `fetch` e não uma navegação, logo
 * atravessa a porta dos sites de ramo, e um 404 nele é o sintoma exacto desta avaria — as
 * Pages Functions não correrem. Um 204 é o único "está bom".
 *
 * **O `User-Agent` tem de começar por `hoqueiAPP`.** É o prefixo que o `/contar` reconhece
 * para não se contar a si próprio — ver o `NOSSO` no `functions/contar.js`. Sem ele, esta
 * sonda somava uma "entrada" de dez em dez minutos e era exactamente o defeito que o dono
 * apanhou a 15/10: 16 entradas de madrugada e zero primeiras vezes. Não basta dizer
 * `hoquei-relogio`, que é o que o resto deste ficheiro usa para a API da GitHub.
 *
 * @param {Record<string, string>} env
 * @param {typeof fetch} buscar
 * @param {(env: unknown, workflow: string) => Promise<{ ok: boolean, status: number }>} lancar
 */
export async function vigiarProducao(env, buscar = fetch, lancar = disparar) {
	let estado = 0;
	try {
		const r = await buscar(`${env.SONDA}?novo=0`, {
			headers: { 'user-agent': UA },
			// nunca da cache: uma sonda servida da borda não diz nada sobre o estado de agora
			cf: { cacheTtl: 0, cacheEverything: false },
		});
		estado = r.status;
	} catch (e) {
		// Uma falha de rede **conta como suspeita**, e não como "não sei". O custo de uma
		// verificação a mais são seis pedidos ao nosso próprio CDN; o de uma a menos foram as
		// 18 horas de 12/10.
		estado = -1;
	}
	if (estado === 204) return { sa: true, estado };

	const envio = await lancar(env, env.WORKFLOW_SAUDE);
	return { sa: false, estado, disparou: envio.ok, http: envio.status };
}

async function disparar(env, workflow, ref = env.REF || 'main', inputs = undefined) {
	const url = `https://api.github.com/repos/${env.REPO}/actions/workflows/${workflow}/dispatches`;
	const r = await fetch(url, {
		method: 'POST',
		headers: { ...cabecalhos(env), 'content-type': 'application/json' },
		body: JSON.stringify(inputs ? { ref, inputs } : { ref }),
	});
	// 204 é o "aceite" da GitHub. Uma corrida que dispare com outra a correr fica **em
	// espera** pela `concurrency` do workflow, e arranca mal a primeira acabe — é esse
	// revezamento que dá cobertura contínua sem o ciclo se auto-disparar.
	return { ok: r.status === 204, status: r.status, corpo: r.status === 204 ? '' : await r.text() };
}

/** há quantos minutos foi criada a última corrida deste workflow (Infinity se nunca) */
async function minutosDesdeAUltima(env, workflow, agora) {
	const url = `https://api.github.com/repos/${env.REPO}/actions/workflows/${workflow}/runs?per_page=1`;
	const r = await fetch(url, { headers: cabecalhos(env) });
	if (!r.ok) return Infinity;
	const t = Date.parse((await r.json()).workflow_runs?.[0]?.created_at ?? '');
	return Number.isFinite(t) ? Math.round((agora.instante - t) / 60000) : Infinity;
}

/**
 * O cão de guarda. Não avisa: corrige.
 *
 * Um alarme por email só serve se alguém o ler, e o modo de falha que queremos fechar é
 * precisamente o de ninguém estar a olhar. Lançar a ronda completa resolve o problema em
 * vez de o anunciar — e se o problema for da fonte e não nosso, uma ronda a mais não faz
 * mal a ninguém.
 */
async function socorrer(env, d) {
	if (!d.atraso.length) return null;
	if (d.idade < DADOS_VELHOS) {
		return `${d.atraso.length} jogo(s) por fechar, mas publicámos há ${d.idade} min — o atraso é da fonte`;
	}
	const desde = await minutosDesdeAUltima(env, env.WORKFLOW_DADOS, d.agora);
	if (desde < DESCANSO) {
		return `${d.atraso.length} jogo(s) por fechar, mas a ronda completa correu há ${desde} min — a aguardar`;
	}
	const envio = await disparar(env, env.WORKFLOW_DADOS);
	return `SOCORRO: ${d.atraso.length} jogo(s) por fechar e dados com ${d.idade} min — ronda completa ${envio.ok ? 'lançada' : `falhou ${envio.status} ${envio.corpo}`}`;
}

/**
 * As rondas do "PRODUÇÃO · Dados e publicação", e é este Worker que as lança, à hora.
 *
 * ## Porque é que os agendamentos saíram da GitHub
 *
 * Os `cron` estavam no `dados.yml`, e a GitHub não os cumpre. **Medido de 15 a 22/11/2026:**
 * - num sábado tinham de ter corrido 8 rondas, e correram 3;
 * - das 04:06 às 15:55 não houve nenhuma;
 * - a ronda das 00:30 arrancou, em mediana, 4h40 depois da hora.
 *
 * No sábado 14/11 o publicador só correu às 14:47 e às 20:26. Os marcadores da Sub-13 série B
 * ficaram quatro horas sem o jogo das 14:45, e foi um utilizador que deu por isso (sugestão
 * #49 do arquivo privado). Os `cron` da Cloudflare disparam: é por isso que este Worker existe.
 *
 * **O custo, aprovado pelo dono a 22/11/2026:** cumprir a cadência que já estava aprovada dá
 * ~+350 pedidos à APL por sábado, face ao que corria de facto. Num dia sem jogos continua a não
 * se pedir nada, porque quem decide é o `vale_pedir` dentro do workflow, e não este Worker.
 *
 * As horas são as mesmas que estavam no `dados.yml`, em UTC, e o texto de cada `cron` vai no
 * disparo como `agendamento`: o workflow continua a reconhecer a ronda do fecho (`30 23 * * *`),
 * que corre sempre, relê os boletins e o Mérito e tira a fotografia do dia.
 */
export const RONDAS = [
	// O fecho do dia, às 23:30 UTC: com tudo jogado, é a ronda que estabelece os jogos de amanhã.
	{ cron: '30 23 * * *', dias: [0, 1, 2, 3, 4, 5, 6], horas: [23], minuto: 30 },
	{ cron: '0 8-22/2 * * 6,0', dias: [6, 0], horas: [8, 10, 12, 14, 16, 18, 20, 22], minuto: 0 },
	{ cron: '0 */6 * * 1-5', dias: [1, 2, 3, 4, 5], horas: [0, 6, 12, 18], minuto: 0 },
	// sexta ao serão: há jornadas às 19:30, e com o de 6 em 6 h o resultado só saía às 00:06
	{ cron: '0 21 * * 5', dias: [5], horas: [21], minuto: 0 },
];

/**
 * Durante quanto tempo uma ronda falhada ainda se lança (minutos).
 *
 * Os tiques são de 10 em 10 min de dia e de 30 em 30 à noite, por isso uma hora dá duas a seis
 * tentativas se a API da GitHub falhar. Mais do que isso já colide com a ronda seguinte (de 2
 * em 2 h ao fim-de-semana), e o melhor é esperar por ela.
 */
export const JANELA_DA_RONDA = 60;

/**
 * A ronda agendada que está por cumprir neste instante, ou `null`.
 *
 * Pura, para se testar sem rede: devolve o `cron` e o instante da hora marcada. Quem decide se
 * já foi lançada é o `scheduled`, que pergunta à GitHub.
 *
 * @param {number} instante
 * @returns {{ cron: string, marcada: number } | null}
 */
export function rondaDevida(instante, janela = JANELA_DA_RONDA) {
	let melhor = null;
	for (const dia of [0, -1]) {
		const base = new Date(instante);
		base.setUTCDate(base.getUTCDate() + dia);
		for (const r of RONDAS) {
			if (!r.dias.includes(base.getUTCDay())) continue;
			for (const h of r.horas) {
				const marcada = Date.UTC(base.getUTCFullYear(), base.getUTCMonth(), base.getUTCDate(), h, r.minuto);
				const passou = (instante - marcada) / 60000;
				if (passou >= 0 && passou < janela && (!melhor || marcada > melhor.marcada)) {
					melhor = { cron: r.cron, marcada };
				}
			}
		}
	}
	return melhor;
}

/**
 * Se a ronda marcada já tem uma corrida lançada à mão ou por nós.
 *
 * Conta qualquer `workflow_dispatch` criado depois da hora marcada: o socorro e o botão também
 * pedem à fonte, e uma segunda ronda logo a seguir não traria nada. Um `push` no `main` **não**
 * conta, porque só publica o código e não pede nada à APL.
 *
 * @param {{ event: string, created_at: string }[]} corridas
 * @param {number} marcada
 */
export const jaLancada = (corridas, marcada) =>
	corridas.some((c) => c.event === 'workflow_dispatch' && Date.parse(c.created_at) >= marcada);

/**
 * Se já há uma corrida à espera de vez na fila do workflow.
 *
 * **Uma em espera chega.** A `concurrency` do `aovivo.yml` deixa uma a correr e **uma** em
 * espera, e cancela a que estava em espera quando chega outra. O relógio disparava de 10 em 10
 * minutos com jogos, e cada disparo cancelava o anterior: **137 corridas canceladas na fila**
 * na semana de 15 a 22/11/2026, só ruído no histórico. A que está em espera é a que faz o
 * revezamento quando a primeira chega ao limite de tempo, por isso não se dispara outra.
 *
 * @param {{ status: string }[]} corridas
 */
export const haEmEspera = (corridas) =>
	corridas.some((c) => ['queued', 'pending', 'waiting', 'requested'].includes(c.status));

async function corridas(env, workflow, filtro = '') {
	const url = `https://api.github.com/repos/${env.REPO}/actions/workflows/${workflow}/runs?per_page=10${filtro}`;
	const r = await fetch(url, { headers: cabecalhos(env) });
	if (!r.ok) throw new Error(`corridas de ${workflow}: HTTP ${r.status}`);
	return (await r.json()).workflow_runs ?? [];
}

/** lança a ronda agendada que esteja por cumprir; devolve o que fez, para o registo */
async function cumprirRonda(env, instante) {
	const devida = rondaDevida(instante);
	if (!devida) return null;
	const feitas = await corridas(env, env.WORKFLOW_DADOS, '&event=workflow_dispatch');
	if (jaLancada(feitas, devida.marcada)) return null;
	// Em texto, e não `false`: a API do `workflow_dispatch` recebe as entradas como texto, e o
	// workflow converte-as pelo tipo declarado. Sem `publicar_sempre`, valeria o `true` que o
	// botão tem por omissão, e cada ronda agendada passava a pedir à fonte num dia sem jogos.
	const envio = await disparar(env, env.WORKFLOW_DADOS, env.REF || 'main',
		{ agendamento: devida.cron, publicar_sempre: 'false' });
	return `ronda agendada \`${devida.cron}\` ${envio.ok ? 'lançada' : `falhou ${envio.status} ${envio.corpo}`}`;
}

/**
 * Se este tique é dos de dia — os que tratam de jogos — ou dos da noite, que só vigiam.
 *
 * ## Isto existe por causa de uma pergunta do dono, a 16/10/2026
 *
 * *"esta alteração faz com que hajam mais chamadas à APL?"*. A vigia de produção não faz
 * nenhuma — sonda o nosso próprio site. Mas eu tinha acrescentado um `cron` para a noite, e
 * esse punha o `scheduled` inteiro a correr lá: incluindo o cão de guarda, que lança a **ronda
 * completa** e essa sim pede ~75 páginas à APL.
 *
 * Fui ver se podia disparar de facto. O `decidir` só olha para os jogos de **hoje**, pela data
 * de Lisboa, logo às 03:00 não há jogos por fechar e o guarda cala-se. Mas o tique das 23:00
 * UTC, **a partir de 25/10/2026** — quando Portugal volta a UTC+0 — cai às 23:00 de Lisboa,
 * ainda no mesmo dia: um jogo das 21:30 sem resultado está 90 minutos atrasado, e o guarda
 * lançaria uma ronda que hoje espera pela das 00:30.
 *
 * Uma ronda a mais não é um disparate — é precisamente para isso que o guarda existe. Mas não
 * era a intenção desta alteração, e a regra do projecto é contar o custo **antes** de
 * acrescentar pedidos. Por isso os tiques da noite fazem só a vigia, e o custo em pedidos à
 * APL fica **exactamente igual ao de antes**: zero de diferença. Dar cobertura nocturna ao cão
 * de guarda é outra decisão, com a sua própria conta.
 *
 * @param {number} instante
 */
export const eTiqueDeDia = (instante) => {
	const h = new Date(instante).getUTCHours();
	return h >= 6 && h <= 22;
};

/**
 * O que o `?verificar` conclui da resposta da GitHub ao disparo sobre um ramo inexistente.
 *
 * Só o 422 *No ref found* prova a permissão. A 28/11/2026, às 14:57, o `?verificar` dizia
 * "pode lançar workflows" e as rondas não corriam desde as 14:00: a GitHub respondia 422 com
 * *"Actions has been disabled for this user"*, porque tinha desactivado as Actions da conta
 * (o perfil e os repositórios davam 404 a quem estava de fora). O código só olhava para o
 * número, e o 422 que devia ser a boa notícia era a pior notícia do dia.
 */
export function lerVerificacao(status, corpo = '') {
	if (status === 422 && /no ref found/i.test(corpo)) {
		return { pode: true, nota: 'o 422 No ref found é o esperado: a permissão está boa e o ramo de teste não existe, de propósito' };
	}
	if (status === 422 && /actions has been disabled/i.test(corpo)) {
		return { pode: false, nota: 'a GitHub desactivou as Actions desta conta: nenhuma ronda corre até a conta ser reposta — não é o token' };
	}
	if (status === 403) {
		return { pode: false, nota: 'um 403 aqui é falta da permissão Actions: Read and write — ver o README' };
	}
	return { pode: false, nota: 'resposta inesperada: ler o campo resposta' };
}

export default {
	async scheduled(evento, env, ctx) {
		// **O relógio passa a ser também o relógio do observador.**
		//
		// Os `cron` do Worker observador deixaram de disparar a 09/10/2026 — aceites ao
		// publicar, com o `wrangler` a confirmar os dois `schedule`, e nunca executados.
		// Medido nessa noite: dez minutos de `wrangler tail` sem uma única invocação agendada,
		// e a última escrita dele às 09:58 da manhã. A consola mostrou "tudo em ordem" a noite
		// toda com o observador morto há catorze horas, que é a pior forma de falhar.
		//
		// Este `cron` dispara — é ele que lança o ciclo ao vivo, e isso vê-se nas corridas da
		// GitHub. Enquanto a causa do outro não for encontrada, é daqui que o observador
		// recebe o impulso.
		//
		// **Separado do resto e à frente dele**, de propósito: se o `decidir` falhar, o
		// observador tem de ser avisado à mesma — é precisamente quando há alguma coisa para
		// observar. E sem `await` no caminho crítico: um observador em baixo não pode atrasar
		// o lançamento de uma ronda.
		// Pela ligação de serviço e não pelo endereço público: a Cloudflare responde 404 a um
		// Worker que chame outro por `workers.dev` — medido a 10/10/2026. Ver o `wrangler.toml`.
		// O nome do anfitrião no URL é irrelevante numa ligação de serviço; só o caminho conta.
		ctx.waitUntil(
			env.OBSERVADOR.fetch('https://observador/observar', {
				headers: { 'user-agent': 'hoquei-relogio' }
			})
				.then((r) => console.log(`observador: HTTP ${r.status}`))
				.catch((e) => console.log(`observador: ${String(e).slice(0, 80)}`))
		);

		// **Produção primeiro.** Separado do resto e sem `await` no caminho crítico, pela mesma
		// razão do observador: se o `decidir` rebentar, isto tem de correr à mesma — e um site
		// em baixo é a coisa que mais depressa se quer saber.
		ctx.waitUntil(
			vigiarProducao(env)
				.then((v) =>
					console.log(
						v.sa
							? 'produção: responde'
							: `produção: /contar deu ${v.estado} — verificação ${v.disparou ? 'disparada' : `não disparada (HTTP ${v.http})`}`
					)
				)
				.catch((e) => console.log(`produção: ${String(e).slice(0, 80)}`))
		);

		// **As rondas agendadas, de dia e de noite.** É a única coisa que um tique da noite faz
		// além da vigia, e não muda a conta do `eTiqueDeDia`: são as rondas que já estavam
		// aprovadas no `dados.yml` (a das 23:30 UTC e a da meia-noite dos dias úteis caem em
		// tiques da noite), e não um socorro novo. Separado e à frente, como a vigia: um
		// `decidir` que rebente não pode levar a ronda com ele.
		ctx.waitUntil(
			cumprirRonda(env, evento.scheduledTime)
				.then((r) => r && console.log(r))
				.catch((e) => console.log(`ronda agendada: ${String(e).slice(0, 80)}`))
		);

		// Os tiques da noite ficam-se pela vigia e pela ronda agendada: nem jogos, nem cão de
		// guarda. Ver o `eTiqueDeDia` para a conta que levou a isto.
		if (!eTiqueDeDia(evento.scheduledTime)) return;

		ctx.waitUntil((async () => {
			const d = await decidir(env, new Date(evento.scheduledTime));
			if (d.erro) return console.log(`[${d.agora.hora}] ${d.erro}`);

			if (d.razoes.length) {
				// sem saber se já há uma à espera, dispara-se: na dúvida, cobre-se o jogo
				const fila = await corridas(env, env.WORKFLOW).catch(() => []);
				if (haEmEspera(fila)) {
					console.log(`[${d.agora.hora}] ${d.razoes.length} jogo(s) — já há uma corrida à espera de vez`);
				} else {
					const envio = await disparar(env, env.WORKFLOW);
					console.log(`[${d.agora.hora}] ${d.razoes.length} jogo(s) — disparo ${envio.ok ? 'aceite' : `falhou ${envio.status} ${envio.corpo}`}`);
				}
				for (const r of d.razoes) console.log(`    ${r}`);
			} else {
				console.log(`[${d.agora.hora}] nada a cobrir${d.nota ? ` (${d.nota})` : ''}`);
			}

			const guarda = await socorrer(env, d);
			if (guarda) {
				console.log(`[${d.agora.hora}] ${guarda}`);
				for (const a of d.atraso) console.log(`    ${a}`);
			}
		})());
	},

	async fetch(pedido, env) {
		// `?verificar` prova que o token tem permissão para lançar workflows **sem lançar
		// nenhum**: pede o disparo sobre um ramo que não existe. Sem permissão a GitHub
		// responde 403 antes de olhar para o ramo; com permissão chega a olhar e responde 422
		// "No ref found". Ou seja, aqui o 422 é a boa notícia.
		if (new URL(pedido.url).searchParams.has('verificar')) {
			const r = await disparar(env, env.WORKFLOW, 'refs/heads/ramo-que-nao-existe-para-testar-o-token');
			const v = lerVerificacao(r.status, r.corpo);
			return Response.json({
				token: v.pode ? 'pode lançar workflows' : 'NÃO pode lançar workflows',
				http: r.status,
				resposta: r.corpo.slice(0, 200),
				nota: v.nota,
			}, { status: v.pode ? 200 : 502, headers: { 'cache-control': 'no-store' } });
		}

		// `?producao` sonda sem disparar nada: serve para ver o que o `cron` veria.
		if (new URL(pedido.url).searchParams.has('producao')) {
			const v = await vigiarProducao(env, fetch, async () => ({ ok: false, status: 0 }));
			return Response.json(
				{ sonda: `${env.SONDA}?novo=0`, estado: v.estado, sa: v.sa, nota: 'não disparou nada' },
				{ status: v.sa ? 200 : 502, headers: { 'cache-control': 'no-store' } }
			);
		}

		const d = await decidir(env, new Date());
		return Response.json({
			agora: `${d.agora.data} ${d.agora.hora} Europe/Lisbon`,
			dispararia: d.razoes.length > 0,
			jogos: d.razoes,
			guarda: {
				jogosPorFechar: d.atraso,
				idadeDosDadosEmMinutos: d.idade ?? null,
				socorreria: d.atraso.length > 0 && (d.idade ?? 0) >= DADOS_VELHOS,
			},
			nota: d.nota ?? null,
			erro: d.erro ?? null,
		}, { headers: { 'cache-control': 'no-store' } });
	},
};
