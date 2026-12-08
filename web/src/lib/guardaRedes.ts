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

/**
 * **Um penálti defendido conta-se do lado de quem o defendeu.** Pedido do dono a 05/12/2026,
 * a ver a cronologia de um jogo: *"está a dar muita ênfase ao jogador que falhou e não ao
 * jogador que defendeu"*. Até aí o lance ficava do lado de quem bateu, com o nome dele em
 * destaque e o guarda-redes por baixo, como uma assistência.
 *
 * Agora fica do lado da equipa do guarda-redes, com o nome dele em destaque e quem bateu por
 * baixo. O lado sai da equipa do lance, que é a de quem bateu: o guarda-redes é sempre da
 * outra, e o teste "nos dados publicados" confirma-o ficha a ficha.
 *
 * `null` quando não há "Defendido por": um remate para fora, ou a formação anonimizada, que
 * fica como estava, do lado de quem bateu.
 */
export type DefesaNaCronologia = {
	lado: 'casa' | 'fora' | null;
	que: 'Penálti defendido' | 'Livre direto defendido';
	guardaRedes: string;
	batedor: string | null;
};

export function defesaNaCronologia(
	e: Pick<EventoJogo, 'tipo' | 'texto' | 'equipa' | 'jogador'>, casa: string, fora: string
): DefesaNaCronologia | null {
	const gr = guardaRedesDoEvento(e);
	if (!gr) return null;
	return {
		lado: e.equipa === casa ? 'fora' : e.equipa === fora ? 'casa' : null,
		que: e.tipo === 'penalti_falhado' ? 'Penálti defendido' : 'Livre direto defendido',
		guardaRedes: gr,
		batedor: e.jogador
	};
}

type Prova = { quadro?: Quadro | null; competicao: { serie?: string | null } };
export type LinhaGuardaRedes = TotaisJogador & { serie: string | null };
export type LinhaEquipa = {
	equipa: string;
	/** os penáltis e livres directos que sofreu; `null` num quadro de antes de 02/12/2026 */
	contra: number | null;
	defendidos: number; serie: string | null;
};

/** Os guarda-redes com pelo menos uma defesa, das séries visíveis, do que mais defendeu. */
export function guardaRedes(provas: Prova[]): LinhaGuardaRedes[] {
	const linhas: LinhaGuardaRedes[] = [];
	for (const p of provas)
		for (const j of p.quadro?.jogadores ?? [])
			if (j.defesas > 0) linhas.push({ ...j, serie: p.competicao.serie ?? null });
	return linhas.sort((a, b) => b.defesas - a.defesas || a.jogos - b.jogos || a.nome.localeCompare(b.nome));
}

/**
 * Por equipa: os penáltis e livres directos que sofreu, e quantos defendeu. Por equipa e não por
 * guarda-redes: a ficha não diz quem estava na baliza nos que deram golo.
 *
 * Num quadro de antes de 02/12/2026 não há `defesas_por_equipa`, e os sofridos só se sabem pela
 * cronologia, que o quadro não traz. Aí somam-se as defesas dos guarda-redes de cada equipa e o
 * `contra` fica `null`. A primeira versão devolvia `null` e o ecrã escondia o interruptor
 * Jogador/Equipa — e o dono, no site de testes, onde os quadros ainda eram os antigos, viu os
 * Guarda-redes sem interruptor a 02/12/2026. Em produção ia acontecer o mesmo depois de publicar,
 * até cada prova ter uma ronda nova.
 */
export function defesasPorEquipa(provas: Prova[]): LinhaEquipa[] {
	const linhas: LinhaEquipa[] = [];
	for (const p of provas) {
		const serie = p.competicao.serie ?? null;
		const por = p.quadro?.defesas_por_equipa;
		if (por) {
			for (const e of por) if (e.contra > 0) linhas.push({ ...e, serie });
			continue;
		}
		const m = new Map<string, number>();
		for (const j of p.quadro?.jogadores ?? [])
			if (j.defesas > 0) m.set(j.equipa, (m.get(j.equipa) ?? 0) + j.defesas);
		for (const [equipa, defendidos] of m) linhas.push({ equipa, contra: null, defendidos, serie });
	}
	return linhas.sort((a, b) => b.defendidos - a.defendidos || (a.contra ?? Infinity) - (b.contra ?? Infinity)
		|| a.equipa.localeCompare(b.equipa));
}
