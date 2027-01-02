/**
 * O observador: mede uma janela de jogos pelo lado de quem usa a app, na nuvem.
 *
 * Havia um `scripts/observar.py` a fazer isto no portátil do dono, e isso não é um teste a
 * sério: se o Mac adormece, a medição morre e ficamos sem saber. Isto corre na Cloudflare, de
 * minuto a minuto, esteja quem estiver acordado.
 *
 * **Worker à parte, e não dentro do `relogio`.** O relógio é a peça que mantém a app viva ao
 * fim de semana — é ele que acorda a ronda ao vivo quando o agendador da GitHub não o faz. Um
 * defeito neste observador não pode parar aquele.
 *
 * ## O que mede, e o que não mede
 *
 * Lê **só o que nós publicamos**: `meta.json` e `agenda.json` do nosso CDN. Nunca toca na
 * APL — uma segunda coisa a raspar seria exactamente o que a Decisão 1 proíbe, e a fonte é o
 * servidor de uma associação.
 *
 * A consequência honesta: **não** diz quanto tempo um golo demora desde que é marcado. Isso
 * exige alguém no pavilhão com um cronómetro, como se mediu a 03/10/2026 (~20 s da mesa +
 * ~15 s nossos). O que mede são as falhas que já nos morderam:
 *
 * | o que se registra | a falha que apanha |
 * |---|---|
 * | `publicacao` | o ciclo ao vivo parado a meio de um jogo |
 * | `resultado` | se os golos aparecem, e com que intervalo |
 * | `ao_vivo` | a marca presa horas depois do apito final |
 * | `erro` | o CDN a responder mal |
 *
 * ## Porque é que não escreve a cada minuto
 *
 * O KV gratuito dá **1 000 escritas por dia**, partilhadas com o contador de utilização. Por
 * isso só se escreve quando **algo mudou**: a leitura de cada minuto custa uma leitura (há
 * 100 000) e a escrita só acontece se houver evento novo. Numa noite de jogos isso são ~300
 * escritas no pior caso — uma por minuto, quando a ronda ao vivo está a publicar sem parar.
 */


const BASE = 'https://hoquei.pages.dev/v1/aplisboa/2026-27';
// O contacto é o site e não o repositório, desde 10/12/2026 — ver `scraper/src/hoquei/agente.py`.
const UA = 'hoqueiAPP-observador/1.0 (+https://hoquei.pages.dev)';

/** `sv-SE` dá "2026-10-08 19:30": ISO sem montar a data campo a campo, e com o fuso certo. */
export function emLisboa(quando = new Date()) {
	const s = quando.toLocaleString('sv-SE', { timeZone: 'Europe/Lisbon' });
	return { dia: s.slice(0, 10), hora: s.slice(11, 19) };
}

async function ler(caminho) {
	const r = await fetch(`${BASE}/${caminho}`, {
		headers: { 'User-Agent': UA },
		// sem isto a própria Cloudflare serve-nos a cópia em cache e mediríamos a cache,
		// não a publicação
		cache: 'no-store'
	});
	if (!r.ok) throw new Error(`${caminho}: HTTP ${r.status}`);
	return r.json();
}

/** O estado que interessa de cada jogo de hoje, achatado para comparar. */
export function retrato(agenda, dia) {
	const jogos = Array.isArray(agenda) ? agenda : agenda.jogos ?? [];
	const r = {};
	for (const j of jogos) {
		if (j.data !== dia || !j.id) continue;
		r[j.id] = {
			h: (j.hora ?? '').slice(0, 5),
			c: j.casa,
			f: j.fora,
			gc: j.gc ?? null,
			gf: j.gf ?? null,
			v: !!j.ao_vivo,
			s: j.situacao ?? null
		};
	}
	return r;
}

/**
 * Os eventos entre dois retratos.
 *
 * Função pura, e separada do Worker de propósito: é o que o `teste.mjs` pode exercitar sem
 * rede nem KV.
 */
export function diferencas(antes, depois, carimboAntes, carimboDepois, aDecorrer = null) {
	const ev = [];
	if (carimboDepois && carimboDepois !== carimboAntes) {
		// `v` = jogos a decorrer no momento desta publicação. Serve para distinguir um
		// intervalo entre publicações que é silêncio normal — o ciclo só publica quando algo
		// muda, e dez minutos sem golos são dez minutos sem publicar — de um intervalo que é
		// o ciclo parado com jogos em campo. Sem isto, o relatório contava 5 "buracos" numa
		// noite em que correu tudo bem.
		ev.push({ tipo: 'publicacao', generated_at: carimboDepois, v: aDecorrer });
	}
	for (const [id, d] of Object.entries(depois)) {
		const a = antes?.[id];
		if (!a) {
			ev.push({ tipo: 'jogo', id: Number(id), hora: d.h, casa: d.c, fora: d.f });
			continue;
		}
		if (a.gc !== d.gc || a.gf !== d.gf) {
			ev.push({
				tipo: 'resultado',
				id: Number(id),
				de: `${a.gc}-${a.gf}`,
				para: `${d.gc}-${d.gf}`,
				situacao: d.s
			});
		}
		if (a.v !== d.v) ev.push({ tipo: 'ao_vivo', id: Number(id), aceso: d.v, situacao: d.s });
		else if (a.s !== d.s) ev.push({ tipo: 'situacao', id: Number(id), de: a.s, para: d.s });
	}
	return ev;
}

/**
 * A saúde da cadeia **agora**, calculada da agenda que já se leu.
 *
 * É o número que diz se a app está neste instante a mentir a alguém, e é a única coisa aqui
 * que vale a pena interromper o dono para lhe contar. As três regras saíram de falhas reais:
 *
 * * `sem_resultado` — o A STUART HCM–PAREDE FC A das 15h30, a 05/10, ficou sem resultado
 *   até à noite. Duas horas depois do apito inicial um jogo tem de ter resultado;
 * * `ao_vivo_preso` — o HC VASCO GAMA das 12h dizia "2ª Parte (3:41)" às 19h37;
 * * `publicacao_velha` — com jogos a decorrer, o ciclo publica de 30 em 30 segundos. Cinco
 *   minutos de silêncio é o ciclo parado, e foi isso que aconteceu nas tardes em que o
 *   agendador da GitHub não criou corrida nenhuma.
 */
export function saude(agenda, dia, hora, geradoEm, agoraMs = Date.now()) {
	const jogos = Array.isArray(agenda) ? agenda : agenda.jogos ?? [];
	const minutos = (h) => {
		const [a, b] = (h ?? '').split(':').map(Number);
		return Number.isFinite(a) ? a * 60 + (b || 0) : null;
	};
	const agoraMin = minutos(hora);
	const doDia = jogos.filter((j) => j.data === dia && j.hora);

	const semResultado = [];
	const presos = [];
	let aDecorrer = 0;
	for (const j of doDia) {
		const inicio = minutos(j.hora);
		if (inicio === null) continue;
		const decorridos = agoraMin - inicio;
		// **Um jogo acabado não está a decorrer.**
		//
		// A primeira versão contava como "na janela" qualquer jogo nas três horas seguintes
		// ao apito inicial, tivesse acabado ou não. Resultado medido a 08/10/2026 às 22:35,
		// dez minutos depois do último jogo terminar: a saúde ficou **vermelha** com
		// "publicação parada com jogos a decorrer" — porque os jogos das 20:00 ainda caíam
		// na janela de três horas e o ciclo, com razão, já não publicava nada.
		//
		// Isto teria aberto uma issue e mandado um email ao dono em **todas** as noites de
		// jogos, no momento em que tudo tinha corrido bem. Um aviso que grita por nada é um
		// aviso que se aprende a ignorar, e aí deixa de servir para o caso a sério.
		const acabado = (j.gc ?? null) !== null && !j.ao_vivo;
		if (decorridos >= -15 && decorridos <= 180 && !acabado) aDecorrer++;
		if (decorridos > 120 && (j.gc ?? null) === null) semResultado.push(j.id);
		if (decorridos > 180 && j.ao_vivo) presos.push(j.id);
	}

	const idade = geradoEm ? Math.round((agoraMs - Date.parse(geradoEm)) / 60000) : null;
	const publicacaoVelha = aDecorrer > 0 && idade !== null && idade > 5;

	const vermelho = semResultado.length > 0 || presos.length > 0 || publicacaoVelha;
	return {
		estado: vermelho ? 'vermelho' : 'verde',
		jogos_hoje: doDia.length,
		a_decorrer: aDecorrer,
		sem_resultado: semResultado,
		ao_vivo_preso: presos,
		dados_com_minutos: idade,
		publicacao_velha: publicacaoVelha
	};
}

/**
 * Avisar quando a cadeia muda de cor — e avisar **de maneira que chegue**.
 *
 * ## A perna que faltava
 *
 * Isto abria a issue aqui, com `POST /issues`, e recebia 201. O que nunca fez foi chegar a
 * alguém: o token é pessoal, logo a issue nascia com o dono por autor, e **a GitHub não
 * notifica ninguém das suas próprias acções**. Confirmado a 09/10/2026 a perguntar quem era
 * o autor da issue de teste: `pmontezinho17`, ele mesmo. Não se apanha a ler o código — o
 * `POST` devolve 201, que é sucesso.
 *
 * Agora quem escreve a issue é o `aviso.yml`, com o `GITHUB_TOKEN` embutido das Actions, cujo
 * actor é o `github-actions[bot]`. Outro actor, logo há notificação.
 *
 * O que este Worker faz é **compor o texto e despachar o workflow**. O texto fica aqui porque
 * é aqui que está o diagnóstico; a entrega fica lá porque é lá que há um actor que notifica.
 *
 * Precisa de `Actions: Read and write` no token. Só `Actions: Read-only` dá 403 ao despachar,
 * e o `/verificar-aviso` di-lo por palavras.
 */
async function avisar(env, antes, agora, dia) {
	if (!env.GITHUB_TOKEN) return 'sem token: aviso não enviado';
	const passouAVermelho = antes !== 'vermelho' && agora.estado === 'vermelho';
	const voltouAVerde = antes === 'vermelho' && agora.estado === 'verde';
	if (!passouAVermelho && !voltouAVerde) return null;

	const corpo = passouAVermelho
		? [
				`A ${dia}, às ${emLisboa().hora}, a cadeia passou a vermelho.`,
				'',
				agora.sem_resultado?.length
					? `- **${agora.sem_resultado.length} jogo(s) sem resultado** há mais de 2 h: ${agora.sem_resultado.join(', ')}`
					: null,
				agora.ao_vivo_preso?.length
					? `- **"ao vivo" preso** em: ${agora.ao_vivo_preso.join(', ')}`
					: null,
				agora.publicacao_velha
					? `- **os dados têm ${agora.dados_com_minutos} min** e há ${agora.a_decorrer} jogo(s) na janela`
					: null,
				'',
				`Consola: ${env.CONSOLA ?? 'https://hoquei-observador.ok4sticks.workers.dev/'}`,
				'',
				'_Composto pelo `worker/observador` e aberto pelo `aviso.yml`. Fecha-se sozinha_',
				'_quando voltar a verde._'
			]
				.filter((l) => l !== null)
				.join('\n')
		: '';

	const r = await despachar(env, {
		estado: passouAVermelho ? 'vermelho' : 'verde',
		dia,
		corpo
	});
	// 204 é o "aceite" da GitHub: a corrida entra em fila e abre a issue daí a ~20 s
	if (r.ok) return `aviso despachado (${passouAVermelho ? 'vermelho' : 'verde'})`;
	return `o despacho do aviso falhou: HTTP ${r.status}`;
}

/** Despachar o `aviso.yml`. Devolve o estado, porque um aviso que não sai tem de ficar escrito. */
async function despachar(env, inputs) {
	const url = `https://api.github.com/repos/${env.REPO}/actions/workflows/aviso.yml/dispatches`;
	try {
		const r = await fetch(url, {
			method: 'POST',
			headers: {
				'User-Agent': UA,
				Authorization: `Bearer ${env.GITHUB_TOKEN}`,
				Accept: 'application/vnd.github+json',
				'X-GitHub-Api-Version': '2022-11-28',
				'Content-Type': 'application/json'
			},
			body: JSON.stringify({ ref: env.REF ?? 'main', inputs })
		});
		return {
			ok: r.status === 204,
			status: r.status,
			corpo: r.status === 204 ? '' : (await r.text()).slice(0, 200)
		};
	} catch (e) {
		return { ok: false, status: 0, corpo: String(e).slice(0, 120) };
	}
}

/**
 * Os pedidos à fonte, distribuídos pelas horas do dia.
 *
 * O `meta.json` traz um total do dia que **só cresce**, acumulado no próprio ficheiro pelo
 * raspador — ver `acumular_pedidos`. Aqui faz-se a diferença entre duas leituras, e quem a
 * soma à hora certa é o `INSERT ... ON CONFLICT` do D1, que não tem corrida.
 *
 * **Uma descida significa recomeço, não pedidos negativos.** Uma corrida nova parte do
 * ficheiro commitado, que pode ser de há horas e ter um total menor; aí conta-se o valor novo
 * como sendo tudo o que há, em vez de uma diferença negativa.
 *
 * Devolve `{tipo: delta}` — só o que cresceu. Antes isto acumulava um objecto de baldes no
 * estado, e era essa acumulação em memória que obrigava a reescrever o estado inteiro a cada
 * minuto. Em SQL é uma linha por hora e por tipo.
 */
export function deltas(totalAntes, totalAgora, mesmoDia) {
	const antes = (mesmoDia && totalAntes) || {};
	const agora = totalAgora || {};
	const saida = {};
	for (const [tipo, n] of Object.entries(agora)) {
		const delta = n >= (antes[tipo] ?? 0) ? n - (antes[tipo] ?? 0) : n;
		if (delta > 0) saida[tipo] = delta;
	}
	return saida;
}

/**
 * Uma leitura: lê o que publicamos, compara com o retrato anterior, e grava o que mudou.
 *
 * **Escreve em D1 e não no KV**, desde 09/10/2026. A razão está no `dados/esquema.sql`, com
 * os números: o KV dá 1 000 escritas por dia e uma noite de quatro jogos gastava ~800.
 *
 * Tudo numa `batch`: as linhas de observação, a hora dos pedidos à fonte e o estado vão numa
 * só ida à base de dados, e ou entram todas ou não entra nenhuma.
 */
async function observar(env) {
	const { dia, hora } = emLisboa();
	const bd = env.DADOS;
	if (!bd) return { hora, erro: 'sem ligação à base de dados' };

	let estado = {};
	try {
		const linha = await bd.prepare('SELECT json FROM estado WHERE id = 1').first();
		if (linha?.json) estado = JSON.parse(linha.json);
	} catch {
		estado = {};
	}
	const anterior = estado;

	let eventos;
	let agoraSaude = null;
	let pedidos = {};
	try {
		const [meta, agenda] = await Promise.all([ler('meta.json'), ler('agenda.json')]);
		const agora = retrato(agenda, dia);
		agoraSaude = saude(agenda, dia, hora, meta.generated_at);
		eventos = diferencas(
			estado.retrato, agora, estado.generated_at, meta.generated_at, agoraSaude.a_decorrer
		);
		if (estado.saude?.estado !== agoraSaude.estado) {
			eventos.push({ tipo: 'saude', ...agoraSaude });
			const r = await avisar(env, estado.saude?.estado, agoraSaude, dia);
			if (r) eventos.push({ tipo: 'aviso', resultado: r });
		}
		// só se contam pedidos quando a ronda é nova: duas leituras da mesma ronda contariam
		// os mesmos pedidos duas vezes
		if (meta.generated_at !== estado.generated_at) {
			// **Compara-se o dia do próprio contador, e não o dia do observador.**
			//
			// Era `(estado.pedidos_dia?.dia ?? estado.dia) === dia`, com o `dia` do relógio do
			// observador. À meia-noite de Lisboa isso mentia: o `meta.json` publicado ainda
			// trazia o contador de ontem, o dia do observador já era hoje, os dois não
			// coincidiam e o acumulado de ontem **inteiro** entrava como novo em hoje.
			//
			// Medido a 10/10/2026 às 06:50: a consola dava 310 pedidos no dia, quando o
			// `meta.json` dizia 77. A diferença era exactamente os 233 de ontem — 111 + 37 em
			// calendários, 111 + 37 em classificações, nos quatro tipos.
			//
			// O `pedidos_dia.dia` do raspador é a verdade sobre a que dia os pedidos
			// pertencem. É com ele que se compara, e é nele que se grava.
			pedidos = deltas(
				estado.pedidos_dia?.por_tipo,
				meta.pedidos_dia?.por_tipo,
				!!meta.pedidos_dia?.dia && estado.pedidos_dia?.dia === meta.pedidos_dia.dia
			);
		}
		estado = {
			retrato: agora,
			generated_at: meta.generated_at,
			dia,
			saude: agoraSaude,
			pedidos_fonte: meta.pedidos_fonte ?? null,
			pedidos_falhados: meta.pedidos_falhados ?? null,
			// as tabelas da APL a que falta uma equipa que já jogou — o caso do SC TOMAR, de 01/12 a
			// 08/12/2026, que só se soube por um email. **Não mexe na cor da saúde**: é a fonte que
			// está mal e não a nossa cadeia, e um aviso por email de cada vez que a APL se engana
			// numa inscrição era um aviso que se aprendia a ignorar. Ver `tabelas_incompletas.py`.
			tabelas_incompletas: meta.tabelas_incompletas ?? null,
			pedidos_dia: meta.pedidos_dia ?? null
		};
	} catch (e) {
		eventos = [{ tipo: 'erro', detalhe: String(e).slice(0, 200) }];
	}

	// **O pulso: escreve-se sempre, mesmo quando nada mudou.**
	//
	// Antes isto saía daqui sem escrever quando não havia novidade, e era uma poupança bem
	// intencionada que escondeu a pior falha possível. A 09/10/2026 os `cron` deste Worker
	// deixaram de disparar — aceites ao publicar, nunca executados — e a consola mostrou
	// **"tudo em ordem" a noite toda** com o observador morto há catorze horas. Um sistema de
	// vigilância que não sabe dizer se está vivo é pior do que não ter nenhum: dá confiança
	// sem a merecer.
	//
	// Custa uma linha reescrita por leitura — ~700 por dia, contra as 100 000 do plano. É
	// barato e é o que transforma uma avaria silenciosa numa avaria visível.
	const escritas = [];
	for (const e of eventos) {
		escritas.push(
			bd
				.prepare(
					`INSERT INTO observacao (dia, hora, tipo, jogo, de, para, situacao, a_decorrer, detalhe)
					 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`
				)
				.bind(
					dia,
					hora,
					e.tipo,
					e.id ?? null,
					e.de ?? null,
					e.para ?? null,
					e.situacao ?? null,
					e.v ?? e.a_decorrer ?? null,
					// o que não tem coluna própria vai em JSON, para um evento novo não obrigar
					// a uma migração
					JSON.stringify(
						Object.fromEntries(
							Object.entries(e).filter(
								([k]) => !['tipo', 'id', 'de', 'para', 'situacao', 'v'].includes(k)
							)
						)
					)
				)
		);
	}
	// **A hora da ronda, e não a hora em que reparámos nela.** Os pedidos foram feitos quando
	// o raspador correu; bucketizá-los pela hora da observação punha tudo o que aconteceu antes
	// da primeira leitura do dia no balde dessa leitura — numa sexta-feira isso era a ronda das
	// 00:30 a aparecer às 17h. O `generated_at` diz quando a ronda publicou, e é esse o balde.
	//
	// Só quando a ronda é do próprio dia: uma ronda das 23:50 observada às 00:01 cairia no
	// balde das 23h de um dia que acabou de começar.
	// **O dia e a hora da linha vêm da ronda, não do observador.** A ronda das 00:30 de
	// Lisboa corre depois da meia-noite e os seus pedidos são de hoje; uma ronda das 23:50
	// observada às 00:02 é de ontem, e tem de ir para ontem. Quem sabe isso é o raspador, no
	// `pedidos_dia.dia`.
	const diaDosPedidos = estado.pedidos_dia?.dia ?? dia;
	const daRonda = estado.generated_at ? emLisboa(new Date(estado.generated_at)) : null;
	const horaDaRonda =
		daRonda?.dia === diaDosPedidos ? Number(daRonda.hora.slice(0, 2)) : Number(hora.slice(0, 2));
	for (const [tipo, n] of Object.entries(pedidos)) {
		escritas.push(
			bd
				.prepare(
					`INSERT INTO pedido_fonte (dia, hora, tipo, n) VALUES (?, ?, ?, ?)
					 ON CONFLICT (dia, hora, tipo) DO UPDATE SET n = n + excluded.n`
				)
				.bind(diaDosPedidos, horaDaRonda, tipo, n)
		);
	}
	// **A limpeza, uma vez por dia e não a cada minuto.** O D1 não tem expiração como o KV
	// tinha, por isso as linhas ficam para sempre se ninguém as apagar — e o KV limpava-se
	// sozinho com um TTL de 120 dias. Isto corre só na primeira observação de um dia novo,
	// que é quando `anterior.dia` ainda diz ontem: um `DELETE` por dia contra 1 400 se fosse
	// a cada invocação.
	//
	// 90 dias chega para olhar para trás numa época e não ameaça nada: um dia de jogos dá
	// ~2 000 linhas de observação, logo 90 dias são ~180 000 linhas e uns 20 MB, contra os
	// 5 GB do plano. Os contadores (`visita`, `aparelho`, `pedido_fonte`) **não** se apagam:
	// são uma linha por dia e são precisamente o histórico que o dono quer ver crescer.
	if (anterior?.dia && anterior.dia !== dia) {
		escritas.push(
			bd.prepare("DELETE FROM observacao WHERE dia < date(?, '-90 days')").bind(dia)
		);
	}

	// O `actualizado` é o pulso e escreve-se sempre; o `json` só se substitui quando há um
	// retrato novo, senão uma leitura falhada apagava o último estado bom.
	escritas.push(
		bd
			.prepare(
				estado.retrato
					? `INSERT INTO estado (id, actualizado, json) VALUES (1, ?, ?)
					   ON CONFLICT (id) DO UPDATE SET actualizado = excluded.actualizado, json = excluded.json`
					: `INSERT INTO estado (id, actualizado, json) VALUES (1, ?, ?)
					   ON CONFLICT (id) DO UPDATE SET actualizado = excluded.actualizado`
			)
			.bind(`${dia} ${hora}`, JSON.stringify(estado))
	);

	try {
		await bd.batch(escritas);
	} catch (e) {
		// Uma medição perdida não é motivo para nada, e nunca pode derrubar a invocação do
		// cron: o `waitUntil` propagaria a excepção.
		return { hora, eventos: eventos.length, erro_a_gravar: String(e).slice(0, 120) };
	}
	return { hora, eventos: eventos.length, saude: agoraSaude?.estado ?? null };
}


/**
 * Quem pede à APL, e com que nome aparece na consola. É a lista do `scraper/src/hoquei/
 * registo.py`: uma origem que não esteja aqui é recusada, porque um processo novo a pedir à
 * fonte tem de ter sido pensado e contado antes.
 */
// a `medicao` é a do atraso da "Jogos do Dia" da FPP, a 21/11/2026: pede ao mesmo servidor.
// As `_fpp` são as ligas nacionais (`docs/11-ligas-nacionais.md`): o mesmo servidor, contadas à
// parte porque o dono quer ver quanto pede cada fonte.
export const ORIGENS = ['producao', 'aovivo', 'testes', 'sonda', 'medicao',
	'producao_fpp', 'aovivo_fpp', 'testes_fpp', 'aovivo_hp', 'testes_hp'];

/**
 * **As idas ao `hp.fpp.pt`**, que é outro servidor (21/11/2026): a "Jogos do Dia" e a timeline
 * de cada jogo, do ciclo ao vivo nacional. Entram na mesma tabela, com tipos seus, e a consola
 * desenha-as à parte; aqui só não podem passar por "a última ida à APL".
 */
export const ORIGENS_HP = ['aovivo_hp', 'testes_hp'];

/**
 * Uma contagem de ronda, validada, ou `null`.
 *
 * Função pura, para o `teste.mjs`. **O que entra aqui vem de fora** — de um runner da GitHub,
 * com uma chave, mas de fora —, e por isso só passa o que tem a forma de uma ronda: uma origem
 * conhecida, pedidos inteiros e pequenos, e uma hora de há menos de dois dias. Um erro nosso
 * num workflow não pode encher a base de lixo.
 *
 * @param {any} corpo
 * @param {number} agoraMs
 */
export function validarRonda(corpo, agoraMs = Date.now()) {
	if (!corpo || typeof corpo !== 'object' || !ORIGENS.includes(corpo.origem)) return null;
	const quando = Date.parse(corpo.quando);
	if (!Number.isFinite(quando) || Math.abs(agoraMs - quando) > 2 * 86400000) return null;
	const por = corpo.por_tipo;
	if (!por || typeof por !== 'object' || Array.isArray(por)) return null;
	const entradas = Object.entries(por);
	if (!entradas.length || entradas.length > 8) return null;
	/** @type {Record<string, number>} */
	const por_tipo = {};
	for (const [tipo, n] of entradas) {
		if (!/^[a-z_]{1,20}$/.test(tipo) || !Number.isInteger(n) || n < 0 || n > 5000) return null;
		if (n) por_tipo[tipo] = n;
	}
	const total = Object.values(por_tipo).reduce((a, b) => a + b, 0);
	if (!total) return null;
	const falhados = Number.isInteger(corpo.falhados) && corpo.falhados >= 0 ? corpo.falhados : 0;
	const corrida = typeof corpo.corrida === 'string' ? corpo.corrida.slice(0, 40) : null;
	const { dia, hora } = emLisboa(new Date(quando));
	return { dia, hora, origem: corpo.origem, total, falhados, por_tipo, corrida };
}

/** Comparação em tempo constante: uma comparação de texto diria, pela demora, quanto acertou. */
async function chaveCerta(dada, certa) {
	const c = new TextEncoder();
	const a = c.encode(dada);
	const b = c.encode(certa);
	// com tamanhos diferentes compara-se a certa consigo própria, para a demora não o denunciar
	return a.byteLength === b.byteLength
		? crypto.subtle.timingSafeEqual(a, b)
		: !crypto.subtle.timingSafeEqual(b, b);
}

/**
 * **Os totais das rondas, somados quando cada ronda chega** (22/11/2026).
 *
 * A consola lia a `ronda_fonte` inteira de cada dia, e a semana toda por `json_each` para o
 * gráfico dos dias anteriores: milhares de linhas por carga, e a tabela não se apaga, por isso o
 * custo crescia com a época. Com a consola a recarregar de minuto a minuto, uma tarde aberta
 * chegava perto das 5 000 000 de linhas lidas por dia do plano grátis. O dono perguntou por uma
 * vista materializada; o D1 é SQLite e não as tem, e uma `VIEW` lê as linhas de base de cada vez.
 * **O equivalente é isto**: duas tabelas pequenas, por dia, hora, origem e tipo, a que cada ronda
 * soma o que pediu na mesma transacção em que é guardada. Ficam sempre certas, sem atraso, e
 * sem gastar um dos cinco cron triggers da conta.
 *
 * **A primeira ronda depois de publicar isto reconstrói os totais** a partir da `ronda_fonte`, na
 * mesma transacção, e deixa a marca. Duas rondas a fazê-lo ao mesmo tempo reconstroem as duas a
 * partir de tudo o que está guardado, e dão o mesmo — é por isso que a reconstrução apaga antes
 * de somar, em vez de somar por cima. Enquanto não houver marca, a consola lê como antes.
 */
export const SQL_TOTAIS = {
	criar: [
		`CREATE TABLE IF NOT EXISTS ronda_hora (
		   dia TEXT NOT NULL, hora INTEGER NOT NULL, origem TEXT NOT NULL, tipo TEXT NOT NULL,
		   n INTEGER NOT NULL, PRIMARY KEY (dia, hora, origem, tipo)) WITHOUT ROWID`,
		`CREATE TABLE IF NOT EXISTS ronda_dia (
		   dia TEXT NOT NULL, origem TEXT NOT NULL, rondas INTEGER NOT NULL,
		   pedidos INTEGER NOT NULL, PRIMARY KEY (dia, origem)) WITHOUT ROWID`,
		'CREATE TABLE IF NOT EXISTS marca (nome TEXT PRIMARY KEY, quando TEXT NOT NULL)',
		// a "última ida ao hp.fpp.pt" é uma linha só com isto; sem ele percorria a tabela toda
		'CREATE INDEX IF NOT EXISTS idx_ronda_fonte_origem ON ronda_fonte (origem, id)'
	],
	marca: "SELECT 1 AS ok FROM marca WHERE nome = 'totais_ronda'",
	reconstruir: [
		'DELETE FROM ronda_hora',
		'DELETE FROM ronda_dia',
		`INSERT INTO ronda_hora (dia, hora, origem, tipo, n)
		 SELECT r.dia, CAST(substr(r.hora, 1, 2) AS INTEGER), r.origem, j.key, SUM(j.value)
		 FROM ronda_fonte r, json_each(r.por_tipo) j GROUP BY 1, 2, 3, 4`,
		`INSERT INTO ronda_dia (dia, origem, rondas, pedidos)
		 SELECT dia, origem, COUNT(*), SUM(total) FROM ronda_fonte GROUP BY dia, origem`,
		"INSERT OR REPLACE INTO marca (nome, quando) VALUES ('totais_ronda', ?)"
	],
	somarHora: `INSERT INTO ronda_hora (dia, hora, origem, tipo, n) VALUES (?, ?, ?, ?, ?)
	            ON CONFLICT (dia, hora, origem, tipo) DO UPDATE SET n = n + excluded.n`,
	somarDia: `INSERT INTO ronda_dia (dia, origem, rondas, pedidos) VALUES (?, ?, 1, ?)
	           ON CONFLICT (dia, origem) DO UPDATE SET rondas = rondas + 1,
	           pedidos = pedidos + excluded.pedidos`,
	horasDoDia: 'SELECT hora, tipo, SUM(n) AS n FROM ronda_hora WHERE dia = ? GROUP BY hora, tipo',
	origensDoDia: 'SELECT origem, rondas, pedidos FROM ronda_dia WHERE dia = ?',
	porDia: (marcas) =>
		`SELECT dia, tipo, SUM(n) AS n FROM ronda_hora WHERE dia IN (${marcas}) GROUP BY dia, tipo`
};

/** Os totais já foram reconstruídos? Uma linha lida; sem a tabela, ainda não. */
async function totaisProntos(env) {
	try {
		return !!(await env.DADOS?.prepare(SQL_TOTAIS.marca).first());
	} catch {
		return false;
	}
}

/**
 * Quem pode **mandar fazer** alguma coisa: forçar uma leitura (`/observar`) ou ensaiar o aviso
 * (`/verificar-aviso`).
 *
 * **Até 29/11/2026 qualquer pessoa podia, sem chave.** O `/verificar-aviso` despacha o
 * `aviso.yml`, que abre uma issue pública e manda um email ao dono; o `/observar` escreve na
 * D1. A revisão externa de 16/10 apontou-o (R1 em `docs/03-backlog.md`) e ficou por fazer; a
 * de 29/11 voltou a apontá-lo (T3). Nesse dia já não era só quota: na véspera a GitHub tinha
 * desactivado as Actions da conta, e um anónimo a fazer disparar workflows em ciclo é
 * exactamente o tipo de carga que uma conta sinalizada não pode ter.
 *
 * Duas portas, e nenhuma pede um segredo novo:
 *
 * * **a ligação de serviço** — o relógio chama `https://observador/observar` pela ligação
 *   `OBSERVADOR`, e a consola pode fazer o mesmo pela sua. O endereço que chega aqui é o que
 *   o chamador escreveu; um pedido de fora chega sempre pelo `workers.dev`, porque é pelo nome
 *   que a Cloudflare o encaminha até aqui, e por isso não consegue trazer `observador`;
 * * **a `CHAVE_RONDAS`** — a mesma do `POST /ronda`, que as Actions já têm.
 *
 * @param {Request} pedido
 * @param {{ CHAVE_RONDAS?: string }} env
 */
export async function podeAgir(pedido, env) {
	if (new URL(pedido.url).hostname === 'observador') return true;
	const dada = (pedido.headers.get('Authorization') ?? '').replace(/^Bearer /, '');
	return Boolean(env.CHAVE_RONDAS && dada && (await chaveCerta(dada, env.CHAVE_RONDAS)));
}

/**
 * `POST /ronda` — uma ronda diz o que pediu à APL, tenha ou não publicado (B9.31).
 *
 * **Porque é que isto existe.** O observador só sabia dos pedidos pelo `meta.json` publicado,
 * e uma ronda sem novidade não publica. A 30/10/2026 a ronda das 00:30 pediu ~40 páginas e a
 * consola deu zero no dia. O dono pediu dois gráficos separados — as idas à APL e as
 * actualizações — e este é o lado das idas: quem conta é quem pediu.
 *
 * **Com chave**, ao contrário do resto deste Worker, porque é o único sítio que escreve o que
 * outro lhe manda. Sem ela qualquer pessoa podia inventar pedidos à APL na nossa consola. A
 * chave é o segredo `CHAVE_RONDAS`, igual dos dois lados — no Worker e nas Actions — e sem ele
 * configurado isto recusa tudo, em vez de aceitar tudo.
 *
 * Custa uma linha por ronda: ~600 num sábado de ciclo ao vivo, contra as 100 000 do plano.
 *
 * @param {Request} pedido
 * @param {{ DADOS?: D1Database, CHAVE_RONDAS?: string }} env
 */
async function receberRonda(pedido, env) {
	if (pedido.method !== 'POST') return new Response('só POST', { status: 405 });
	const dada = (pedido.headers.get('Authorization') ?? '').replace(/^Bearer /, '');
	if (!env.CHAVE_RONDAS || !dada || !(await chaveCerta(dada, env.CHAVE_RONDAS))) {
		return new Response('chave errada', { status: 401 });
	}
	if (!env.DADOS) return new Response('sem base de dados', { status: 503 });
	const texto = await pedido.text();
	if (texto.length > 2000) return new Response('grande de mais', { status: 413 });
	let ronda;
	try {
		ronda = validarRonda(JSON.parse(texto));
	} catch {
		ronda = null;
	}
	if (!ronda) return new Response('não tem a forma de uma ronda', { status: 400 });
	// **A tabela cria-se aqui**, como a `sugestao` no site: criar tabelas de fora exige um token
	// da Cloudflare com âmbito de D1, e a ligação do Worker é o único caminho garantido. Está
	// escrita no `dados/esquema.sql`, que é onde se vem ver o que existe.
	const prontos = await totaisProntos(env);
	const hora = Number(ronda.hora.slice(0, 2));
	const bd = env.DADOS;
	await bd.batch([
		bd.prepare(
			`CREATE TABLE IF NOT EXISTS ronda_fonte (
			   id INTEGER PRIMARY KEY AUTOINCREMENT, dia TEXT NOT NULL, hora TEXT NOT NULL,
			   origem TEXT NOT NULL, total INTEGER NOT NULL, falhados INTEGER NOT NULL DEFAULT 0,
			   por_tipo TEXT NOT NULL, corrida TEXT)`
		),
		bd.prepare('CREATE INDEX IF NOT EXISTS idx_ronda_fonte_dia ON ronda_fonte (dia)'),
		bd.prepare(
			`INSERT INTO ronda_fonte (dia, hora, origem, total, falhados, por_tipo, corrida)
			 VALUES (?, ?, ?, ?, ?, ?, ?)`
		).bind(
			ronda.dia,
			ronda.hora,
			ronda.origem,
			ronda.total,
			ronda.falhados,
			JSON.stringify(ronda.por_tipo),
			ronda.corrida
		),
		...SQL_TOTAIS.criar.map((q) => bd.prepare(q)),
		...(prontos
			? [
					...Object.entries(ronda.por_tipo).map(([tipo, n]) =>
						bd.prepare(SQL_TOTAIS.somarHora).bind(ronda.dia, hora, ronda.origem, tipo, n)
					),
					bd.prepare(SQL_TOTAIS.somarDia).bind(ronda.dia, ronda.origem, ronda.total)
				]
			: SQL_TOTAIS.reconstruir.map((q, i, todas) =>
					i === todas.length - 1
						? bd.prepare(q).bind(new Date().toISOString())
						: bd.prepare(q)
				))
	]);
	return new Response(null, { status: 204 });
}

/**
 * Provar que o aviso funciona, sem esperar que algo corra mal.
 *
 * **Porque é que isto existe:** a cadeia de aviso — saúde a vermelho → issue → email — esteve
 * construída e testada desde 06/10/2026 e **nunca chegou a ninguém**. Primeiro porque faltava
 * o segredo; depois, com o segredo lá, porque a issue nascia com o dono por autor e a GitHub
 * não notifica ninguém das suas próprias acções. Dois modos de falha seguidos, ambos
 * silenciosos, ambos a devolverem sucesso.
 *
 * Um aviso que não se consegue experimentar é um aviso em que não se pode confiar, e o dia em
 * que se descobre que não funciona é sempre o pior dia.
 *
 * Despacha o `aviso.yml` com `estado: teste`: ele abre uma issue com etiqueta `teste` — não
 * `cadeia`, para não se cruzar com a procura do aviso a sério — e fecha-a logo. **Percorre o
 * mesmo caminho que o aviso verdadeiro**, que é o que faz disto uma prova e não uma encenação.
 *
 * Correr outra vez sempre que o token for rodado.
 */
async function verificarAviso(env) {
	if (!env.GITHUB_TOKEN) return { ok: false, porque: 'sem GITHUB_TOKEN no Worker' };
	const { dia } = emLisboa();
	const r = await despachar(env, { estado: 'teste', dia, corpo: '' });
	if (r.ok) {
		return {
			ok: true,
			despacho: 'HTTP 204',
			corridas: `https://github.com/${env.REPO}/actions/workflows/aviso.yml`,
			leia_se:
				'despachado. A corrida abre a issue daí a ~20 s e o email sai na abertura — o ' +
				'autor é o github-actions[bot], que é o que faz a notificação existir. Ver a ' +
				'corrida no endereço acima.'
		};
	}
	return {
		ok: false,
		despacho: `HTTP ${r.status}`,
		porque:
			// 403 com as corridas a lerem-se bem significa uma coisa só, e é fácil de corrigir
			// sem tocar no segredo: editar as permissões do token não muda o seu valor
			r.status === 403
				? 'o token tem `Actions: Read-only` e para despachar precisa de `Actions: Read and write`'
				: r.corpo
	};
}

/**
 * O relatório de um dia: lê as observações desse dia e calcula a cadência.
 *
 * Em SQL, com `WHERE dia = ?`, em vez de desembrulhar um array JSON inteiro de uma chave do
 * KV. As linhas vêm com os nomes das colunas; converte-se para a forma que a página já
 * desenhava, que é mais curta (`t`, `id`, `v`) e não vale a pena mexer.
 */
async function relatorio(env, dia) {
	if (!env.DADOS) return vazio(dia, 'sem ligação à base de dados');
	let registo;
	try {
		const { results } = await env.DADOS.prepare(
			`SELECT hora AS t, tipo, jogo AS id, de, para, situacao, a_decorrer AS v, detalhe
			 FROM observacao WHERE dia = ? ORDER BY id`
		)
			.bind(dia)
			.all();
		registo = results ?? [];
	} catch (e) {
		return vazio(dia, String(e).slice(0, 160));
	}

	const pubs = registo.filter((e) => e.tipo === 'publicacao');
	const seg = (h) => {
		const [a, b, c] = h.split(':').map(Number);
		return a * 3600 + b * 60 + c;
	};
	const gaps = pubs.slice(1).map((p, i) => seg(p.t) - seg(pubs[i].t)).sort((a, b) => a - b);
	const mediana = gaps.length ? gaps[Math.floor(gaps.length / 2)] : null;
	// Só é buraco se havia jogos a decorrer do outro lado dele. `v` só existe desde
	// 08/10/2026 à noite; uma publicação sem `v` não se acusa, por não se saber.
	const buracos = pubs
		.slice(1)
		.map((p, i) => ({ s: seg(p.t) - seg(pubs[i].t), v: p.v }))
		.filter((g) => g.s > 180 && (g.v ?? 0) > 0)
		.map((g) => `${Math.round(g.s / 60)}min`);
	// **As actualizações por hora, à hora em que a ronda as fez** — o `generated_at` que a
	// publicação trouxe — e não à hora em que o observador reparou nelas. Fora do ciclo ao vivo
	// o observador lê de 10 em 10 ou de 30 em 30 minutos, e a ronda das 02:44 aparecia às 03h.
	/** @type {Record<number, number>} */
	const publicacoes_hora = {};
	for (const p of pubs) {
		let quando = null;
		try {
			quando = JSON.parse(p.detalhe ?? '{}').generated_at ?? null;
		} catch {
			quando = null;
		}
		const daRonda = quando ? emLisboa(new Date(quando)) : null;
		const h = Number((daRonda?.dia === dia ? daRonda.hora : p.t).slice(0, 2));
		publicacoes_hora[h] = (publicacoes_hora[h] ?? 0) + 1;
	}
	return {
		dia,
		eventos: registo.length,
		publicacoes: pubs.length,
		publicacoes_hora,
		cadencia_s: { mediana, minimo: gaps[0] ?? null, maximo: gaps[gaps.length - 1] ?? null },
		buracos_acima_de_3min: buracos,
		intervalos_longos_sem_jogos: gaps.filter((g) => g > 180).length - buracos.length,
		resultados: registo.filter((e) => e.tipo === 'resultado'),
		ao_vivo: registo.filter((e) => e.tipo === 'ao_vivo'),
		erros: registo.filter((e) => e.tipo === 'erro'),
		leia_se:
			'cadência = intervalos entre dados novos no nosso CDN. Não mede o tempo desde que ' +
			'o golo foi marcado: para isso é preciso alguém no pavilhão com um cronómetro.'
	};
}

/** Um relatório com a forma certa e nada dentro: a consola desenha-se à mesma, com o erro. */
function vazio(dia, porque) {
	return {
		dia,
		eventos: 0,
		publicacoes: 0,
		publicacoes_hora: {},
		cadencia_s: { mediana: null, minimo: null, maximo: null },
		buracos_acima_de_3min: [],
		intervalos_longos_sem_jogos: 0,
		resultados: [],
		ao_vivo: [],
		erros: [{ t: '', tipo: 'erro', detalhe: porque }],
		leia_se: porque
	};
}

/**
 * Os pedidos à fonte de um dia, em baldes por hora: `{0: {ficha: 3}, 20: {…}}`.
 *
 * Uma consulta, 24 linhas no pior caso realista. Antes isto vinha de um objecto acumulado
 * dentro do estado, que era preciso reescrever inteiro a cada minuto para lhe somar um.
 */
async function horasDoDia(env, dia) {
	if (!env.DADOS) return {};
	try {
		const { results } = await env.DADOS.prepare(
			'SELECT hora, tipo, n FROM pedido_fonte WHERE dia = ?'
		)
			.bind(dia)
			.all();
		const horas = {};
		for (const r of results ?? []) (horas[r.hora] ??= {})[r.tipo] = r.n;
		return horas;
	} catch {
		return {};
	}
}

/**
 * As idas à APL de um dia, juntas por hora e por quem as fez. Função pura, para o `teste.mjs`.
 *
 * @param {{ hora: string, origem: string, total: number, por_tipo: string | Record<string, number> }[]} linhas
 */
export function agruparIdas(linhas) {
	/** @type {Record<number, Record<string, number>>} */
	const horas = {};
	/** @type {Record<string, { rondas: number, pedidos: number }>} */
	const por_origem = {};
	for (const l of linhas) {
		const h = Number(l.hora.slice(0, 2));
		const por = typeof l.por_tipo === 'string' ? JSON.parse(l.por_tipo) : l.por_tipo;
		for (const [tipo, n] of Object.entries(por)) {
			(horas[h] ??= {})[tipo] = (horas[h][tipo] ?? 0) + n;
		}
		const o = (por_origem[l.origem] ??= { rondas: 0, pedidos: 0 });
		o.rondas += 1;
		o.pedidos += l.total;
	}
	return { horas, rondas: linhas.length, por_origem };
}

/**
 * As idas de um dia a partir dos totais, com a mesma forma do `agruparIdas`. Função pura.
 *
 * @param {{ hora: number, tipo: string, n: number }[]} horasLidas
 * @param {{ origem: string, rondas: number, pedidos: number }[]} origens
 */
export function dosTotais(horasLidas, origens) {
	if (!origens.length) return null;
	/** @type {Record<number, Record<string, number>>} */
	const horas = {};
	for (const l of horasLidas) (horas[l.hora] ??= {})[l.tipo] = l.n;
	/** @type {Record<string, { rondas: number, pedidos: number }>} */
	const por_origem = {};
	let rondas = 0;
	for (const o of origens) {
		por_origem[o.origem] = { rondas: o.rondas, pedidos: o.pedidos };
		rondas += o.rondas;
	}
	return { horas, rondas, por_origem };
}

/**
 * As idas à APL de um dia, contadas por quem as fez — ver `receberRonda`.
 *
 * **`null` quer dizer "não estávamos a contar assim"**, e não zero: o registo nasceu a
 * 30/10/2026, e um dia anterior continua a desenhar-se com o `pedido_fonte`, que só via as
 * rondas que publicaram. Quem desenha diz qual das duas contas está a mostrar.
 */
async function idasDoDia(env, dia, prontos = false) {
	if (!env.DADOS) return null;
	if (prontos) {
		try {
			const [h, o] = await env.DADOS.batch([
				env.DADOS.prepare(SQL_TOTAIS.horasDoDia).bind(dia),
				env.DADOS.prepare(SQL_TOTAIS.origensDoDia).bind(dia)
			]);
			return dosTotais(h.results ?? [], o.results ?? []);
		} catch {
			// sem as tabelas, lê-se como antes
		}
	}
	try {
		const { results } = await env.DADOS.prepare(
			'SELECT hora, origem, total, por_tipo FROM ronda_fonte WHERE dia = ?'
		)
			.bind(dia)
			.all();
		return results?.length ? agruparIdas(results) : null;
	} catch {
		// a tabela só existe depois da primeira ronda registada
		return null;
	}
}

/**
 * A última ida à APL, seja de que dia e de quem for: é o "agora" da consola. Com `hp`, a última
 * ida ao `hp.fpp.pt` — o "agora" do lado FPP do botão da consola (21/11/2026). Ali cada linha é
 * um envio, que junta 10 minutos de pedidos, e não uma ronda.
 *
 * @param {boolean} [hp]
 */
async function ultimaIda(env, hp = false) {
	if (hp) {
		// **Uma consulta por origem, e não um `IN` com `ORDER BY id`.** Com o `IN`, numa base sem
		// nenhuma ida ao hp.fpp.pt — todas até 23/11/2026 —, o SQLite percorria a tabela inteira de
		// trás para a frente à procura de uma, a cada carga da consola. Assim é uma linha do índice.
		try {
			const linhas = await Promise.all(
				ORIGENS_HP.map((o) =>
					env.DADOS?.prepare(
						`SELECT id, dia, hora, origem, total, falhados FROM ronda_fonte
						 WHERE origem = ? ORDER BY id DESC LIMIT 1`
					)
						.bind(o)
						.first()
				)
			);
			const [ultima] = linhas.filter(Boolean).sort((a, b) => b.id - a.id);
			if (!ultima) return null;
			const { id, ...resto } = ultima;
			return resto;
		} catch {
			return null;
		}
	}
	try {
		return (
			(await env.DADOS?.prepare(
				`SELECT dia, hora, origem, total, falhados FROM ronda_fonte
				 WHERE origem NOT IN (${ORIGENS_HP.map((o) => `'${o}'`).join(', ')})
				 ORDER BY id DESC LIMIT 1`
			).first()) ?? null
		);
	} catch {
		return null;
	}
}

/**
 * Buscar, com cache na **Cache API** e não no KV.
 *
 * A cache dos Workers é grátis e não gasta escritas; pôr isto no KV eram ~720 escritas por
 * dia só para guardar uma resposta da GitHub, contra as 1 000 que o plano dá.
 */
async function comCache(url, segundos, opcoes = {}) {
	// A chave é só o URL, sem os cabeçalhos: com o `Authorization` dentro dela, cada pedido
	// com token era uma entrada diferente e a cache nunca acertava.
	const chave = new Request(url);
	const cache = caches.default;
	const guardado = await cache.match(chave);
	if (guardado) return guardado.json();
	const r = await fetch(url, { headers: { 'User-Agent': UA, ...(opcoes.headers ?? {}) } });
	// o estado primeiro: a mensagem é cortada aos 80 caracteres ao chegar à consola, e
	// com o URL à frente era o estado que desaparecia — exactamente o que se precisa de ler
	if (!r.ok) throw new Error(`HTTP ${r.status} — ${url}`);
	const corpo = await r.text();
	await cache.put(
		chave,
		new Response(corpo, { headers: { 'Cache-Control': `max-age=${segundos}` } })
	);
	return JSON.parse(corpo);
}

/**
 * As últimas corridas das Actions.
 *
 * **Precisa de token, e isto foi medido a 09/10/2026.** O repositório é público, por isso
 * parecia não precisar — e da minha máquina não precisa mesmo. A partir do Worker a GitHub
 * responde **HTTP 403**: o limite sem autenticação é de 60 pedidos por hora e por IP, e os
 * IPs de saída da Cloudflare são partilhados por muita gente, logo o balde já vem gasto. Com
 * token são 5 000 por hora e a conta é nossa.
 *
 * Sem token isto não parte nada — diz que não conseguiu ler, e o resto da consola desenha-se.
 */
async function corridas(env) {
	try {
		const d = await comCache(
			`https://api.github.com/repos/${env.REPO}/actions/runs?per_page=12`,
			120,
			env.GITHUB_TOKEN
				? { headers: { Authorization: `Bearer ${env.GITHUB_TOKEN}` } }
				: {}
		);
		return (d.workflow_runs ?? []).map((r) => ({
			nome: r.name,
			evento: r.event,
			estado: r.conclusion ?? r.status,
			quando: r.created_at
		}));
	} catch (e) {
		return [
			{
				nome: env.GITHUB_TOKEN
					? 'não foi possível ler as corridas'
					: 'sem GITHUB_TOKEN: a GitHub responde 403 a partir do Worker',
				estado: String(e).slice(0, 80)
			}
		];
	}
}

/** O diário de rondas, lido do repositório público. Diz o volume que cada ronda produziu. */
async function rondas(env) {
	try {
		const r = await fetch(
			`https://raw.githubusercontent.com/${env.REPO}/main/data-samples/rondas/aplisboa.jsonl`,
			{ headers: { 'User-Agent': UA }, cf: { cacheTtl: 300 } }
		);
		if (!r.ok) return [];
		return (await r.text())
			.trim()
			.split('\n')
			.slice(-6)
			.map((l) => JSON.parse(l));
	} catch {
		return [];
	}
}

/**
 * O total de aparelhos desde que há contador, e quantos deles eram novos.
 *
 * **Isto é a soma de aparelhos distintos *por dia*, e não aparelhos distintos desde sempre.**
 * A diferença importa e não é afinação: quem abre a app em cinco dias conta cinco. Saber que
 * é a mesma pessoa exigiria um identificador que **não existe de propósito** — ver
 * `web/src/lib/presenca.ts`. O número de "quantas pessoas diferentes já usaram isto" não é
 * calculável com este desenho, e a escolha de não o poder calcular foi deliberada.
 *
 * O `novos` é o mais próximo que há de uma resposta a essa pergunta: cada aparelho só conta
 * como novo na primeiríssima vez que abre a app, porque guarda um sinalizador.
 */
async function desdeSempre(env) {
	if (!env.DADOS) return null;
	try {
		const r = await env.DADOS.prepare(
			'SELECT SUM(total) AS entradas, SUM(novos) AS novos, COUNT(*) AS dias FROM aparelho'
		).first();
		return r?.dias ? { entradas: r.entradas ?? 0, novos: r.novos ?? 0, dias: r.dias } : null;
	} catch {
		return null;
	}
}

/**
 * Os pedidos à fonte por dia, para se poder comparar dias no mesmo sítio.
 *
 * O gráfico das 24 horas responde a "como foi este dia"; faltava "e comparado com os
 * outros?". São os mesmos dados agregados de outra maneira, logo não custa um pedido a mais
 * a ninguém.
 *
 * **Um dia sem linhas não é um dia com zero pedidos.** Pode ser um dia anterior a este
 * contador — ele nasceu a 08/10/2026 — e desenhar isso como zero dizia "não pedimos nada"
 * quando a verdade é "não estávamos a contar". Devolve-se só o que existe, e quem desenha
 * distingue.
 */
async function pedidosPorDia(env, dias, prontos = false) {
	if (!env.DADOS) return {};
	const marcas = dias.map(() => '?').join(',');
	/** @type {Record<string, Record<string, number>>} */
	const saida = {};
	// **Duas consultas independentes**, cada uma com a sua rede: a primeira versão tinha a nova
	// dentro do `try` da antiga, e numa base sem `pedido_fonte` — a local, no ensaio de
	// 30/10/2026 — a falha da antiga levava a nova com ela e o gráfico dos dias saía vazio.
	try {
		const { results } = await env.DADOS.prepare(
			`SELECT dia, tipo, SUM(n) AS n FROM pedido_fonte WHERE dia IN (${marcas}) GROUP BY dia, tipo`
		)
			.bind(...dias)
			.all();
		for (const r of results ?? []) (saida[r.dia] ??= {})[r.tipo] = r.n;
	} catch {
		// sem a conta antiga, fica só a nova
	}
	// **Onde há registo de rondas, é ele que vale** — conta também as que não publicaram.
	// Um dia inteiro de uma conta ou da outra, e nunca as duas somadas: seria contar duas
	// vezes cada ronda que publicou.
	try {
		const { results } = await env.DADOS.prepare(
			prontos
				? SQL_TOTAIS.porDia(marcas)
				: `SELECT r.dia AS dia, j.key AS tipo, SUM(j.value) AS n
			 FROM ronda_fonte r, json_each(r.por_tipo) j
			 WHERE r.dia IN (${marcas}) GROUP BY r.dia, j.key`
		)
			.bind(...dias)
			.all();
		/** @type {Record<string, Record<string, number>>} */
		const porRondas = {};
		for (const r of results ?? []) (porRondas[r.dia] ??= {})[r.tipo] = r.n;
		Object.assign(saida, porRondas);
	} catch {
		// sem a tabela ainda, fica a conta antiga
	}
	return saida;
}

/**
 * As entradas por hora, separando quem é novo de quem volta.
 *
 * Pedido pelo dono a 09/10/2026. É a mesma escrita da tabela `aparelho`, com a hora — ver
 * `dados/esquema.sql`. A soma das horas de um dia é, por construção, o total desse dia.
 *
 * **Só há dados a partir de 09/10/2026 às 19:15**, que é quando a tabela nasceu. Um dia
 * anterior devolve vazio, e quem desenha tem de dizer "não estávamos a contar" em vez de
 * desenhar zeros.
 */
async function entradasPorHora(env, dias) {
	if (!env.DADOS) return {};
	try {
		const { results } = await env.DADOS.prepare(
			`SELECT dia, hora, novos, volta FROM entrada_hora
			 WHERE dia IN (${dias.map(() => '?').join(',')})`
		)
			.bind(...dias)
			.all();
		const saida = {};
		for (const r of results ?? []) (saida[r.dia] ??= {})[r.hora] = { novos: r.novos, volta: r.volta };
		return saida;
	} catch {
		return {};
	}
}

/**
 * As entradas: o que o contador do site escreveu. Só leitura.
 *
 * **Duas consultas, e isto não é afinação: é o que mantém a página de pé.** No KV a primeira
 * versão pedia as 11 chaves de cada um dos 7 dias — 77 leituras — e a Cloudflare respondeu
 * `Error 1102, Worker exceeded resource limits`: o plano gratuito corta aos **50 sub-pedidos**
 * por invocação, e cada leitura do KV contava um. Depois baixou-se para 30, que cabia mas era
 * frágil. Em SQL são duas idas, independentemente de quantos dias se peçam.
 */
async function entradas(env, dias, diaDetalhado) {
	if (!env.DADOS) return {};
	const saida = {};
	try {
		const marcas = dias.map(() => '?').join(',');
		const [visitas, aparelhos] = await env.DADOS.batch([
			env.DADOS.prepare(
				`SELECT dia, ecra, n FROM visita WHERE dia IN (${marcas})`
			).bind(...dias),
			env.DADOS.prepare(
				`SELECT dia, total, novos FROM aparelho WHERE dia IN (${marcas})`
			).bind(...dias)
		]);

		for (const r of aparelhos.results ?? []) {
			if (!r.total) continue;
			(saida[r.dia] ??= {}).aparelhos = r.total;
			saida[r.dia].novos = r.novos;
		}
		for (const r of visitas.results ?? []) {
			if (!r.n) continue;
			// `aberturas` é amostrado 1 em 10: guarda-se a amostra, mostra-se a estimativa.
			if (r.ecra === 'aberturas') (saida[r.dia] ??= {}).aberturas = r.n * 10;
			// o detalhe por ecrã só do dia que se está a ver: sete dias de ecrãs numa só
			// tabela seria ruído, e é o dia aberto que se está a ler
			else if (r.dia === diaDetalhado) (saida[r.dia] ??= {})[r.ecra] = r.n;
		}
	} catch {
		return saida;
	}
	return saida;
}

export default {
	async scheduled(_evento, env, ctx) {
		ctx.waitUntil(observar(env));
	},

	/**
	 * `GET /` → o relatório de hoje. `GET /?dia=2026-10-11` → o de outro dia.
	 * `GET /observar` → força uma leitura agora, para se poder verificar sem esperar o cron.
	 * Este e o `/verificar-aviso` **fazem** coisas, e por isso pedem a ligação de serviço ou a
	 * chave: ver `podeAgir`.
	 *
	 * A leitura continua sem chave: o que devolve são resultados de jogos, que são públicos, e os nossos
	 * próprios tempos de publicação. Não há aqui nada de ninguém.
	 */
	async fetch(pedido, env) {
		const url = new URL(pedido.url);
		if (url.pathname === '/ronda') return receberRonda(pedido, env);
		if ((url.pathname === '/observar' || url.pathname === '/verificar-aviso') &&
			!(await podeAgir(pedido, env))) {
			return new Response('chave errada', { status: 401, headers: { 'Cache-Control': 'no-store' } });
		}
		if (url.pathname === '/observar') {
			return Response.json(await observar(env));
		}
		// o teste do aviso, à mão: ver `verificarAviso`
		if (url.pathname === '/verificar-aviso') {
			return Response.json(await verificarAviso(env), {
				headers: { 'Cache-Control': 'no-store' }
			});
		}
		const dia = url.searchParams.get('dia') ?? emLisboa().dia;

		// **Só `/api`, desde 09/10/2026: a página saiu daqui.** Vive agora no site, em
		// `hoquei.pages.dev/consola`, porque o endereço deste Worker carregava o `torneiopa` de
		// uma aplicação anterior do dono (até janeiro de 2027; agora é `ok4sticks`) e a Cloudflare dá um subdomínio `workers.dev` por
		// conta. O que fica aqui é tudo o que é medição; o que foi para lá é só desenho.
		//
		// Devolve a consola inteira numa resposta, e não só o relatório. A alternativa era a
		// Function do site ir ela própria à base de dados e à GitHub — e aí passavam a existir
		// dois sítios a saber como se lêem as medições, mais um segredo da GitHub no projecto
		// de Pages. Assim há um dono só.
		// **A janela de sete dias acaba sempre em hoje, e não no dia que se está a ver.**
		// Era relativa ao dia escolhido, e o dono apanhou a consequência: ao clicar num dia
		// passado, esse dia ia para a extremidade direita e deixava de haver maneira de voltar
		// ao mais recente — o gráfico empurrava-se a si próprio para trás a cada clique.
		const base = Date.parse(`${emLisboa().dia}T12:00:00Z`);
		const dias = Array.from({ length: 7 }, (_, i) =>
			new Date(base - (6 - i) * 86400000).toISOString().slice(0, 10)
		);

		let estado = null;
		let actualizado = null;
		try {
			const linha = await env.DADOS?.prepare(
				'SELECT json, actualizado FROM estado WHERE id = 1'
			).first();
			estado = linha?.json ? JSON.parse(linha.json) : null;
			// o pulso: de quando é a última leitura. Sem isto a consola não sabe dizer se o
			// que mostra é de agora ou de ontem — ver `minutosDesdeOPulso` no desenho
			actualizado = linha?.actualizado ?? null;
		} catch {
			estado = null;
		}

		const prontos = await totaisProntos(env);
		const [rel, runs, diario, ent, horasPublicadas, porDia, sempre, entradasHora, idas, ultima, ultimaHp] =
			await Promise.all([
				relatorio(env, dia),
				corridas(env),
				rondas(env),
				entradas(env, dias, dia),
				horasDoDia(env, dia),
				pedidosPorDia(env, dias, prontos),
				desdeSempre(env),
				entradasPorHora(env, dias),
				idasDoDia(env, dia, prontos),
				ultimaIda(env),
				ultimaIda(env, true)
			]);
		// o gráfico das idas usa o registo de rondas quando o dia o tem, e diz qual usou
		const horas = idas?.horas ?? horasPublicadas;
		const contagem = idas ? 'rondas' : 'publicado';

		return Response.json(
			{
				dia, dias, estado, actualizado, rel, runs, diario, ent, horas, porDia, sempre,
				entradasHora, contagem, idas: idas && { rondas: idas.rondas, por_origem: idas.por_origem },
				ultima,
				ultima_hp: ultimaHp
			},
			{
				headers: {
					'Cache-Control': 'no-store',
					// a consola é servida de outra origem — o site —, e é só leitura
					'Access-Control-Allow-Origin': 'https://hoquei.pages.dev'
				}
			}
		);
	}
};
