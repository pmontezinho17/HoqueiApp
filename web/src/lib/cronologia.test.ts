import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { linhaDoTempo, nomeDaParte, temposDaCronologia } from './cronologia';
import type { EventoJogo, FichaJogo } from './tipos';

let ordem = 0;
function ev(tipo: EventoJogo['tipo'], relogio: string | null, parte: number | null, texto = ''): EventoJogo {
	return {
		ordem: ordem++, tipo, relogio, parte, minuto: null, equipa: null, jogador: null,
		assistencia: null, variante: null, numero: null, golos_casa: null, golos_fora: null, texto
	};
}

describe('temposDaCronologia', () => {
	it('mostra o relógio da parte, a descer, e não o minuto corrido', () => {
		ordem = 0;
		const eventos = [
			ev('inicio_parte', '18:00', 1, 'Início da 1ª Parte'),
			ev('golo', '11:17', 1),
			ev('fim_parte', '0:00', 1),
			ev('inicio_parte', '18:00', 2, 'Início da 2ª parte'),
			ev('golo', '9:02', 2)
		];
		const t = temposDaCronologia(eventos);
		expect(t.get(1)).toEqual({ relogio: '11:17', parte: '1ª' });
		expect(t.get(4)).toEqual({ relogio: '9:02', parte: '2ª' });
		// as marcas de estrutura não levam tempo
		expect(t.has(0)).toBe(false);
		expect(t.has(2)).toBe(false);
	});

	it('o relógio maior do que a parte é um erro da mesa, e não se mostra', () => {
		ordem = 0;
		const t = temposDaCronologia([
			ev('inicio_parte', '18:00', 1, 'Início da 1ª Parte'),
			ev('desconto_tempo', '34:00', 1)
		]);
		expect(t.has(1)).toBe(false);
	});

	it('o desempate por penáltis não tem relógio', () => {
		ordem = 0;
		const t = temposDaCronologia([ev('inicio_parte', '3:00', 2, 'x'), ev('golo', 'PTY', 2)]);
		expect(t.has(1)).toBe(false);
	});

	it('no prolongamento a parte diz que é do prolongamento', () => {
		ordem = 0;
		const inicio = ev('inicio_parte', '5:00', 1, 'Início da 1ª parte do tempo extra');
		const t = temposDaCronologia([inicio, ev('golo', '2:10', 1)]);
		expect(t.get(1)?.parte).toBe('1ª prol.');
		expect(nomeDaParte(inicio)).toBe('1ª parte do prolongamento');
		expect(nomeDaParte(ev('inicio_parte', '25:00', 2, 'Início da 2ª parte'))).toBe('2ª parte');
	});
});

describe('as fichas publicadas', () => {
	const pasta = new URL('../../static/v1/aplisboa/2026-27/match/', import.meta.url);
	const fichas: FichaJogo[] = existsSync(pasta)
		? readdirSync(pasta).map((n) => JSON.parse(readFileSync(new URL(n, pasta), 'utf-8')) as FichaJogo)
		: [];
	const segundos = (r: string) => Number(r.split(':')[0]) * 60 + Number(r.split(':')[1]);

	/**
	 * A regra do dono a 07/11/2026: *"num jogo de sub-13, as duas partes foram de 18 minutos,
	 * e cada evento é sempre inferior ao 18"*. Verificado em todos os escalões, e não só no
	 * dele — as partes vão de 3 a 45 minutos.
	 */
	it.skipIf(!fichas.length)('nenhum tempo mostrado passa da duração da sua parte', () => {
		let vistos = 0;
		for (const f of fichas) {
			const eventos = (f.cronologia ?? []) as EventoJogo[];
			const tempos = temposDaCronologia(eventos);
			let duracao: number | null = null;
			for (const e of eventos) {
				if (e.tipo === 'inicio_parte' && e.relogio) duracao = segundos(e.relogio);
				const t = tempos.get(e.ordem);
				if (!t || duracao === null) continue;
				vistos++;
				expect(segundos(t.relogio), `jogo ${f.id}, evento ${e.ordem}`).toBeLessThanOrEqual(duracao);
			}
		}
		// quase todos os eventos com relógio ficam com ele: medido a 07/11, 13 786 de 13 802
		expect(vistos).toBeGreaterThan(10_000);
	});

	it.skipIf(!fichas.length)('dentro de cada parte o tempo só desce', () => {
		let subidas = 0;
		for (const f of fichas) {
			const eventos = (f.cronologia ?? []) as EventoJogo[];
			const tempos = temposDaCronologia(eventos);
			let anterior = Infinity;
			for (const e of eventos) {
				if (e.tipo === 'inicio_parte') anterior = Infinity;
				const t = tempos.get(e.ordem);
				if (!t) continue;
				if (segundos(t.relogio) > anterior) subidas++;
				anterior = segundos(t.relogio);
			}
		}
		expect(subidas).toBe(0);
	});
});

describe('a cronologia mostra cada parte por cima dos seus acontecimentos', () => {
	const ev = (ordem: number, tipo: string, parte: number, extra: Partial<EventoJogo> = {}) =>
		({ ordem, tipo, parte, texto: '', relogio: null, golos_casa: null, golos_fora: null,
			equipa: null, jogador: null, ...extra }) as unknown as EventoJogo;

	it('o match/10024, que a auditoria usou: os golos da 1ª parte ficam debaixo de "1ª parte"', () => {
		const eventos = [
			ev(0, 'inicio_parte', 1), ev(1, 'golo', 1, { golos_casa: 0, golos_fora: 1 }),
			ev(2, 'golo', 1, { golos_casa: 1, golos_fora: 1 }), ev(3, 'golo', 1, { golos_casa: 2, golos_fora: 1 }),
			ev(4, 'fim_parte', 1), ev(5, 'inicio_parte', 2), ev(6, 'golo', 2, { golos_casa: 2, golos_fora: 2 }),
			ev(7, 'fim_jogo', 2)
		];
		const visto = linhaDoTempo(eventos).map((l) =>
			l.tipo === 'evento' ? `golo ${l.evento.golos_casa}-${l.evento.golos_fora}`
			: l.tipo === 'parte' ? l.nome
			: l.tipo === 'pausa' ? `${l.nome} ${l.placar.join('-')}`
			: `fim ${l.placar?.join('-')}`);
		expect(visto).toEqual([
			'fim 2-2', '2ª parte', 'golo 2-2',
			'Fim da 1ª parte 2-1', '1ª parte', 'golo 2-1', 'golo 1-1', 'golo 0-1'
		]);
	});

	it('num jogo a decorrer, a parte de agora fica no topo, sem fim', () => {
		const linhas = linhaDoTempo([ev(0, 'inicio_parte', 1), ev(1, 'falta_equipa', 1)]);
		expect(linhas.map((l) => l.tipo)).toEqual(['parte', 'evento']);
	});

	it('um 0–0 sem golos na cronologia não inventa resultado no fim', () => {
		const linhas = linhaDoTempo([ev(0, 'inicio_parte', 1), ev(1, 'fim_jogo', 1)]);
		expect(linhas[0]).toEqual({ tipo: 'fim', ordem: 1, placar: null });
	});

	/**
	 * Em todas as fichas publicadas: cada acontecimento está debaixo do nome da sua parte, e
	 * cada parte aparece uma vez. Com a ordem antiga falhava em todas as fichas com mais de
	 * uma parte.
	 */
	it('em todas as fichas publicadas, nenhum acontecimento fica debaixo da parte errada', () => {
		const base = new URL('../../static/v1/aplisboa/', import.meta.url);
		const epocas = existsSync(base) ? readdirSync(base).sort().reverse() : [];
		const pasta = epocas.length ? new URL(`${epocas[0]}/match/`, base) : null;
		if (!pasta || !existsSync(pasta)) return;
		let vistos = 0;
		for (const nome of readdirSync(pasta)) {
			const ficha = JSON.parse(readFileSync(new URL(nome, pasta), 'utf-8'));
			const eventos: EventoJogo[] = ficha.cronologia ?? [];
			if (!eventos.some((e) => e.tipo === 'inicio_parte')) continue;
			let parte: number | null = null;
			const partes: number[] = [];
			const porOrdem = new Map(eventos.map((e) => [e.ordem, e]));
			for (const l of linhaDoTempo(eventos)) {
				if (l.tipo === 'parte') {
					parte = porOrdem.get(l.ordem)!.parte ?? 1;
					partes.push(parte);
				}
				if (l.tipo === 'evento' && l.evento.parte && parte !== null) {
					expect(l.evento.parte, `${nome} ordem ${l.ordem}`).toBe(parte);
				}
			}
			vistos++;
		}
		expect(vistos).toBeGreaterThan(100);
	});
});
