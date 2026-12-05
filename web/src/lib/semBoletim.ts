/**
 * **Que equipas aparecem na tabela do Mérito com jogos a menos**, porque um jogo que fizeram
 * não tem boletim oficial.
 *
 * Sem boletim não há Mérito: é dele que se lêem as meias partes de cada atleta. O ficheiro do
 * Mérito já dizia quantos jogos estavam assim (`jogos_sem_boletim`), e a legenda dizia-o — mas
 * dentro do "Como estes pontos são calculados", fechado por omissão, e sem dizer que equipas.
 * A 05/12/2026 o dono viu a CACO B e a FSE/AJ Salesiana B com 7 jogos numa série de 8, e leu-o
 * como um erro da app. Era o jogo 9965, de 27/09: medido nesse dia com um pedido, a APL continua
 * sem o boletim dez semanas depois. Era o único dos 176 jogos de Mérito disputados.
 *
 * Por isso a nota fica por baixo da série, com os nomes, onde se vê o número que estranha.
 *
 * **Só se nomeia quando as contas batem.** As equipas saem da diferença entre os jogos
 * disputados no calendário da prova e os `J` da tabela, e cada jogo sem boletim tira um jogo a
 * duas equipas. Se a soma das diferenças não for o dobro de `jogos_sem_boletim` — um jogo dado
 * por falta de comparência, um calendário em cache mais velho do que o Mérito —, não se nomeia
 * ninguém e fica a nota da legenda, que só conta. Uma nota com o nome errado era pior do que
 * nenhuma. Função pura, para o teste a correr contra os dados publicados.
 */
import type { FicheiroMerito, Jogo } from './tipos';

export function equipasSemBoletim(
	jogos: (Jogo & { ao_vivo?: boolean })[],
	merito: Pick<FicheiroMerito, 'jogos_sem_boletim' | 'linhas'> | null | undefined
): Map<string, number> {
	const emFalta = new Map<string, number>();
	if (!merito || !(merito.jogos_sem_boletim > 0)) return emFalta;
	const disputados = new Map<string, number>();
	for (const j of jogos) {
		// um jogo a decorrer tem golos e ainda não tem boletim, e não é isso que se quer dizer
		if (j.golos_casa === null || j.golos_fora === null || j.ao_vivo) continue;
		for (const e of [j.casa, j.fora]) disputados.set(e, (disputados.get(e) ?? 0) + 1);
	}
	const naTabela = new Map(merito.linhas.map((l) => [l.equipa, l.jogos]));
	let soma = 0;
	for (const [equipa, n] of disputados) {
		const falta = n - (naTabela.get(equipa) ?? 0);
		if (falta > 0) {
			emFalta.set(equipa, falta);
			soma += falta;
		}
	}
	return soma === 2 * merito.jogos_sem_boletim ? emFalta : new Map();
}

/** A frase por baixo da série: `null` quando não há ninguém a nomear. */
export function notaSemBoletim(emFalta: Map<string, number>): string | null {
	if (!emFalta.size) return null;
	const nomes = [...emFalta.keys()].sort((a, b) => a.localeCompare(b, 'pt'));
	const lista = nomes.length === 1 ? nomes[0]
		: `${nomes.slice(0, -1).join(', ')} e ${nomes[nomes.length - 1]}`;
	const um = [...emFalta.values()].every((n) => n === 1);
	const sujeito = nomes.length === 1 ? `${lista} tem` : `${lista} têm`;
	return um
		? `${sujeito} um jogo disputado que ainda não tem o boletim oficial publicado pela associação. Sem boletim não há Mérito, e por isso ${nomes.length === 1 ? 'aparece' : 'aparecem'} aqui com um jogo a menos.`
		: `${sujeito} jogos disputados que ainda não têm o boletim oficial publicado pela associação. Sem boletim não há Mérito, e por isso ${nomes.length === 1 ? 'aparece' : 'aparecem'} aqui com menos jogos do que ${nomes.length === 1 ? 'fez' : 'fizeram'}.`;
}
