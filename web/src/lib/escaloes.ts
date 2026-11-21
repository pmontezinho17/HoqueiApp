/**
 * A ordem dos escalões, do mais novo para o mais velho.
 *
 * É a ordem por que a modalidade fala deles, e tem de ser a mesma nos chips de filtro e
 * nos blocos da lista — estavam em sítios diferentes e por isso divergiam. Vive aqui para
 * só haver uma.
 *
 * Um escalão que não esteja nesta lista vai para o fim, por ordem alfabética, em vez de
 * desaparecer ou de se enfiar a meio: a fonte pode inventar um nome novo a meio da época.
 */
export const ORDEM = [
	'BAMBIS',
	'BENJAMINS',
	'ESCOLARES',
	'SUB-13',
	'SUB-15',
	'SUB-17',
	'SUB-19',
	'SUB-23',
	'SENIORES MASCULINOS',
	// As divisões nacionais a seguir aos seniores da APL, e de cima para baixo: aqui a ordem
	// "do mais novo para o mais velho" não tem sentido nenhum, e quem lê uma lista de
	// divisões espera a 1.ª antes da 2.ª.
	'1.ª DIVISÃO',
	// **O Feminino logo a seguir ao Placard**, pedido do dono a 21/11/2026: é o campeonato
	// principal das mulheres, e lê-se ao lado do dos homens e não depois da 3.ª divisão.
	'SENIORES FEMININOS',
	'2.ª DIVISÃO',
	'3.ª DIVISÃO',
	'TORNEIOS PARTICULARES'
] as const;

const posicao = (cat: string) => {
	const i = ORDEM.indexOf(cat as (typeof ORDEM)[number]);
	return i < 0 ? ORDEM.length : i;
};

/** Comparador para `sort`, pela ordem acima e depois alfabético. */
export const porEscalao = (a: string, b: string) =>
	posicao(a) - posicao(b) || a.localeCompare(b, 'pt');

/** O lugar de uma zona no país, de cima para baixo. */
const GEOGRAFIA = ['NORTE', 'CENTRO', 'SUL'];
const lugar = (serie: string) => {
	const i = GEOGRAFIA.indexOf(serie.trim().split(/\s+/)[0]?.toUpperCase() ?? '');
	return i < 0 ? GEOGRAFIA.length : i;
};

/**
 * Comparador de séries: **as zonas de norte para sul**, e o resto por ordem alfabética.
 *
 * Pedido do dono a 21/11/2026, com o Feminino e os Sub-23: por ordem alfabética as zonas vinham
 * *Centro, Norte, Sul*, o que nas divisões não se notava (*Norte A, Norte B, Sul A, Sul B*). As
 * séries da APL (*A, B, C*) não são zonas e ficam como estavam.
 */
export const porSerie = (a: string, b: string) => lugar(a) - lugar(b) || a.localeCompare(b, 'pt');
