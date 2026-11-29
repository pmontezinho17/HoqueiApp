import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { procurarEquipas } from './procura';
import type { EquipaIndice } from './tipos';

const eq = (equipa: string, categoria: string) => ({ equipa, categoria, competicoes: [1] }) as EquipaIndice;

describe('a pesquisa de equipas', () => {
	const indice = [eq('HC LOURINHÃ', 'SUB-15'), eq('SL BENFICA', 'SUB-15'), eq('SL BENFICA B', 'SUB-13')];

	it('encontra sem acentos e pelo escalão', () => {
		expect(procurarEquipas(indice, 'lourinha').lista.map((e) => e.equipa)).toEqual(['HC LOURINHÃ']);
		expect(procurarEquipas(indice, 'sub-13').total).toBe(1);
	});

	it('com menos de duas letras não procura', () => {
		expect(procurarEquipas(indice, ' b ')).toEqual({ lista: [], total: 0 });
	});

	it('o limite corta a lista mas o total diz quantas ficaram de fora', () => {
		const r = procurarEquipas(indice, 'sub', 2);
		expect(r.lista).toHaveLength(2);
		expect(r.total).toBe(3);
	});

	it('com os dados publicados, "benfica" encontra equipas', () => {
		const base = new URL('../../static/v1/aplisboa/', import.meta.url);
		const epocas = existsSync(base) ? readdirSync(base).sort().reverse() : [];
		if (epocas.length === 0) return;
		const { equipas } = JSON.parse(readFileSync(new URL(`${epocas[0]}/teams.json`, base), 'utf-8'));
		expect(procurarEquipas(equipas, 'benfica').total).toBeGreaterThan(0);
	});
});
