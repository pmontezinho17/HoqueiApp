/**
 * O tempo de cada acontecimento do jogo, escrito como a APL o escreve na ficha.
 *
 * Até 07/11/2026 mostrávamos o minuto corrido do jogo (`minuto`, que o raspador calcula):
 * na 2ª parte de um Sub-13 os eventos iam de 18' a 36'. O dono pediu o contrário — *"seguir
 * o que a APL já faz nas fichas de jogo"*: o relógio de cada parte, **decrescente**, que
 * começa nos 18:00 de uma parte de 18 minutos e acaba nos 0:00. É o relógio que está no
 * pavilhão e o que a mesa escreve, e por isso o que quem esteve no jogo reconhece.
 *
 * O `minuto` continua no contrato `/v1`: há telemóveis com builds antigos que o lêem.
 */
import type { EventoJogo } from './tipos';

export interface TempoDoEvento {
	/** o relógio da parte, tal como a fonte o dá: "17:49", "0:03" */
	relogio: string;
	/** a parte, curta: "1ª", "2ª", ou "1ª prol." no prolongamento */
	parte: string;
}

const RELOGIO = /^(\d{1,2}):(\d{2})$/;

function segundos(relogio: string | null): number | null {
	const m = relogio ? RELOGIO.exec(relogio.trim()) : null;
	return m ? Number(m[1]) * 60 + Number(m[2]) : null;
}

/**
 * O prolongamento recomeça a contagem: a fonte escreve "Início da 1ª parte do tempo extra"
 * com `parte: 1`, e sem isto a marca dizia "1ª parte" duas vezes no mesmo jogo.
 */
const eProlongamento = (e: EventoJogo) => /tempo extra|prolongamento/i.test(e.texto);

/** As marcas que abrem e fecham partes não têm tempo próprio que interesse mostrar. */
const ESTRUTURA = new Set(['inicio_parte', 'fim_parte', 'fim_jogo', 'por_iniciar']);

/**
 * O tempo a mostrar em cada evento, por `ordem`. Um evento sem tempo não está no mapa.
 *
 * Ficam de fora:
 * - o desempate por penáltis, que a fonte marca `PTY` — já não há relógio;
 * - o relógio **maior do que a parte**, que é um erro da mesa. Medido a 07/11/2026 nas 548
 *   fichas publicadas: 16 de 13 802 eventos, em 14 jogos, quase todos descontos de tempo com
 *   minutos redondos ("34:00" numa parte de 18 minutos). O minuto corrido escondia-os como
 *   0'; mostrados à letra eram um número impossível.
 */
export function temposDaCronologia(eventos: EventoJogo[]): Map<number, TempoDoEvento> {
	const tempos = new Map<number, TempoDoEvento>();
	let duracao: number | null = null;
	let prolongamento = false;
	for (const e of eventos) {
		const s = segundos(e.relogio);
		if (e.tipo === 'inicio_parte') {
			duracao = s;
			prolongamento = eProlongamento(e);
			continue;
		}
		if (ESTRUTURA.has(e.tipo) || s === null) continue;
		if (duracao !== null && s > duracao) continue;
		tempos.set(e.ordem, {
			relogio: e.relogio!.trim(),
			parte: e.parte ? `${e.parte}ª${prolongamento ? ' prol.' : ''}` : ''
		});
	}
	return tempos;
}

/** O nome da parte na marca que a abre: "2ª parte", "1ª parte do prolongamento". */
export function nomeDaParte(e: EventoJogo): string {
	return `${e.parte ?? 1}ª parte${eProlongamento(e) ? ' do prolongamento' : ''}`;
}

/** Uma linha da cronologia, já na ordem em que se mostra. */
export type LinhaDoTempo =
	| { tipo: 'parte'; ordem: number; nome: string }
	| { tipo: 'pausa'; ordem: number; nome: string; placar: [number, number] }
	| { tipo: 'fim'; ordem: number; placar: [number, number] | null }
	| { tipo: 'evento'; ordem: number; evento: EventoJogo };

/**
 * A cronologia na ordem em que se mostra: do mais recente para o mais antigo, **com o nome de
 * cada parte por cima dos acontecimentos dela**.
 *
 * Até 29/11/2026 a ordem era só a da fonte ao contrário, e a marca "2ª parte" — que na fonte
 * abre a parte — ficava **por baixo** dos golos da 2ª parte e por cima dos da 1ª. Quem lia de
 * cima para baixo um jogo acabado atribuía os golos à parte errada: no `match/10024` os três
 * golos da 1ª parte apareciam debaixo de "2ª PARTE 2–1", e debaixo de "1ª PARTE" não havia
 * nada. A ideia era a do `HT 2-0` do Sofascore, e o que a estragou foi o nome: ali a fronteira
 * nomeia um **momento**, aqui nomeava uma parte, e a parte nomeada estava do outro lado.
 * Apontado pela auditoria externa de 29/11 (F5 e U6 em `docs/03-backlog.md`).
 *
 * Agora cada parte é um bloco: o nome por cima, os acontecimentos por baixo, e entre dois
 * blocos o momento em que um acabou e o resultado nesse instante — "Fim da 1ª parte · 2–1".
 * As marcas de abrir parte deixam de se mostrar, porque o nome do bloco já diz o mesmo.
 */
export function linhaDoTempo(eventos: EventoJogo[]): LinhaDoTempo[] {
	type Bloco = { abre: EventoJogo | null; dentro: EventoJogo[]; fecha: EventoJogo | null; placar: [number, number] };
	const blocos: Bloco[] = [];
	let actual: Bloco = { abre: null, dentro: [], fecha: null, placar: [0, 0] };
	let placar: [number, number] = [0, 0];
	let houveGolos = false;

	for (const e of eventos) {
		if (e.tipo === 'inicio_parte') {
			if (actual.abre || actual.dentro.length || actual.fecha) blocos.push(actual);
			actual = { abre: e, dentro: [], fecha: null, placar };
			continue;
		}
		if (e.tipo === 'fim_parte' || e.tipo === 'fim_jogo') {
			// o fim do jogo ganha ao fim da última parte, se a fonte der os dois
			if (!actual.fecha || e.tipo === 'fim_jogo') actual.fecha = e;
			actual.placar = placar;
			continue;
		}
		if (ESTRUTURA.has(e.tipo)) continue;
		if (e.tipo === 'golo' && e.golos_casa !== null && e.golos_fora !== null) {
			placar = [e.golos_casa, e.golos_fora];
			houveGolos = true;
		}
		actual.dentro.push(e);
		actual.placar = placar;
	}
	if (actual.abre || actual.dentro.length || actual.fecha) blocos.push(actual);

	const linhas: LinhaDoTempo[] = [];
	for (const b of [...blocos].reverse()) {
		if (b.fecha?.tipo === 'fim_jogo') {
			// sem nenhum golo com resultado na cronologia não se inventa um 0–0
			linhas.push({ tipo: 'fim', ordem: b.fecha.ordem, placar: houveGolos ? b.placar : null });
		} else if (b.fecha && b.abre) {
			linhas.push({ tipo: 'pausa', ordem: b.fecha.ordem, nome: `Fim da ${nomeDaParte(b.abre)}`, placar: b.placar });
		}
		if (b.abre) linhas.push({ tipo: 'parte', ordem: b.abre.ordem, nome: nomeDaParte(b.abre) });
		for (const e of [...b.dentro].reverse()) linhas.push({ tipo: 'evento', ordem: e.ordem, evento: e });
	}
	return linhas;
}
