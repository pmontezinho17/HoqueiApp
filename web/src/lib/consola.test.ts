import { describe, expect, it } from 'vitest';
import { pagina } from './consola';

/**
 * A consola **desenha-se** — e isso não é óbvio só porque compila.
 *
 * Três vezes num dia a página partiu-se por razões que o `svelte-check` deixou passar e que
 * só apareciam ao abrir o browser:
 *
 * 1. **backticks dentro do template literal.** Um ``à volta de uma palavra`` num comentário
 *    de CSS fecha a string. Aconteceu três vezes, em três comentários diferentes;
 * 2. **uma variável usada antes de ser declarada** — um `const` não é içado, e o erro só
 *    nasce quando a função corre;
 * 3. **uma função que não existia** (`emLisboaCurto`), apanhada pelo tipo mas só porque
 *    calhou.
 *
 * Isto rende a página com dados mínimos e verifica que sai HTML inteiro. Não testa o
 * desenho; testa que há desenho.
 */
/**
 * **As datas são de hoje e não escritas à mão.** Estavam fixas em 2026-10-09 e o teste
 * passou nesse dia e falhou no seguinte: a página desenha links diferentes para "hoje" e para
 * um dia passado, e o fixture envelheceu de um dia para o outro. Um teste que depende da data
 * em que foi escrito mede o calendário, não o código.
 */
const hoje = new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Lisbon' });
const seteDias = Array.from({ length: 7 }, (_, i) =>
	new Date(Date.parse(`${hoje}T12:00:00Z`) - (6 - i) * 86400000).toISOString().slice(0, 10)
);

const minimo = {
	dia: hoje,
	dias: seteDias,
	estado: null,
	rel: {
		cadencia_s: { mediana: null, minimo: null, maximo: null },
		buracos_acima_de_3min: [],
		resultados: [],
		erros: [],
		publicacoes: 0,
		eventos: 0
	},
	runs: [],
	diario: [],
	ent: {},
	horas: {},
	porDia: {},
	sempre: null,
	entradasHora: {}
};

describe('a consola desenha-se', () => {
	for (const vista of ['utilizadores', 'sistema'] as const) {
		it(`a vista ${vista} sai como HTML inteiro`, () => {
			const html = pagina({ ...minimo, vista, chave: 'abc' });
			expect(html.startsWith('<!doctype html>')).toBe(true);
			expect(html.trimEnd().endsWith('</html>')).toBe(true);
			// se um backtick fechar o template a meio, o fim da página desaparece
			expect(html).toContain('</body>');
			expect(html).toContain('Consola OK4Sticks');
		});
	}

	it('não se recarrega sozinha: cada carga lê o D1 (22/11/2026)', () => {
		for (const vista of ['sistema', 'utilizadores'] as const)
			expect(pagina({ ...minimo, vista })).not.toMatch(/http-equiv="refresh"/);
	});

	it('a vista escolhida é a que desenha, e a outra não', () => {
		expect(pagina({ ...minimo, vista: 'sistema' })).toContain('pedidos à APL por hora');
		expect(pagina({ ...minimo, vista: 'utilizadores' })).not.toContain('pedidos à APL por hora');
		expect(pagina({ ...minimo, vista: 'utilizadores' })).toContain('entradas por hora');
	});

	/** Foi este o defeito que o dono apanhou: os links de um gráfico não levavam a vista. */
	it('todos os links internos levam a vista e a chave consigo', () => {
		const html = pagina({ ...minimo, vista: 'sistema', chave: 'abc' });
		const hrefs = [...html.matchAll(/href="(\?[^"]*)"/g)].map((m) => m[1]);
		expect(hrefs.length).toBeGreaterThan(5);

		// a chave viaja em todos, sem excepção
		for (const h of hrefs) expect(h).toContain('chave=abc');

		// e a vista também, excepto no único link cuja função é trocá-la
		const semVista = hrefs.filter((h) => !h.includes('vista=sistema'));
		expect(semVista).toHaveLength(1);
	});

	it('sem dados nenhuns não rebenta, e di-lo em vez de desenhar zeros', () => {
		const html = pagina({ ...minimo, vista: 'utilizadores' });
		expect(html).toContain('Não há horas registadas neste dia');
	});
});

describe('o número por cima de cada barra', () => {
	/**
	 * Pedido pelo dono a 10/10/2026, e para **todos** os gráficos: *"por cima de cada barra
	 * que tenhas valores, o número total de eventos/chamadas"*. Lia os totais pelo tamanho
	 * relativo das barras e pela legenda, que dá o total do dia e não o da hora.
	 */
	const comHoras = {
		...minimo,
		horas: { 11: { calendario: 37, clasificacion: 38, ficha: 301, competiciones: 3 } },
		entradasHora: { [hoje]: { 15: { novos: 2, volta: 7 } } },
		porDia: { [hoje]: { calendario: 185, ficha: 2954 } }
	};

	it('os pedidos por hora escrevem o total da hora', () => {
		const html = pagina({ ...comHoras, vista: 'sistema' });
		expect(html).toContain('>379</b>');          // 37 + 38 + 301 + 3
	});

	it('as entradas por hora também', () => {
		const html = pagina({ ...comHoras, vista: 'utilizadores' });
		expect(html).toContain('>9</b>');            // 2 novos + 7 de volta
	});

	it('e os pedidos por dia, que o tinham por baixo da barra', () => {
		const html = pagina({ ...comHoras, vista: 'sistema' });
		expect(html).toContain('>3139</b>');         // 185 + 2954
	});

	it('uma hora sem nada não leva um zero escrito', () => {
		/** Vinte e quatro zeros nas horas da madrugada competem com os números que interessam. */
		const html = pagina({ ...comHoras, vista: 'sistema' });
		expect(html).not.toContain('class="v" style="bottom:min(calc(0%');
		expect(html).not.toMatch(/>0<\/b>/);
	});

	it('o número nunca sobe acima do cimo do gráfico', () => {
		/**
		 * Posicionado em absoluto, uma barra que chegue ao tecto punha o número por cima do
		 * título do cartão. O `min()` é a rede, e é a razão de ele existir.
		 */
		const html = pagina({ ...comHoras, vista: 'sistema' });
		for (const m of html.matchAll(/class="v" style="bottom:([^"]+)"/g))
			expect(m[1], m[0]).toContain('100% - 1em');
	});
});

/**
 * O pulso: a consola tem de saber dizer que **não** sabe.
 *
 * A 09/10/2026 os `cron` do observador deixaram de disparar e esta página mostrou "tudo em
 * ordem" a noite toda, com a última leitura de catorze horas antes. O farol estava verde
 * porque o último estado conhecido era verde, e ninguém perguntava de quando era.
 */
describe('a agenda da fonte, desde 17/12/2026', () => {
	/** 1 pedido à noite e um no início de cada bloco de jogos: decide que calendários se lêem. */
	it('num dia com agenda, ela entra na legenda com o seu total e a sua cor', () => {
		const html = pagina({
			...minimo, vista: 'sistema',
			horas: { 19: { agenda: 1, ficha: 40 }, 23: { agenda: 1, calendario: 2 } }
		});
		expect(html).toContain('agenda da fonte');
		expect(html).toContain('--t-agenda:#ee7fac');
		expect(html).toContain('--t-agenda:#e24d8b');
		expect(html).toContain('>41</b>');           // a hora das 19: 1 + 40
	});

	it('num dia antes dela, a legenda não a menciona', () => {
		const html = pagina({ ...minimo, vista: 'sistema', horas: { 11: { ficha: 3 } } });
		expect(html).not.toContain('agenda da fonte');
	});
});

describe('o pulso do observador', () => {
	const comPulso = (minutosAtras: number | null) => {
		const d = new Date(Date.now() - (minutosAtras ?? 0) * 60000);
		const lisboa = d.toLocaleString('sv-SE', { timeZone: 'Europe/Lisbon' });
		return pagina({
			...minimo,
			actualizado: minutosAtras === null ? null : lisboa,
			estado: { saude: { estado: 'verde', jogos_hoje: 2, a_decorrer: 0 } }
		});
	};

	it('uma leitura recente mostra o estado e a idade dela', () => {
		const html = comPulso(2);
		expect(html).toContain('tudo em ordem');
		expect(html).toContain('lido há 2 min');
	});

	/**
	 * Estes dois só valem **dentro das horas de leitura**. De madrugada o observador está
	 * calado por desenho, e um alarme que toca todas as noites é um alarme que se aprende a
	 * ignorar — por isso o teste salta-se quando corre fora de horas, em vez de afirmar o
	 * contrário do que o código faz.
	 */
	const emHorasDeLeitura =
		Number(new Date().toLocaleString('sv-SE', { timeZone: 'Europe/Lisbon' }).slice(11, 13)) >= 7;

	it.runIf(emHorasDeLeitura)('uma leitura velha deixa de ser "tudo em ordem"', () => {
		const html = comPulso(840); // as catorze horas da noite de 09/10
		expect(html).not.toContain('tudo em ordem');
		expect(html).toContain('o observador está calado');
		expect(html).toContain('última leitura há 840 min');
	});

	it.runIf(emHorasDeLeitura)('nunca ter lido também é estar calado, e não estar bem', () => {
		const html = comPulso(null);
		expect(html).not.toContain('tudo em ordem');
		expect(html).toContain('nunca leu');
	});

	it.runIf(!emHorasDeLeitura)('de madrugada o silêncio não é alarme', () => {
		const html = comPulso(840);
		expect(html).toContain('fora das horas de leitura');
		expect(html).not.toContain('o observador está calado');
	});
});

/**
 * As idas à APL e as actualizações, separadas — pedido do dono a 30/10/2026 (B9.31). A ronda
 * das 00:30 desse dia pediu 39 páginas, não publicou, e a consola deu zero.
 */
describe('as idas à APL e as actualizações, em dois gráficos', () => {
	const madrugada = {
		...minimo,
		vista: 'sistema' as const,
		contagem: 'rondas' as const,
		horas: { 2: { calendario: 37, competiciones: 2 } },
		idas: { rondas: 1, por_origem: { producao: { rondas: 1, pedidos: 39 } } },
		ultima: { dia: hoje, hora: '02:44:51', origem: 'producao', total: 39, falhados: 0 }
	};

	it('a ronda que não publicou aparece nas idas, e as actualizações ficam a zero', () => {
		const html = pagina(madrugada);
		expect(html).toContain('<b>39</b> no total');
		expect(html).toContain('Todas as idas à APL');
		expect(html).toContain('Os dados da app não mudaram neste dia.');
		expect(html).toContain('1 ronda de produção, e os dados da app mudaram 0 vezes.');
	});

	it('o "agora" é a última ida, com a hora e quem a fez, e não a última que publicou', () => {
		const html = pagina({ ...madrugada, estado: { pedidos_fonte: 40 } });
		expect(html).toContain('na última ronda, às 02:44 · rondas de dados');
		expect(html).not.toContain('na última ronda que publicou');
	});

	it('um dia anterior ao registo diz que só via as rondas que publicavam', () => {
		const html = pagina({ ...minimo, vista: 'sistema', horas: { 2: { calendario: 37 } } });
		expect(html).toContain('Só as rondas que publicaram');
		expect(html).toContain('Sem registo de rondas neste dia');
	});

	it('as actualizações contam-se por hora', () => {
		const html = pagina({
			...madrugada,
			rel: { ...minimo.rel, publicacoes: 3, publicacoes_hora: { 21: 3 } }
		});
		expect(html).toContain('21h: 3 actualizações');
		expect(html).toContain('<b>3</b> vezes que os dados da app mudaram.');
	});
});

/** O hp.fpp.pt, que é outro servidor (21/11/2026): um botão APL | FPP na barra de cima, e nunca somado à APL. */
describe('os pedidos ao hp.fpp.pt', () => {
	const comHp = {
		...minimo,
		vista: 'sistema' as const,
		chave: 'abc',
		horas: { 18: { ficha: 4, jogos_do_dia: 120, timeline: 300, pagina_jogo: 8 } },
		contagem: 'rondas' as const,
		idas: {
			rondas: 8,
			por_origem: {
				testes_fpp: { rondas: 2, pedidos: 4 },
				testes_hp: { rondas: 6, pedidos: 428 }
			}
		}
	};

	it('o botão APL | FPP está nos filtros, com a APL à vista, e não entram nos pedidos à APL', () => {
		const html = pagina(comHp);
		const filtros = html.slice(html.indexOf('<nav class="filtros">'), html.indexOf('</nav>'));
		expect(filtros).toContain('id="servidor"');
		expect(html).toContain('data-servidor="apl" aria-pressed="true"');
		expect(html).toContain('data-servidor="fpp" aria-pressed="false"');
		// o painel da FPP nasce escondido, e é ele que tem os pedidos ao hp.fpp.pt
		const fpp = html.slice(html.indexOf('<div data-painel="fpp" hidden>'));
		expect(fpp).toContain('<b>428</b> no total');
		expect(fpp).toContain('18h: 428 pedidos');
		expect(html).toContain('quem foi ao hp.fpp.pt hoje');
		expect(html).toContain('ao vivo do site de testes · FPP');
		// o total das idas à APL continua a ser só a ficha
		expect(html).toContain('<b>4</b> no total');
		expect(html).not.toContain('<b>432</b>');
	});

	it('num dia sem nenhum, o botão fica e o lado da FPP diz que não houve', () => {
		const html = pagina({ ...comHp, horas: { 18: { ficha: 4 } }, idas: undefined });
		expect(html).toContain('id="servidor"');
		expect(html).toContain('Nenhum pedido ao hp.fpp.pt neste dia.');
		expect(html).toContain('ninguém foi ao hp.fpp.pt hoje');
	});

	it('o botão troca também os painéis e os dias anteriores, e não o que é da app', () => {
		const html = pagina({
			...comHp,
			dias: ['2026-11-20', '2026-11-21'],
			dia: '2026-11-21',
			porDia: { '2026-11-20': { ficha: 9 }, '2026-11-21': { ficha: 4, timeline: 300 } },
			ultima_hp: { dia: '2026-11-21', hora: '18:40:00', origem: 'testes_hp', total: 214, falhados: 0 }
		});
		// cada painel de pedidos tem o seu par, escondido, no lugar seguinte da grelha
		expect(html).toMatch(/data-painel="apl">\s*<span class="etiqueta">pedidos à APL, agora/);
		expect(html).toMatch(/data-painel="fpp" hidden>\s*<span class="etiqueta">pedidos ao hp\.fpp\.pt, agora<\/span>\s*<strong class="">214<\/strong>/);
		expect(html).toContain('às 18:40 · ao vivo do site de testes · FPP');
		expect(html).toMatch(/data-painel="fpp" hidden>\s*<span class="etiqueta">pedidos ao hp\.fpp\.pt<\/span>\s*<strong class="">428<\/strong>/);
		// os dias anteriores: do lado FPP, o dia 20 é anterior ao contador do hp.fpp.pt
		const dias = html.slice(html.indexOf('<div class="comEixo" data-painel="fpp" hidden>'));
		expect(dias).toContain('timeline de um jogo: 300');
		expect(dias.slice(0, dias.indexOf('</section>'))).not.toContain('ficha de um jogo: 9');
		// a cadência e as publicações são da app, e não têm par
		expect(html).not.toMatch(/data-painel="[a-z]+"( hidden)?>\s*<span class="etiqueta">cadência/);
	});

	it('na vista de utilizadores não há botão', () => {
		expect(pagina({ ...comHp, vista: 'utilizadores' })).not.toContain('id="servidor"');
	});
});

describe('as tabelas da APL sem equipas que já jogaram', () => {
	const caso = [{ id: 475, nome: 'CAMP. REG. SUB-17 - 2ª FASE - SERIE H', faltam: ['SC TOMAR'] }];

	it('o caso do SC TOMAR de 01/12 a 08/12/2026 aparece na consola', () => {
		const html = pagina({ ...minimo, estado: { saude: { estado: 'verde', jogos_hoje: 2, a_decorrer: 0 }, tabelas_incompletas: caso } });
		expect(html).toContain('Uma tabela da fonte');
		expect(html).toContain('SERIE H: falta SC TOMAR');
	});

	it('não muda o farol: a cadeia está bem, a fonte é que não', () => {
		// uma leitura de há dois minutos, senão o farol diz "calado" e não se mede nada
		const actualizado = new Date(Date.now() - 2 * 60000).toLocaleString('sv-SE', { timeZone: 'Europe/Lisbon' });
		const html = pagina({ ...minimo, actualizado, estado: { saude: { estado: 'verde', jogos_hoje: 2, a_decorrer: 0 }, tabelas_incompletas: caso } });
		expect(html).toContain('sem equipas que já jogaram');
		expect(html).toContain('tudo em ordem');
	});

	it('sem falta, e com um observador de antes deste campo, não diz nada', () => {
		for (const tabelas_incompletas of [[], null, undefined]) {
			const html = pagina({ ...minimo, estado: { saude: { estado: 'verde', jogos_hoje: 2, a_decorrer: 0 }, tabelas_incompletas } });
			expect(html).not.toContain('sem equipas que já jogaram');
		}
	});
});
