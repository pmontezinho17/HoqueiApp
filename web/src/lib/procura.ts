/**
 * A pesquisa de equipas: o que se encontra, e quantas ficaram de fora.
 *
 * Saiu da página a 29/11/2026, quando a auditoria externa apontou que a pesquisa cortava em
 * 60 resultados **sem o dizer** (U2 em `docs/03-backlog.md`). Com o total à vista, quem
 * escreve "sc" e recebe 60 sabe que há mais e que tem de afinar.
 */
import type { EquipaIndice } from './tipos';

/** Sem acentos e em minúsculas: "Lourinhã" encontra-se com "lourinha". */
export const semAcentos = (s: string) =>
	s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

export interface Achados {
	lista: EquipaIndice[];
	/** quantas equipas batem certo, incluindo as que não cabem na lista */
	total: number;
}

export function procurarEquipas(equipas: EquipaIndice[], texto: string, limite = 60): Achados {
	const q = semAcentos(texto.trim());
	if (q.length < 2) return { lista: [], total: 0 };
	const todas = equipas.filter((e) => semAcentos(`${e.equipa} ${e.categoria}`).includes(q));
	return { lista: todas.slice(0, limite), total: todas.length };
}
