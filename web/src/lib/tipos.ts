// Espelha o contrato em docs/02-arquitetura-e-stack.md.

import type { Inquilino } from './inquilinos';

/**
 * `inq` **não vem nos ficheiros**: é a app que o põe ao juntar as fontes (`fontes.ts`), e só nas
 * linhas da FPP. Uma linha sem ele é da APL — que é o que todos os ficheiros publicados até
 * 17/11/2026 são, e o que um telemóvel com uma app antiga continua a ler.
 */
interface DeUmaFonte { inq?: Inquilino; }

export interface Competicao extends DeUmaFonte {
	id: number; nome: string; categoria: string;
	/** séries da mesma prova partilham `grupo_id`; `serie` é null em prova de série única */
	grupo_id?: string; grupo_nome?: string; serie?: string | null;
}
export interface Equipa { id: number; nome: string; logo: string | null; }

export interface Jogo {
	id: number | null;
	numero: string | null;
	grupo: string | null;
	jornada: string;
	data: string | null;
	hora: string | null;
	casa: string;
	fora: string;
	golos_casa: number | null;
	golos_fora: number | null;
	recinto: string | null;
}

export interface LinhaClassificacao {
	posicao: number; equipa: string;
	jogos: number; vitorias: number; empates: number; derrotas: number;
	golos_marcados: number; golos_sofridos: number; diferenca: number;
	racio: number | null; pontos: number;
}
export interface GrupoClassificacao { nome: string | null; linhas: LinhaClassificacao[]; }

export interface EventoJogo {
	ordem: number;
	tipo: 'golo' | 'falta_equipa' | 'cartao' | 'desconto_tempo' | 'penalti_falhado'
		| 'livre_direto_falhado' | 'inicio_parte' | 'fim_parte' | 'fim_jogo'
		| 'por_iniciar' | 'desconhecido';
	relogio: string | null;
	parte: number | null;
	minuto: number | null;
	equipa: string | null;
	jogador: string | null;
	assistencia: string | null;
	variante: string | null;
	numero: number | null;
	golos_casa: number | null;
	golos_fora: number | null;
	texto: string;
}

export interface LinhaJogador {
	numero: string | null; nome: string; titular: boolean;
	golos: number | null; assistencias: number | null; defesas: number | null;
	penalidades: string | null; livres_diretos: string | null;
	cartoes_amarelos: number; cartoes_azuis: number; cartoes_vermelhos: number;
	papel: string | null;
}
export interface EquipaFicha { nome: string; jogadores: LinhaJogador[]; }

export interface Parcial { nome: string; casa: number | null; fora: number | null; }

/**
 * O boletim oficial de jogo. **`null` é o caso normal**, não a excepção: só aparece minutos
 * depois do apito final e nunca aparece nos escalões de formação.
 */
export interface Boletim {
	oficiais: Record<string, string>;
	parciais: Parcial[];
	faltas_casa: number[];
	faltas_fora: number[];
	inicio: string[];
	termo: string[];
	capitao_casa: string | null;
	capitao_fora: string | null;
}

/** Um atleta na grelha do boletim, como o `em_pista.py` a publica. */
export interface AtletaEmPista {
	numero: string | null;
	nome: string;
	gr: boolean;
	/** a letra da mesa em cada um dos quatro períodos: "X" jogou, "J" entrou a meio, "" não */
	marcas: string[];
	/** os golos em cada período, da cronologia; `null` num jogo sem as quatro partes de 8:00 */
	golos: number[] | null;
}
export interface EquipaEmPista { equipa: string; atletas: AtletaEmPista[]; }

export interface FichaJogo {
	id: number;
	competicao: string | null;
	competicao_id?: number;
	casa: string; fora: string;
	golos_casa: number | null; golos_fora: number | null;
	estado: string | null;
	data: string | null; hora: string | null; recinto: string | null;
	arbitros: string[];
	faltas: [number | null, number | null];
	equipas: EquipaFicha[];
	cronologia: EventoJogo[];
	boletim?: Boletim | null;
	/** o Mérito da Formação das duas equipas, só nos Encontros Distritais; `null` sem boletim */
	merito?: MeritoDaEquipa[] | null;
	/** quem esteve em pista em cada período, só onde há Mérito (07/11/2026); `null` sem boletim */
	em_pista?: EquipaEmPista[] | null;
	/** o que a fonte diz estar a acontecer: "1ª Parte (13:26)", "Intervalo", "Jogo Terminado" */
	situacao?: string | null;
	/** só num jogo a decorrer: "2ª Parte" ou "Intervalo", e o relógio quando há */
	periodo?: string | null;
	relogio?: string | null;
	/** presente e true quando o escalão é de formação e os nomes foram omitidos */
	individuais_omitidos?: boolean;
	/** contexto para as migalhas (W7.3) */
	categoria?: string; jornada?: string;
	grupo_id?: string; grupo_nome?: string; serie?: string | null;
}

export interface FicheiroCompeticao {
	competicao: Competicao;
	competicao_id: number;
	temporada_id: number;
	equipas: Equipa[];
	jogos: Jogo[];
	classificacao: GrupoClassificacao[];
	/** A tabela que **nós** calculamos, quando a fonte não publica nenhuma. Chave própria de
	 *  propósito — ver `$lib/classificacao.ts`. Opcional porque os ficheiros publicados antes
	 *  de 07/10/2026 não a têm, e um cliente novo pode ler um ficheiro antigo em cache. */
	classificacao_calculada?: GrupoClassificacao[];
}

/**
 * Mérito da Formação (Artigo 92.º do regulamento da APL) — ficheiro próprio, `/v1/.../merito/<id>.json`.
 *
 * Caminho novo e não uma chave no `comp/`: os telemóveis têm o `comp/` em cache e um campo
 * novo lá dentro só aparecia quando a cache caducasse. Um ficheiro à parte ou existe ou dá
 * 404, e o 404 é uma resposta honesta — "esta prova não tem Mérito".
 */
export interface LinhaMerito {
	posicao: number;
	equipa: string;
	jogos: number;
	/** soma dos atletas que entraram em jogo, somada ao longo da prova */
	participantes: number;
	bonificacao: number;
	/** negativa ou zero */
	penalizacao: number;
	pontos: number;
	/** pontos por jogo: as equipas não jogam todas o mesmo número de jogos */
	media: number;
	/** jogos onde há uma penalização que depende de algo que o boletim não mostra */
	por_confirmar: number;
}

/** Uma alínea do Artigo 92.º aplicada a uma equipa num jogo. */
export interface ParcelaMerito { regra: string; texto: string; pontos: number; }

/** O Mérito de uma equipa num jogo, tal como a ficha o traz. */
export interface MeritoDaEquipa {
	equipa: string;
	atletas: number;
	guardas_redes: number;
	participantes: number;
	completa: boolean;
	bonificacao: number;
	/** negativa ou zero */
	penalizacao: number;
	total: number;
	parcelas: ParcelaMerito[];
	/** o que o boletim não deixa confirmar, e por isso não está descontado */
	avisos: string[];
	/**
	 * As letras da grelha que não são o `X`, por letra — `{"J": 7}`. Só existe quando as há, e
	 * só nas fichas lidas depois de 29/10/2026. O `J` é uma substituição, e é o que põe a nota
	 * amarela no separador do Mérito. Ver `jogoComJ`.
	 */
	marcas_fora_do_x?: Record<string, number>;
	/**
	 * As regras em que o `J` pesa — `["4.1.4", "4.1.5"]` —, para a tabela as pintar de amarelo.
	 * Só nas equipas com `J`, e só nas fichas lidas desde 01/11/2026; vazia quando o `J` não
	 * mexeu em nada.
	 */
	regras_do_j?: string[];
}

/**
 * O Mérito de um jogo na agenda, para a linha das listas: `[bonificação, penalização]` de cada
 * equipa, ao mínimo porque a agenda traz ~800 jogos. Desde 27/10/2026 — uma agenda em cache de
 * antes disso não o tem, e a linha simplesmente não aparece.
 */
export interface ResumoMerito {
	casa: [number, number];
	fora: [number, number];
	por_confirmar?: boolean;
	/** o lado ou lados com um `J` na grelha, desde 01/11/2026: o total vai a amarelo */
	com_j?: ('casa' | 'fora')[];
}

/** Um jogo já disputado, visto de uma das equipas — ver `scraper/src/hoquei/prejogo.py`. */
export interface JogoDaForma {
	id: number;
	data: string;
	comp: number;
	prova: string;
	em_casa: boolean;
	adversario: string;
	marcados: number;
	sofridos: number;
}

/** Quantas vezes, em quantos jogos: `{ vezes: 4, de: 6 }` lê-se "4 de 6". */
export interface Vezes {
	vezes: number;
	de: number;
}

export interface EquipaAntesDoJogo {
	equipa: string;
	/** do mais recente para o mais antigo, até cinco */
	ultimos: JogoDaForma[];
	epoca: {
		jogos: number;
		vitorias: number;
		empates: number;
		derrotas: number;
		marcados: number;
		sofridos: number;
		sem_sofrer: number;
		sem_marcar: number;
	};
	/** o lugar na série em cada número, por jogo; vazio para quem ainda não jogou */
	lugares: Partial<Record<'vitorias' | 'marcados' | 'sofridos' | 'diferenca' | 'sem_sofrer', number>>;
	sequencias: {
		resultado: { tipo: 'V' | 'E' | 'D'; n: number } | null;
		sem_perder: number;
		sem_ganhar: number;
		a_marcar: number;
		a_sofrer: number;
		marcou_primeiro: Vezes;
		sofreu_primeiro: Vezes;
		ganhou_depois_de_marcar_primeiro: Vezes;
		ganhava_ao_intervalo: Vezes;
		perdia_ao_intervalo: Vezes;
	};
	/**
	 * Fase 2 (06/11/2026). Opcionais porque os ficheiros escritos antes dela não os têm, e o do
	 * site de testes pode ficar para trás até ao próximo clique no botão.
	 */
	periodos?: {
		/** jogos com relógio na ficha — o "de" dos quatro números */
		jogos: number;
		/** golos em cada quarto do tempo regulamentar, somados na época */
		marcados: [number, number, number, number];
		sofridos: [number, number, number, number];
		/** [partes, minutos de cada uma], o mais frequente: [2, 20] nos Sub-15 */
		formato: [number, number] | null;
	};
	disciplina?: {
		jogos: number;
		jogos_com_faltas: number;
		faltas: number;
		faltas_adversario: number;
		azuis: number;
		amarelos: number;
		vermelhos: number;
		/** [marcados, tentados] */
		penaltis: [number, number];
		penaltis_contra: [number, number];
		livres: [number, number];
		livres_contra: [number, number];
	};
	/** o treinador do último jogo, e o que a equipa fez com ele esta época */
	treinador?: { nome: string; jogos: number; vitorias: number; empates: number; derrotas: number } | null;
}

/** `prejogo/<id>.json`: o que se sabe de um jogo por disputar (#11). */
export interface Prejogo {
	id: number;
	/** quantas equipas da série já jogaram — o "de" dos lugares */
	na_serie: number;
	casa: EquipaAntesDoJogo;
	fora: EquipaAntesDoJogo;
	/** os jogos entre as duas nesta época, vistos da equipa da casa deste jogo */
	confrontos: JogoDaForma[];
	/** os dois treinadores frente a frente esta época, em qualquer escalão, do lado do da casa */
	treinadores?: { jogos: number; vitorias: number; empates: number; derrotas: number } | null;
}

export interface FicheiroMerito {
	competicao_id: number;
	nome: string;
	jogos_lidos: number;
	/** jogos disputados cujo boletim a fonte não publicou: a tabela está incompleta assim */
	jogos_sem_boletim: number;
	linhas: LinhaMerito[];
}

export interface IndiceCompeticoes { temporada: number; competicoes: Competicao[]; }

/** Linha da agenda transversal: campos ao mínimo, porque são ~800 numa só resposta. */
export interface JogoAgenda extends DeUmaFonte {
	id: number | null;
	data: string;
	hora: string | null;
	casa: string; fora: string;
	gc: number | null; gf: number | null;
	recinto: string | null;
	comp: number; prova: string; cat: string;
	/** posto pela ronda ao vivo. Só vale dentro da janela de horas do jogo — ver `emCurso()`. */
	ao_vivo?: boolean;
	/** também postos pela ronda ao vivo, e apagados quando o jogo fecha: o minuto do jogo
	 *  na própria lista, para se saber se vale a pena entrar. Ao intervalo não há `relogio`
	 *  e é a `situacao` que o diz. */
	periodo?: string | null;
	relogio?: string | null;
	situacao?: string | null;
	/** há ficha publicada para um jogo ainda por disputar: dá os convocados */
	tem_ficha?: boolean;
	/** o Mérito do jogo, só nos jogos disputados dos Encontros Distritais com boletim */
	merito?: ResumoMerito;
	grupo_id?: string; grupo_nome?: string; serie?: string | null;
	/** desde 04/11/2026; as agendas de antes não a têm, e os torneios podem vir sem ela */
	jornada?: string | null;
}
export interface Agenda { jogos: JogoAgenda[]; }

export interface EquipaIndice extends DeUmaFonte { equipa: string; categoria: string; competicoes: number[]; }
export interface IndiceEquipas { equipas: EquipaIndice[]; }

/** Seguir é por clube **e** escalão: quem segue os sub-15 não quer os seniores. */
export interface Favorito { equipa: string; categoria: string; competicoes: number[]; }

export interface TotaisJogador {
	nome: string; equipa: string; jogos: number;
	golos: number; assistencias: number; defesas: number; pontos: number;
	numero?: string | null;
	amarelos?: number; azuis?: number; vermelhos?: number;
}
export interface Quadro {
	competicao_id: number;
	jogos_considerados: number;
	jogadores: TotaisJogador[];
	/** alguém defendeu alguma coisa nesta prova? (só penáltis e livres directos — `guardaRedes.ts`) */
	tem_defesas: boolean;
	/** por equipa, os penáltis e livres directos que sofreu e os que defendeu; desde 02/12/2026 */
	defesas_por_equipa?: { equipa: string; contra: number; defendidos: number }[];
}

export interface Meta {
	generated_at: string;
	tenant: string;
	competicoes: number;
	jogos: number;
	fichas_publicadas: number;
	fonte: string;
}

export const disputado = (j: Jogo): boolean =>
	j.golos_casa !== null && j.golos_fora !== null;
