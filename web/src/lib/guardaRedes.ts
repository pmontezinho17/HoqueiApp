/**
 * **As defesas dos guarda-redes** — pedido de um utilizador, por email, a 01/12/2026.
 *
 * A mesa só regista as defesas de **penálti e de livre directo**: a coluna "Defesas" da ficha
 * conta os "Defendido por" da cronologia. Medido a 02/12/2026 nas 757 fichas publicadas, as 195
 * com defesas têm todas pelo menos um falhado, e nenhum jogo tem mais defesas do que falhados.
 * Por isso o ecrã diz sempre o que o número é, e nunca lhe chama só "defesas".
 *
 * As decisões vivem aqui e não no `.svelte`, para terem testes com os dados publicados.
 */
import type { EventoJogo, Quadro, TotaisJogador } from './tipos';

/**
 * Quem defendeu um penálti ou livre directo falhado, lido do texto original do evento:
 * `Livre Direto para HC ALFA | Falhado por JOGADOR 18 | Defendido por JOGADOR 13`.
 *
 * Lê-se do `texto`, que o raspador publica desde sempre, e não de um campo novo: assim os
 * jogos passados ganham o nome sem um único pedido à associação (o "Defendido por" está em
 * 312 dos 489 falhados publicados a 02/12/2026). Na formação anonimizada o texto vem cortado
 * antes dos nomes, e isto dá `null`, como deve.
 */
export function guardaRedesDoEvento(e: Pick<EventoJogo, 'tipo' | 'texto'>): string | null {
	if (e.tipo !== 'penalti_falhado' && e.tipo !== 'livre_direto_falhado') return null;
	const m = /defendido por\s+([^|]+)/i.exec(e.texto ?? '');
	return m ? m[1].trim() || null : null;
}

type Prova = { quadro?: Quadro | null; competicao: { serie?: string | null } };
export type LinhaGuardaRedes = TotaisJogador & { serie: string | null };
export type LinhaEquipa = { equipa: string; contra: number; defendidos: number; serie: string | null };

/** Os guarda-redes com pelo menos uma defesa, das séries visíveis, do que mais defendeu. */
export function guardaRedes(provas: Prova[]): LinhaGuardaRedes[] {
	const linhas: LinhaGuardaRedes[] = [];
	for (const p of provas)
		for (const j of p.quadro?.jogadores ?? [])
			if (j.defesas > 0) linhas.push({ ...j, serie: p.competicao.serie ?? null });
	return linhas.sort((a, b) => b.defesas - a.defesas || a.jogos - b.jogos || a.nome.localeCompare(b.nome));
}

/**
 * Por equipa: os penáltis e livres directos que sofreu, e quantos defendeu.
 *
 * `null` quando nenhum quadro traz o campo — os ficheiros de antes de 02/12/2026 não o têm, e
 * uma lista vazia ali ler-se-ia como "ninguém defendeu nada". Por equipa e não por guarda-redes:
 * a ficha não diz quem estava na baliza nos que deram golo.
 */
export function defesasPorEquipa(provas: Prova[]): LinhaEquipa[] | null {
	if (!provas.some((p) => p.quadro?.defesas_por_equipa)) return null;
	const linhas: LinhaEquipa[] = [];
	for (const p of provas)
		for (const e of p.quadro?.defesas_por_equipa ?? [])
			if (e.contra > 0) linhas.push({ ...e, serie: p.competicao.serie ?? null });
	return linhas.sort((a, b) => b.defendidos - a.defendidos || a.contra - b.contra
		|| a.equipa.localeCompare(b.equipa));
}
