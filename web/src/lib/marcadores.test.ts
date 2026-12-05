import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { golosPorEquipa, marcadores } from './marcadores';
import type { Quadro } from './tipos';

const q = (jogadores: [string, string, number, number][]): Quadro => ({
	competicao_id: 1, jogos_considerados: 3, tem_defesas: false,
	jogadores: jogadores.map(([nome, equipa, golos, assistencias]) => ({ nome, equipa, jogos: 2,
		golos, assistencias, defesas: 0, pontos: golos + assistencias }))
});

describe('os marcadores', () => {
	it('por jogador: golos, depois assistências, com a série de cada um', () => {
		const l = marcadores([{ quadro: q([['A', 'X', 2, 0], ['B', 'X', 2, 3]]), competicao: { serie: 'A' } },
			{ quadro: q([['C', 'Y', 5, 0]]), competicao: { serie: 'B' } }]);
		expect(l.map((j) => [j.nome, j.serie])).toEqual([['C', 'B'], ['B', 'A'], ['A', 'A']]);
	});

	it('por equipa: soma os golos e as assistências, e conta quem marcou', () => {
		const l = golosPorEquipa([{ quadro: q([['A', 'X', 2, 1], ['B', 'X', 0, 2], ['C', 'Y', 5, 0], ['D', 'X', 1, 0]]),
			competicao: { serie: null } }]);
		expect(l).toEqual([
			{ equipa: 'Y', golos: 5, assistencias: 0, marcadores: 1, serie: null },
			{ equipa: 'X', golos: 3, assistencias: 3, marcadores: 2, serie: null }
		]);
	});

	it('por equipa: uma equipa sem golos fica, no fundo', () => {
		const l = golosPorEquipa([{ quadro: q([['A', 'X', 0, 0], ['B', 'Y', 1, 0]]), competicao: {} }]);
		expect(l.map((e) => [e.equipa, e.golos])).toEqual([['Y', 1], ['X', 0]]);
	});
});

/**
 * Contra os **dados publicados**: a vista por equipa não pode abrir vazia numa prova que tem
 * marcadores, e os golos de cada equipa têm de ser os dos seus jogadores, nem mais nem menos.
 */
describe('nos dados publicados', () => {
	const raiz = new URL('../../static/v1/aplisboa/', import.meta.url);
	const temporadas = existsSync(raiz) ? readdirSync(raiz).sort().reverse() : [];
	const base = temporadas.length ? new URL(`${temporadas[0]}/`, raiz) : null;

	it.skipIf(!base)('cada prova com marcadores tem equipas, e os totais batem com os jogadores', () => {
		let provas = 0;
		for (const f of readdirSync(new URL('scorers/', base!))) {
			const quadro = JSON.parse(readFileSync(new URL(`scorers/${f}`, base!), 'utf-8')) as Quadro;
			if (!quadro.jogadores.length) continue;
			provas++;
			const equipas = golosPorEquipa([{ quadro, competicao: {} }]);
			expect(equipas.length, f).toBeGreaterThan(0);
			expect(equipas.reduce((s, e) => s + e.golos, 0), f)
				.toBe(quadro.jogadores.reduce((s, j) => s + j.golos, 0));
		}
		expect(provas).toBeGreaterThan(20);
	});
});
