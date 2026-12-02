/**
 * **Os marcadores**, por jogador e por equipa.
 *
 * A vista por equipa nasceu a 02/12/2026, a pedido do dono, com o interruptor Jogador/Equipa
 * dos Marcadores e dos Guarda-redes. Soma os golos dos jogadores de cada equipa, e por isso conta
 * **os golos marcados em campo** nos jogos com ficha publicada — não os da classificação. Medido
 * a 02/12/2026 nas 820 fichas: em 1638 lados de jogo com resultado, 1631 batem certo com a soma
 * dos jogadores; dos 7 que não batem, 6 são faltas de comparência (10–0 sem marcadores) e o outro
 * tem um golo sem autor na ficha.
 *
 * As decisões vivem aqui e não no `.svelte`, para terem testes com os dados publicados.
 */
import type { Quadro, TotaisJogador } from './tipos';

type Prova = { quadro?: Quadro | null; competicao: { serie?: string | null } };
export type LinhaMarcador = TotaisJogador & { serie: string | null };
export type LinhaEquipaGolos = {
	equipa: string; golos: number; assistencias: number;
	/** quantos jogadores diferentes marcaram */
	marcadores: number; serie: string | null;
};

/**
 * Somados entre as séries visíveis, com a série ao lado de cada um: as séries não se enfrentam,
 * e um ranking sem isso seria enganador.
 */
export function marcadores(provas: Prova[]): LinhaMarcador[] {
	const linhas: LinhaMarcador[] = [];
	for (const p of provas)
		for (const j of p.quadro?.jogadores ?? []) linhas.push({ ...j, serie: p.competicao.serie ?? null });
	return linhas.sort((a, b) => b.golos - a.golos || b.assistencias - a.assistencias);
}

/** Por equipa, série a série: a mesma equipa não está em duas séries da mesma prova. */
export function golosPorEquipa(provas: Prova[]): LinhaEquipaGolos[] {
	const linhas: LinhaEquipaGolos[] = [];
	for (const p of provas) {
		const m = new Map<string, LinhaEquipaGolos>();
		for (const j of p.quadro?.jogadores ?? []) {
			const l = m.get(j.equipa)
				?? { equipa: j.equipa, golos: 0, assistencias: 0, marcadores: 0, serie: p.competicao.serie ?? null };
			l.golos += j.golos;
			l.assistencias += j.assistencias;
			if (j.golos > 0) l.marcadores++;
			m.set(j.equipa, l);
		}
		linhas.push(...m.values());
	}
	return linhas.sort((a, b) => b.golos - a.golos || b.assistencias - a.assistencias
		|| a.equipa.localeCompare(b.equipa));
}
