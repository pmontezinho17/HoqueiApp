/**
 * Quantos anos têm os dados que se estão a ver, dito por palavras, e quando é que isso é
 * motivo para desconfiar.
 *
 * Até 29/11/2026 o cabeçalho dizia só "há 6h" — sem dizer de quê — e só ficava cor de laranja
 * ao fim de **sete dias fixos**. A auditoria externa desse dia apontou as duas coisas (U7 e F4
 * em `docs/03-backlog.md`), e a segunda com uma conta que eu não tinha feito: a agenda tem 18
 * dias sem jogos entre 22/12 e 09/01, e a regra dos sete dias ia pôr o aviso de "algo está
 * partido" no Ano Novo sem nada partido.
 *
 * **Atrasado passa a querer dizer: houve um jogo que já devia ter resultado, e os dados são
 * de antes de ele começar.** O `generated_at` muda quando os dados mudam — e um jogo muda-os
 * logo ao começar, porque fica marcado a decorrer. Se três horas depois do início de um jogo
 * os dados ainda são de antes dele, nem o ciclo ao vivo nem a ronda seguinte passaram por lá.
 * Numa paragem do calendário não há jogo nenhum nessa situação, e o aviso fica calado.
 */
import { instanteDeLisboa } from './dia';

/** Depois disto, um jogo já devia ter resultado publicado: 1h30 de jogo, e margem larga. */
const JOGO_ACABADO_MS = 3 * 3600_000;

export interface Idade {
	/** o que o cabeçalho mostra: "dados há 6 h" */
	rotulo: string;
	/** a frase inteira, para o `title` e para os leitores de ecrã */
	frase: string;
	atrasado: boolean;
}

function quanto(ms: number): string {
	const min = Math.floor(ms / 60_000);
	if (min < 1) return 'agora mesmo';
	if (min < 60) return `há ${min} min`;
	const h = Math.round(min / 60);
	if (h < 24) return `há ${h} h`;
	const d = Math.round(h / 24);
	return `há ${d} dia${d === 1 ? '' : 's'}`;
}

export function idadeDosDados(
	geradoEm: string,
	agenda: { data: string | null; hora: string | null }[],
	agora: number
): Idade {
	const gerado = new Date(geradoEm).getTime();
	if (!Number.isFinite(gerado)) return { rotulo: '', frase: '', atrasado: false };
	const ha = quanto(Math.max(0, agora - gerado));

	// O último jogo que já devia ter resultado. As 00:00 ficam de fora: são a hora provisória
	// que a APL põe a um jogo ainda sem hora (F7), e não a hora a que ele se joga.
	let ultimo = -Infinity;
	for (const j of agenda) {
		if (!j.data || !j.hora || j.hora.startsWith('00:00')) continue;
		const inicio = instanteDeLisboa(j.data, j.hora);
		if (inicio + JOGO_ACABADO_MS <= agora && inicio > ultimo) ultimo = inicio;
	}
	const atrasado = Number.isFinite(ultimo) && gerado < ultimo;

	return {
		rotulo: ha === 'agora mesmo' ? 'dados de agora' : `dados ${ha}`,
		frase: atrasado
			? `Últimos dados novos ${ha} — de antes do último jogo, que já devia ter resultado.`
			: `Últimos dados novos ${ha}.`,
		atrasado
	};
}
