import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { equipasSemBoletim, notaSemBoletim } from './semBoletim';
import type { FicheiroCompeticao, FicheiroMerito, Jogo, LinhaMerito } from './tipos';

const jogo = (casa: string, fora: string, golos: [number, number] | null, ao_vivo = false) =>
	({ id: 1, numero: null, grupo: null, jornada: '1ª', data: '2026-09-27', hora: null, casa, fora,
		golos_casa: golos?.[0] ?? null, golos_fora: golos?.[1] ?? null, recinto: null, ao_vivo }) as Jogo & { ao_vivo: boolean };
const linha = (equipa: string, jogos: number) => ({ equipa, jogos }) as LinhaMerito;

describe('as equipas com jogos a menos na tabela do Mérito', () => {
	const jogos = [jogo('A', 'B', [4, 3]), jogo('A', 'C', [1, 1]), jogo('B', 'C', [2, 0])];

	it('o jogo sem boletim tira um jogo às duas equipas, e só a elas', () => {
		const m = equipasSemBoletim(jogos, { jogos_sem_boletim: 1,
			linhas: [linha('A', 1), linha('B', 1), linha('C', 2)] });
		expect([...m]).toEqual([['A', 1], ['B', 1]]);
	});

	it('ninguém, quando o ficheiro diz que não falta nenhum boletim', () => {
		expect(equipasSemBoletim(jogos, { jogos_sem_boletim: 0,
			linhas: [linha('A', 1), linha('B', 1), linha('C', 2)] }).size).toBe(0);
	});

	it('ninguém, quando as contas não batem: não se nomeia uma equipa por adivinhação', () => {
		// um jogo sem boletim, mas três equipas com jogos a menos: o calendário não é o do Mérito
		expect(equipasSemBoletim(jogos, { jogos_sem_boletim: 1,
			linhas: [linha('A', 1), linha('B', 1), linha('C', 1)] }).size).toBe(0);
	});

	it('um jogo a decorrer não conta como disputado', () => {
		const m = equipasSemBoletim([...jogos, jogo('A', 'B', [0, 0], true)], { jogos_sem_boletim: 1,
			linhas: [linha('A', 1), linha('B', 1), linha('C', 2)] });
		expect([...m]).toEqual([['A', 1], ['B', 1]]);
	});

	it('uma equipa que não aparece na tabela conta com todos os jogos que fez', () => {
		const m = equipasSemBoletim([jogo('A', 'B', [1, 0])], { jogos_sem_boletim: 1, linhas: [] });
		expect([...m]).toEqual([['A', 1], ['B', 1]]);
	});

	it('a frase diz os nomes e diz porquê', () => {
		expect(notaSemBoletim(new Map())).toBe(null);
		expect(notaSemBoletim(new Map([['CACO B', 1], ['FSE/AJ SALESIANA B', 1]]))).toBe(
			'CACO B e FSE/AJ SALESIANA B têm um jogo disputado que ainda não tem o boletim oficial ' +
			'publicado pela associação. Sem boletim não há Mérito, e por isso aparecem aqui com um jogo a menos.');
		expect(notaSemBoletim(new Map([['A', 2]]))).toMatch(/^A tem jogos disputados .* aparece aqui com menos jogos do que fez\.$/);
	});
});

/**
 * Contra os **dados publicados**: em cada prova com Mérito, quando o ficheiro diz que falta um
 * boletim, a nota tem de nomear alguém — senão a correcção de 05/12/2026 não está a chegar ao
 * ecrã — e só equipas da prova.
 */
describe('nos dados publicados', () => {
	const raiz = new URL('../../static/v1/aplisboa/', import.meta.url);
	const temporadas = existsSync(raiz) ? readdirSync(raiz).sort().reverse() : [];
	const base = temporadas.length ? new URL(`${temporadas[0]}/`, raiz) : null;
	const pasta = base && new URL('merito/', base);
	const ficheiros = pasta && existsSync(pasta) ? readdirSync(pasta).filter((f) => f.endsWith('.json')) : [];
	const ler = <T>(c: string): T => JSON.parse(readFileSync(new URL(c, base!), 'utf-8')) as T;

	it.skipIf(!ficheiros.length)('cada boletim em falta nomeia as duas equipas do jogo', () => {
		let nomeados = 0;
		for (const f of ficheiros) {
			const merito = ler<FicheiroMerito>(`merito/${f}`);
			const comp = ler<FicheiroCompeticao>(`comp/${f}`);
			const m = equipasSemBoletim(comp.jogos, merito);
			const daProva = new Set(comp.jogos.flatMap((j) => [j.casa, j.fora]));
			for (const e of m.keys()) expect(daProva.has(e), `${f}: ${e}`).toBe(true);
			if (merito.jogos_sem_boletim > 0) {
				expect(m.size, `${f}: ${merito.jogos_sem_boletim} sem boletim e ninguém nomeado`).toBeGreaterThan(0);
				nomeados++;
			}
		}
		// não serve de prova se nenhuma prova tiver um boletim em falta
		if (nomeados === 0) expect(ficheiros.length).toBeGreaterThan(0);
	});
});
