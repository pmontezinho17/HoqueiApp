<script lang="ts">
	import { rolarSoSePreciso } from '$lib/rolar';
	import AdicionarCalendario from '$lib/AdicionarCalendario.svelte';
	import { APP_NOME } from '$lib/sitio';
	import RotuloCalculada from '$lib/RotuloCalculada.svelte';
	import { classificacaoDaEquipa, COLUNAS, tabelasDe } from '$lib/classificacao';
	import Escolha from '$lib/Escolha.svelte';
	import TopoFixo from '$lib/TopoFixo.svelte';
	import Faixa from '$lib/Faixa.svelte';
	import CalendarioMes from '$lib/CalendarioMes.svelte';
	import ChapeuMerito from '$lib/ChapeuMerito.svelte';
	import LegendaMerito from '$lib/LegendaMerito.svelte';
	import RegrasMerito from '$lib/RegrasMerito.svelte';
	import TabelaMerito from '$lib/TabelaMerito.svelte';
	import { equipasSemBoletim } from '$lib/semBoletim';
	import Emblema from '$lib/Emblema.svelte';
	import FormaRecente from '$lib/FormaRecente.svelte';
	import LinhaJogo from '$lib/LinhaJogo.svelte';
	import TabelaClassificacao from '$lib/TabelaClassificacao.svelte';
	import { favoritos } from '$lib/favoritos.svelte';
	import { nomeProprio, porQuando } from '$lib/formato';
	import { provaActual } from '$lib/provas';
	import { caminhoEquipa } from '$lib/slug';
	import { disputado, type Jogo, type JogoAgenda, type TotaisJogador } from '$lib/tipos';
	import { meritoPorJogo } from '$lib/meritoDoJogo';
	import { afterNavigate } from '$app/navigation';
	import { guardarNoEndereco } from '$lib/endereco';
	import Separadores from '$lib/Separadores.svelte';
	import { untrack } from 'svelte';
	import { page } from '$app/state';
	import { diaDeLisboa } from '$lib/dia';

	let { data } = $props();

	/**
	 * O Calendário tem separador próprio desde 31/10/2026. Até aí era uma segunda vista dentro dos
	 * Jogos, escolhida numa lista, e o dono deu por isso: *"atualmente encontra-se escondida
	 * dentro da tab jogos, e só quem sabe (e que tenho a certeza de que são poucos) é que acede"*.
	 * Ver o mês inteiro de uma equipa — e subscrevê-lo no telefone — não devia depender de
	 * descobrir uma lista. Fica entre os Jogos e a Classificação porque é outra forma de ver os
	 * mesmos jogos, e assim um arrasto passa de uma para a outra.
	 */
	type Aba = 'resumo' | 'jogos' | 'calendario' | 'classificacao' | 'plantel';
	const ABAS: Aba[] = ['resumo', 'jogos', 'calendario', 'classificacao', 'plantel'];

	/**
	 * A aba vive no endereço.
	 *
	 * Ganham-se duas coisas com isso. Uma é poder partilhar a classificação de uma equipa
	 * em vez de "abre a página e toca na terceira aba". A outra é o guia poder conduzir:
	 * os passos dele são endereços, e um endereço abre a aba certa sem o guia precisar de
	 * tocar no estado interno desta página.
	 */
	let aba = $state<Aba>('resumo');

	// **Só o endereço manda aqui**, e a aba lê-se sem dependência. Desde que o endereço passou a
	// guardar a aba com um `goto` (ver `lib/endereco.ts`), o `page.url` traz a aba anterior até
	// a navegação acabar — e com a `aba` lida também, um toque em Jogos voltava a Resumo.
	$effect(() => {
		let a = page.url.searchParams.get('aba');
		// Os endereços de antes do separador próprio — partilhados, ou num ecrã inicial —
		// diziam `?aba=jogos&vista=calendario`, e continuam a abrir o calendário.
		if (a === 'jogos' && page.url.searchParams.get('vista') === 'calendario') a = 'calendario';
		untrack(() => {
			if (a && ABAS.includes(a as Aba) && a !== aba) aba = a as Aba;
		});
	});

	/**
	 * O endereço acompanha a aba, mas só depois de o router estar pronto.
	 *
	 * Mexer no endereço antes disso atira "Cannot call replaceState(...) before router is
	 * initialized" e parte a página inteira — já aconteceu na lista de jogos, e a defesa é
	 * a mesma: esperar pelo `afterNavigate`.
	 */
	let routerPronto = $state(false);
	afterNavigate(() => (routerPronto = true));
	$effect(() => {
		if (!routerPronto) return;
		const u = new URL(location.href);
		if (u.searchParams.get('aba') === aba && !u.searchParams.has('vista')) return;
		u.searchParams.set('aba', aba);
		u.searchParams.delete('vista');
		void guardarNoEndereco(u);
	});
	/** '' = todas. A lista de jogos e o plantel permitem todas; a classificação não. */
	let provaJogos = $state('');
	let provaPlantel = $state('');
	let tabelaEscolhida = $state('');
	let completa = $state(false);

	const hoje = diaDeLisboa();
	const segue = $derived(favoritos.segue(data.equipa, data.categoria));

	/** Todos os jogos da equipa, de todas as provas do escalão. */
	const jogos = $derived(
		porQuando(
			data.provas
				.flatMap((p) => p.dados.jogos)
				.filter((j: Jogo) => j.casa === data.equipa || j.fora === data.equipa)
		)
	);
	const proximos = $derived(jogos.filter((j: Jogo) => !disputado(j) && (j.data ?? '') >= hoje));
	const anteriores = $derived([...jogos.filter(disputado)].reverse());

	/** A série tanto vem no nome da competição (`- SERIE C`, já tratado no índice) como no
	 *  nome do grupo da classificação (`SERIE A`). */
	const serieDe = (nome: string | null) =>
		nome ? ` · ${nome.replace(/^S[EÉ]RIE\s+/i, 'Série ')}` : '';

	/** As provas do escalão em que a equipa entra, já com o que cada aba precisa. */
	const provas = $derived(
		data.provas.map((p) => {
			const c = p.dados.competicao;
			return {
				id: p.id,
				rotulo: `${c.grupo_nome ?? c.nome}${c.serie ? ` · Série ${c.serie}` : ''}`,
				grupoId: c.grupo_id ?? String(c.id),
				jogos: p.dados.jogos.filter((j) => j.casa === data.equipa || j.fora === data.equipa),
				ids: new Set(p.dados.jogos.map((j) => j.id)),
				classificacao: tabelasDe(p.dados).grupos,
				calculada: tabelasDe(p.dados).calculada,
				quadro: p.quadro,
				merito: p.merito,
				// com o calendário inteiro da prova, e não só os jogos desta equipa: a conta
				// confere que cada boletim em falta tira um jogo a duas equipas
				emFalta: equipasSemBoletim(p.dados.jogos, p.merito)
			};
		})
	);
	/** A prova a decorrer — o defeito da classificação. Ver `$lib/provas.ts`. */
	const actual = $derived(provaActual(provas));

	/** O plantel precisa de um defeito próprio: a prova a decorrer pode ainda não ter um
	 *  único jogo jogado, e então o plantel abria vazio com o do torneio de abertura ali ao
	 *  lado. Escolhe-se a mais actual **de entre as que têm fichas**. */
	const actualComFichas = $derived(
		provaActual(provas.filter((p) => p.quadro?.jogadores.some((j) => j.equipa === data.equipa)))
	);

	/** Assistências por equipa, somadas das fichas. `null` quando a prova não tem fichas
	 *  publicadas: sem isto, uma equipa sem dados somava zero e lia-se como pior do que é. */
	const assistencias = (quadro: { jogadores: TotaisJogador[] } | null) => {
		if (!quadro?.jogadores.length) return null;
		const m = new Map<string, number>();
		for (const j of quadro.jogadores) m.set(j.equipa, (m.get(j.equipa) ?? 0) + j.assistencias);
		return m;
	};

	/**
	 * As provas em que esta equipa tem **Mérito** — a classificação dos Escolares e dos
	 * Benjamins, pelo Artigo 92.º.
	 *
	 * ## Porque é que isto teve de ser acrescentado
	 *
	 * Este separador construía-se **só** a partir da tabela de pontos, e nestes dois escalões
	 * não há tabela de pontos: a fonte não publica nenhuma e nós deixámos de a calcular a
	 * 10/10/2026, quando o Mérito entrou — e com razão, porque é o Mérito que o regulamento
	 * manda usar aqui, e duas classificações para a mesma prova seriam duas verdades.
	 *
	 * O que ninguém reparou é que o ecrã da **competição** passou a mostrar o Mérito e o ecrã
	 * da **equipa** não. Resultado medido nos dados publicados: entre 07/10 e 10/10 a série A
	 * dos Benjamins tinha 8 linhas de classificação calculada; a partir de 10/10 às 19:14,
	 * zero — e desde então quem abrisse o HC Sintra / Benjamins lia *"Esta equipa não tem
	 * classificação publicada"*. Quatro dias no ar, encontrado pelo dono a 14/10 no telemóvel.
	 *
	 * **Eu próprio olhei para isto a 13/10 e dei-o por bom**, porque fui ver os dados e não o
	 * ecrã: as tabelas calculadas estarem vazias era de facto o comportamento desenhado, e
	 * concluí daí que não havia avaria. A pergunta certa não era "os dados estão como
	 * mandámos?" mas "o que é que aparece a quem abre a app?".
	 */
	const meritos = $derived(
		provas.filter((p) => p.merito?.linhas.some((l) => l.equipa === data.equipa))
	);

	/**
	 * Qual das três coisas este separador mostra. **A decisão vive no `$lib/classificacao.ts`**,
	 * e não aqui, para poder ser testada com os dados verdadeiros de todas as equipas sem montar
	 * ecrã nenhum — ver o comentário lá, e o `equipa-sem-classificacao.test.ts`. Foi dentro deste
	 * ficheiro que ela esteve errada quatro dias.
	 */
	const oQueMostrar = $derived(classificacaoDaEquipa(provas, data.equipa));

	/** As duas ressalvas do Mérito, somadas só das provas desta equipa. */
	const meritoPorConfirmar = $derived(
		meritos.reduce((s, p) => s + (p.merito?.linhas ?? []).reduce((x, l) => x + l.por_confirmar, 0), 0)
	);
	const meritoSemBoletim = $derived(
		meritos.reduce((s, p) => s + (p.merito?.jogos_sem_boletim ?? 0), 0)
	);

	/** Uma opção por tabela em que a equipa aparece. Sem "todas": séries diferentes não se
	 *  enfrentam, por isso uma tabela única não teria significado. */
	const tabelas = $derived(
		provas.flatMap((p) =>
			p.classificacao
				.filter((g) => g.linhas.some((l) => l.equipa === data.equipa))
				.map((g, i) => ({
					chave: `${p.id}:${g.nome ?? i}`,
					provaId: p.id,
					grupoId: p.grupoId,
					// a série tanto vem no nome da competição (`- SERIE C`) como no grupo (`SERIE A`)
					rotulo: `${p.rotulo}${p.rotulo.includes('Série') ? '' : serieDe(g.nome)}`,
					calculada: p.calculada,
					linhas: g.linhas,
					assist: assistencias(p.quadro)
				}))
		)
	);
	const tabela = $derived(tabelas.find((t) => t.chave === tabelaEscolhida) ?? tabelas[0]);
	// a mesma lista nos Jogos e no Plantel; `''` é "todas", e os ids vão como texto, que é
	// como o `<select>` os devolve
	const comTodas = $derived([
		{ valor: '', rotulo: 'Todas as competições' },
		...provas.map((p) => ({ valor: String(p.id), rotulo: p.rotulo }))
	]);

	/** Um só sítio a escolher os defeitos, e volta a correr quando se muda de equipa. */
	$effect(() => {
		void `${data.categoria}/${data.equipa}`;
		tabelaEscolhida = (tabelas.find((t) => t.provaId === actual) ?? tabelas[0])?.chave ?? '';
		provaPlantel = actualComFichas === null ? '' : String(actualComFichas);
		provaJogos = '';
	});

	const filtrar = (lista: Jogo[]) => {
		if (!provaJogos) return lista;
		const p = provas.find((x) => String(x.id) === provaJogos);
		return p ? lista.filter((j) => p.ids.has(j.id)) : lista;
	};
	const proximosFiltrados = $derived(filtrar(proximos));
	const anterioresFiltrados = $derived(filtrar(anteriores));

	/** Plantel: quem alinhou. **Por prova, e não somado**, porque um atleta pode ter jogado
	 *  na equipa A no torneio de abertura e estar na B no campeonato — somar as provas
	 *  juntava-o às duas e dava um plantel que nunca existiu. */
	const agregar = (fonte: typeof provas) => {
		const por = new Map<string, TotaisJogador>();
		for (const p of fonte)
			for (const j of p.quadro?.jogadores ?? []) {
				if (j.equipa !== data.equipa) continue;
				const a = por.get(j.nome);
				if (!a) por.set(j.nome, { ...j });
				else {
					a.jogos += j.jogos; a.golos += j.golos;
					a.assistencias += j.assistencias; a.defesas += j.defesas;
					a.amarelos = (a.amarelos ?? 0) + (j.amarelos ?? 0);
					a.azuis = (a.azuis ?? 0) + (j.azuis ?? 0);
					a.vermelhos = (a.vermelhos ?? 0) + (j.vermelhos ?? 0);
				}
			}
		// por ordem alfabética: procura-se um atleta pelo nome, não pelo número de golos
		return [...por.values()].sort((a, b) => a.nome.localeCompare(b.nome, 'pt'));
	};
	const plantel = $derived(
		agregar(provaPlantel ? provas.filter((p) => String(p.id) === provaPlantel) : provas)
	);
	/** Os totais da época são de todas as provas — não seguem o filtro do plantel. */
	const plantelEpoca = $derived(agregar(provas));

	/** Recinto onde joga em casa: o mais frequente dos jogos em casa. */
	const recinto = $derived.by(() => {
		const c = new Map<string, number>();
		for (const j of jogos)
			if (j.casa === data.equipa && j.recinto) c.set(j.recinto, (c.get(j.recinto) ?? 0) + 1);
		return [...c].sort((a, b) => b[1] - a[1])[0]?.[0] ?? null;
	});

	const totais = $derived.by(() => {
		const d = jogos.filter(disputado);
		let gm = 0, gs = 0;
		for (const j of d) {
			const casa = j.casa === data.equipa;
			gm += (casa ? j.golos_casa : j.golos_fora) ?? 0;
			gs += (casa ? j.golos_fora : j.golos_casa) ?? 0;
		}
		return { jogos: d.length, gm, gs, assistencias: plantelEpoca.reduce((n, p) => n + p.assistencias, 0) };
	});

	const meritoDosJogos = $derived(meritoPorJogo(data.agenda as JogoAgenda[]));
	const paraAgenda = (j: Jogo) => ({
		id: j.id, data: j.data ?? '', hora: j.hora ? j.hora.slice(0, 5) : null,
		casa: j.casa, fora: j.fora, gc: j.golos_casa, gf: j.golos_fora,
		recinto: j.recinto, comp: data.provas[0]?.id ?? 0, prova: '', cat: data.categoria,
		jornada: j.jornada,
		merito: j.id !== null ? meritoDosJogos.get(j.id) : undefined
	});
	const destaque = (e: string) => e === data.equipa;
</script>

<svelte:head><title>{data.equipa} {data.categoria} — {APP_NOME}</title></svelte:head>

<TopoFixo>
	<header class="topo">
		<Emblema equipa={data.equipa} src={data.emblemas[data.equipa]} tamanho={40} />
		<div class="quem">
			<h1>{data.equipa}</h1>
			<p class="escalao">{data.categoria}</p>
		</div>
		<button
			class="seguir" class:activo={segue}
			onclick={() => favoritos.alternar(data.equipa, data.categoria, data.provas.map((p) => p.id))}
		>{segue ? '✓ A seguir' : '+ Seguir'}</button>
	</header>

	<div class="barra">
		<Separadores activo={aba} escolher={(v) => (aba = v)} guia="equipa-abas" separadores={[
			{ valor: 'resumo', rotulo: 'Resumo', icone: 'clube' },
			{ valor: 'jogos', rotulo: 'Jogos', icone: 'jogos' },
		{ valor: 'calendario', rotulo: 'Calendário', icone: 'data' },
			{ valor: 'classificacao', rotulo: 'Classificação', icone: 'tabela' },
			{ valor: 'plantel', rotulo: 'Plantel', icone: 'equipas' }
		]} />
	</div>
</TopoFixo>

<!-- Arrastar para o lado muda de separador, como na ficha de jogo e na competição. Nas pontas
     não passa ao menu vizinho: uma equipa está dentro de um menu — ver a `lib/Faixa.svelte`. -->
<Faixa itens={ABAS} bind:escolhido={aba}>
	{#snippet pagina(a)}
		{#if a === 'resumo'}
			<FormaRecente {jogos} equipa={data.equipa} emblemas={data.emblemas} />

			{#if proximos.length}
				<p class="rotulo">Próximo jogo</p>
				<LinhaJogo jogo={paraAgenda(proximos[0])} emblemas={data.emblemas} seguida={destaque} comData />
			{/if}
			{#if anteriores.length}
				<p class="rotulo">Último resultado</p>
				<LinhaJogo jogo={paraAgenda(anteriores[0])} emblemas={data.emblemas} seguida={destaque} comData />
			{/if}

			<p class="rotulo">Esta época</p>
			<dl class="numeros">
				<dt>Jogos</dt><dd>{totais.jogos}</dd>
				<dt>Golos marcados</dt><dd>{totais.gm}</dd>
				<dt>Golos sofridos</dt><dd>{totais.gs}</dd>
				<dt>Assistências</dt><dd>{totais.assistencias}</dd>
				{#if recinto}<dt>Joga em casa</dt><dd class="txt">{recinto}</dd>{/if}
			</dl>
		{:else if a === 'jogos'}
			{#if provas.length > 1}
				<div class="controlos">
					<Escolha rotulo="Competição" bind:valor={provaJogos} opcoes={comTodas} />
				</div>
			{/if}
			{#if proximosFiltrados.length}
				<p class="rotulo">Por disputar</p>
				{#each proximosFiltrados as j (j.id ?? `${j.casa}${j.fora}`)}
					<LinhaJogo jogo={paraAgenda(j)} emblemas={data.emblemas} seguida={destaque} comData />
				{/each}
			{/if}
			{#if anterioresFiltrados.length}
				<p class="rotulo">Resultados</p>
				{#each anterioresFiltrados as j (j.id ?? `${j.casa}${j.fora}`)}
					<LinhaJogo jogo={paraAgenda(j)} emblemas={data.emblemas} seguida={destaque} comData />
				{/each}
			{/if}
			{#if proximosFiltrados.length + anterioresFiltrados.length === 0}
				<p class="vazio">Sem jogos nesta competição.</p>
			{/if}
		{:else if a === 'calendario'}
			<!-- sem filtro: o calendário mostra o mês da equipa inteiro, de todas as provas -->
			<CalendarioMes {jogos} equipa={data.equipa} emblemas={data.emblemas} />
			<div class="subscrever" data-guia="equipa-calendario">
				<AdicionarCalendario
					equipa={data.equipa} categoria={data.categoria} {jogos}
					recintos={data.recintos} inq={data.inq} />
			</div>
		{:else if a === 'classificacao' && oQueMostrar === 'merito'}
			<!-- Nos Escolares e nos Benjamins a classificação **é** o Mérito. Uma tabela por série em
			     que esta equipa entra, como no ecrã da competição, e as mesmas três notas à volta: o
			     chapéu em cima porque não se pode esconder, as regras e a legenda em baixo. -->
			<ChapeuMerito />
			{#each meritos as p (p.id)}
				<section>
					{#if meritos.length > 1}<p class="rotulo">{p.rotulo}</p>{/if}
					<TabelaMerito
						linhas={p.merito!.linhas}
						emblemas={data.emblemas}
						categoria={data.categoria}
						{destaque}
						emFalta={p.emFalta}
					/>
				</section>
			{/each}
			<RegrasMerito />
			<LegendaMerito porConfirmar={meritoPorConfirmar} semBoletim={meritoSemBoletim} />
		{:else if a === 'classificacao'}
			{#if tabelas.length === 0}
				<p class="vazio">Esta equipa não tem classificação publicada.</p>
			{:else}
				<!-- sem "todas as competições", de propósito: séries diferentes não se enfrentam e
				     uma tabela fundida compararia adversários disjuntos -->
				<div class="controlos">
					{#if tabelas.length > 1}
						<Escolha rotulo="Competição" bind:valor={tabelaEscolhida}
							opcoes={tabelas.map((t) => ({ valor: t.chave, rotulo: t.rotulo }))} />
					{/if}
					<Escolha rotulo="Colunas da tabela" bind:valor={completa} opcoes={COLUNAS} />
				</div>
				<!-- o nome da prova por cima da tabela, sempre: a meia largura a lista corta-o -->
				<p class="rotulo">{tabela.rotulo}</p>
				<TabelaClassificacao
					linhas={tabela.linhas} emblemas={data.emblemas} categoria={data.categoria}
					{completa} destaque={(e) => e === data.equipa} assistencias={tabela.assist} />
				<a class="verProva" href={`/competicoes/${tabela.grupoId}`}>Ver a competição ›</a>
				{#if tabela?.calculada}<RotuloCalculada />{/if}
			{/if}
		{:else}
			<!-- com filtro **e** com "todas": o plantel de uma prova é o que responde a "quem joga
			     aqui agora"; o agregado continua a servir para os totais da época -->
			{#if provas.length > 1}
				<div class="controlos">
					<Escolha rotulo="Competição" bind:valor={provaPlantel} opcoes={comTodas} />
				</div>
			{/if}
			{#if plantel.length === 0}
				<p class="vazio">Ainda não há fichas de jogo publicadas para esta equipa nesta prova.</p>
			{:else}
				<!-- tabela com cabeçalho: antes eram colunas sem nome e desalinhadas, porque
				     cada célula só aparecia quando o valor não era zero -->
				<div class="rolo" use:rolarSoSePreciso>
					<table class="plantel">
						<thead>
							<tr>
								<th class="nome" scope="col">Jogador</th>
								<th scope="col"><abbr title="Jogos">J</abbr></th>
								<th scope="col"><abbr title="Golos">G</abbr></th>
								<th scope="col"><abbr title="Assistências">A</abbr></th>
								<th scope="col"><abbr title="Defesas de penálti e de livre direto">D</abbr></th>
								<th scope="col"><span class="cartao am" aria-hidden="true"></span><span class="sr">Cartões amarelos</span></th>
								<th scope="col"><span class="cartao az" aria-hidden="true"></span><span class="sr">Cartões azuis</span></th>
								<th scope="col"><span class="cartao vm" aria-hidden="true"></span><span class="sr">Cartões vermelhos</span></th>
							</tr>
						</thead>
						<tbody>
							{#each plantel as j (j.nome)}
								<tr>
									<th class="nome" scope="row">{nomeProprio(j.nome)}</th>
									<td>{j.jogos}</td>
									<td class:marcou={j.golos > 0}>{j.golos || '–'}</td>
									<td>{j.assistencias || '–'}</td>
									<td>{j.defesas || '–'}</td>
									<td>{j.amarelos || '–'}</td>
									<td>{j.azuis || '–'}</td>
									<td>{j.vermelhos || '–'}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
				<p class="nota">
					{provaPlantel
						? 'Desta prova, a partir das fichas de jogo publicadas.'
						: 'Somado entre as provas do escalão — um atleta que tenha mudado de equipa entre provas aparece aqui com os dois períodos juntos.'}
					{#if plantel.some((j) => j.defesas > 0)}
						<b>D</b> são as defesas de penálti e de livre direto, as únicas que a mesa regista.
					{/if}
				</p>
			{/if}
		{/if}
	{/snippet}
</Faixa>

<style>
	.topo { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 0.9rem; }
	.quem { flex: 1; min-width: 0; }
	h1 { font-size: 1rem; margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
	.escalao { font-size: 0.66rem; color: var(--acento); margin: 0.1rem 0 0; letter-spacing: 0.04em; }
	.seguir { min-height: 44px; padding: 0.3rem 0.7rem; font-size: 0.72rem; cursor: pointer;
		white-space: nowrap; border-radius: 999px; border: 1px solid var(--borda);
		background: none; color: var(--suave); }
	.seguir.activo { border-color: var(--acento); color: var(--acento); font-weight: 600; }

	/* de ponta a ponta, como na ficha de jogo e na competição — ver o `lib/Separadores.svelte` */
	.barra { margin: 0 -0.9rem; }

	.subscrever { display: flex; justify-content: center; margin-top: 0.9rem; }

	/* Meia largura cada, mesmo quando só há uma — como na competição. O desenho de cada lista
	   vive no `lib/Escolha.svelte`. */
	.controlos { display: flex; gap: var(--e-2); margin-bottom: 0.8rem; }
	.controlos > :global(label) { max-width: calc(50% - var(--e-2) / 2); }

	.rotulo { font-size: 0.64rem; text-transform: uppercase; letter-spacing: 0.06em;
		color: var(--suave); margin: 0.9rem 0 0.3rem; }
	.numeros { display: grid; grid-template-columns: 1fr auto; gap: 0; font-size: 0.78rem; margin: 0; }
	.numeros dt { color: var(--suave); padding: 0.35rem 0; border-bottom: 1px solid var(--borda); }
	.numeros dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums;
		padding: 0.35rem 0; border-bottom: 1px solid var(--borda); }
	.numeros dd.txt { font-size: 0.72rem; }

	.verProva { display: inline-block; margin-top: 0.7rem; font-size: 0.74rem;
		color: var(--acento); text-decoration: none; }

	.rolo { overflow-x: auto; -webkit-overflow-scrolling: touch; }
	/* `separate` e não `collapse`: no Safari, uma célula `position: sticky` dentro de uma
	   tabela com `border-collapse: collapse` perde as bordas ao rolar — o fundo acompanha a
	   célula fixa mas as bordas colapsadas ficam com o conteúdo. As nossas bordas já estão
	   nas células (`border-top`), por isso o resultado desenhado é o mesmo.
	   https://bugs.webkit.org/show_bug.cgi?id=128486 */
	.plantel { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 0.76rem;
		font-variant-numeric: tabular-nums; }
	.plantel th, .plantel td { padding: 0.4rem 0.25rem; text-align: right; white-space: nowrap; }
	.plantel thead th { font-size: 0.64rem; color: var(--suave); font-weight: 600;
		border-bottom: 1px solid var(--borda); }
	.plantel .nome { text-align: left; width: 100%; font-weight: 400; font-size: 0.8rem;
		position: sticky; left: 0; background: var(--fundo); }
	.plantel tbody tr + tr th, .plantel tbody tr + tr td { border-top: 1px solid var(--borda); }
	.plantel td { color: var(--suave); }
	.plantel .marcou { color: var(--acento); font-weight: 700; }
	abbr { text-decoration: none; }
	/* os cartões identificam-se pela cor, como na fonte; o nome vai no cabeçalho para
	   quem usa leitor de ecrã */
	.cartao { display: inline-block; width: 8px; height: 11px; border-radius: 2px;
		vertical-align: -1px; }
	.cartao.am { background: #e6b800; }
	.cartao.az { background: #2f6fd0; }
	.cartao.vm { background: #c0392b; }
	.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
	.nota { color: var(--suave); font-size: 0.68rem; margin-top: 0.6rem; }
	.vazio { color: var(--suave); font-size: 0.82rem; }
</style>
