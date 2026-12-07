import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { defesaNaCronologia, defesasPorEquipa, guardaRedes, guardaRedesDoEvento } from './guardaRedes';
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

describe('o penálti defendido na cronologia', () => {
	const lance = { tipo: 'penalti_falhado' as const, equipa: 'S ALENQUER BENFICA', jogador: 'DINIS GOMES',
		texto: 'Penálti para S ALENQUER BENFICA | Falhado por DINIS GOMES | Defendido por TOMÁS LOPES' };

	it('fica do lado do guarda-redes, com ele em destaque e quem bateu por baixo', () => {
		expect(defesaNaCronologia(lance, 'CRIAR-T GD', 'S ALENQUER BENFICA')).toEqual({
			lado: 'casa', que: 'Penálti defendido', guardaRedes: 'TOMÁS LOPES', batedor: 'DINIS GOMES' });
		expect(defesaNaCronologia({ ...lance, tipo: 'livre_direto_falhado', equipa: 'CRIAR-T GD' },
			'CRIAR-T GD', 'S ALENQUER BENFICA')?.lado).toBe('fora');
	});

	it('ao centro, quando a equipa do lance não é nenhuma das duas', () => {
		expect(defesaNaCronologia({ ...lance, equipa: null }, 'A', 'B')?.lado).toBe(null);
	});

	it('nada quando ninguém defendeu: fica como estava, do lado de quem bateu', () => {
		expect(defesaNaCronologia({ ...lance, texto: 'Penálti para S ALENQUER BENFICA | Falhado por DINIS GOMES' },
			'CRIAR-T GD', 'S ALENQUER BENFICA')).toBe(null);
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

	it('por equipa, num quadro antigo: as defesas dos guarda-redes de cada equipa, sem os sofridos', () => {
		const l = defesasPorEquipa([{ quadro: { ...q([['A', 2, 3], ['B', 0, 3]]), jogadores: [
			...q([['A', 2, 3], ['B', 0, 3]]).jogadores, { ...q([['C', 1, 1]]).jogadores[0], equipa: 'F' },
			{ ...q([['D', 2, 1]]).jogadores[0] }] }, competicao: { serie: 'A' } }]);
		expect(l).toEqual([{ equipa: 'E', contra: null, defendidos: 4, serie: 'A' },
			{ equipa: 'F', contra: null, defendidos: 1, serie: 'A' }]);
	});

	it('por equipa: sem as equipas a quem ninguém bateu', () => {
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
			// a vista Equipa também, com o quadro novo ou com o antigo
			expect(defesasPorEquipa(provas).length, cat).toBeGreaterThan(0);
		}
	});
});
