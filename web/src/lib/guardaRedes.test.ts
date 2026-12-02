import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { defesasPorEquipa, guardaRedes, guardaRedesDoEvento } from './guardaRedes';
import type { FichaJogo, Quadro } from './tipos';

describe('quem defendeu, lido do texto do evento', () => {
	it('o guarda-redes do "Defendido por"', () => {
		expect(guardaRedesDoEvento({ tipo: 'livre_direto_falhado',
			texto: 'Livre Direto para HC ALFA | Falhado por JOGADOR 18 | Defendido por JOGADOR 13' }))
			.toBe('JOGADOR 13');
		expect(guardaRedesDoEvento({ tipo: 'penalti_falhado',
			texto: 'Penálti para CD BETA | Defendido por ANA | Falhado por BIA' })).toBe('ANA');
	});

	it('nada quando foi para fora, quando o texto vem anonimizado, ou noutro evento', () => {
		expect(guardaRedesDoEvento({ tipo: 'penalti_falhado', texto: 'Penálti para X | Falhado por A' })).toBe(null);
		expect(guardaRedesDoEvento({ tipo: 'penalti_falhado', texto: 'Penálti para X' })).toBe(null);
		expect(guardaRedesDoEvento({ tipo: 'golo', texto: 'Golo para X | Defendido por A' })).toBe(null);
	});
});

describe('os quadros', () => {
	const q = (jogadores: [string, number, number][], por?: Quadro['defesas_por_equipa']): Quadro => ({
		competicao_id: 1, jogos_considerados: 3, tem_defesas: true, defesas_por_equipa: por,
		jogadores: jogadores.map(([nome, defesas, jogos]) => ({ nome, equipa: 'E', jogos, defesas,
			golos: 0, assistencias: 0, pontos: 0 }))
	});

	it('só quem defendeu, do que mais defendeu, com a série de cada um', () => {
		const l = guardaRedes([{ quadro: q([['A', 1, 2], ['B', 0, 5], ['C', 3, 4]]), competicao: { serie: 'A' } },
			{ quadro: q([['D', 3, 2]]), competicao: { serie: 'B' } }]);
		expect(l.map((j) => [j.nome, j.serie])).toEqual([['D', 'B'], ['C', 'A'], ['A', 'A']]);
	});

	it('por equipa: null nos ficheiros antigos, e sem as equipas a quem ninguém bateu', () => {
		expect(defesasPorEquipa([{ quadro: q([]), competicao: {} }])).toBe(null);
		const l = defesasPorEquipa([{ quadro: q([], [{ equipa: 'X', contra: 4, defendidos: 1 },
			{ equipa: 'Y', contra: 0, defendidos: 0 }, { equipa: 'Z', contra: 2, defendidos: 1 }]), competicao: {} }]);
		expect(l?.map((e) => e.equipa)).toEqual(['Z', 'X']);
	});
});

/**
 * Contra os **dados publicados**: o nome do "Defendido por" tem de ser um jogador da equipa que
 * sofreu o lance, com defesas nessa ficha. Se a fonte mudar a forma do texto, isto falha antes
 * de a cronologia começar a mostrar nomes trocados.
 */
describe('nos dados publicados', () => {
	const raiz = new URL('../../static/v1/aplisboa/', import.meta.url);
	const temporadas = existsSync(raiz) ? readdirSync(raiz).sort().reverse() : [];
	const base = temporadas.length ? new URL(`${temporadas[0]}/`, raiz) : null;
	const ler = <T>(c: string): T => JSON.parse(readFileSync(new URL(c, base!), 'utf-8')) as T;

	it.skipIf(!base)('cada "Defendido por" é um guarda-redes da equipa que sofreu o lance', () => {
		let lidos = 0;
		const trocados: string[] = [];
		for (const f of readdirSync(new URL('match/', base!))) {
			const ficha = ler<FichaJogo>(`match/${f}`);
			for (const e of ficha.cronologia ?? []) {
				const gr = guardaRedesDoEvento(e);
				if (!gr) continue;
				lidos++;
				const sofre = ficha.equipas.find((eq) => eq.nome !== e.equipa);
				if (!sofre?.jogadores.some((j) => j.nome === gr && (j.defesas ?? 0) > 0))
					trocados.push(`${f}: ${gr}`);
			}
		}
		expect(lidos).toBeGreaterThan(200);
		expect(trocados).toEqual([]);
	});

	it.skipIf(!base)('o quadro de guarda-redes não fica vazio nos Sub-15 e nos Sub-17', () => {
		const comps = ler<{ competicoes: { id: number; categoria: string }[] }>('competitions.json').competicoes;
		for (const cat of ['SUB-15', 'SUB-17']) {
			const provas = comps.filter((c) => c.categoria === cat && existsSync(new URL(`scorers/${c.id}.json`, base!)))
				.map((c) => ({ quadro: ler<Quadro>(`scorers/${c.id}.json`), competicao: {} }));
			expect(guardaRedes(provas).length, cat).toBeGreaterThan(0);
		}
	});
});
