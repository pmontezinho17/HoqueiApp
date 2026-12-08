<script lang="ts">
	import { nomeProprio } from '$lib/formato';
	import Bola from './Bola.svelte';
	import { linhaDoTempo, temposDaCronologia } from './cronologia';
	import { defesaNaCronologia, guardaRedesDoEvento } from './guardaRedes';
	import type { EventoJogo } from './tipos';

	let {
		eventos, casa, fora, omitidos
	}: { eventos: EventoJogo[]; casa: string; fora: string; omitidos: boolean } = $props();

	/**
	 * Do mais recente para o mais antigo, com o nome de cada parte por cima dos acontecimentos
	 * dela — a decisão vive no `linhaDoTempo`, onde se testa com as fichas publicadas.
	 *
	 * A fonte dá-os por ordem de jogo, e era assim que os mostrávamos — o que obriga a
	 * rolar até ao fim para ver o que acabou de acontecer. Num jogo a decorrer é o
	 * contrário do que se quer: o golo de agora tem de estar onde o polegar já está.
	 */
	const linhas = $derived(linhaDoTempo(eventos));

	/** O relógio da parte, decrescente, como na ficha da APL — ver `cronologia.ts`. */
	const tempos = $derived(temposDaCronologia(eventos));

	const ICONE: Record<string, string> = {
		falta_equipa: '✋', desconto_tempo: '⏱',
		penalti_falhado: '✕', livre_direto_falhado: '✕'
	};
	/** A cor do cartão é a informação — um rectângulo preto não distingue azul de vermelho. */
	const COR_CARTAO: Record<string, string> = {
		amarelo: '#eab308', azul: '#2563eb', vermelho: '#dc2626'
	};

	function descricao(e: EventoJogo): string {
		if (e.tipo === 'golo') {
			const v = e.variante === 'livre_direto' ? 'Golo de livre direto'
				: e.variante === 'penalti' ? 'Golo de penálti' : 'Golo';
			return v;
		}
		if (e.tipo === 'cartao') return `Cartão ${e.variante}${e.numero ? ` (${e.numero}º)` : ''}`;
		if (e.tipo === 'falta_equipa') return `Falta ${e.numero}`;
		if (e.tipo === 'desconto_tempo') return 'Desconto de tempo';
		// "falhado" sozinho lia-se como um remate para fora, mesmo quando o guarda-redes o
		// defendeu — e a defesa é a única que a mesa regista (`guardaRedes.ts`)
		const defendido = guardaRedesDoEvento(e) !== null;
		if (e.tipo === 'penalti_falhado') return defendido ? 'Penálti defendido' : 'Penálti falhado';
		if (e.tipo === 'livre_direto_falhado') return defendido ? 'Livre direto defendido' : 'Livre direto falhado';
		return e.texto;
	}

	// de que lado cai o evento. Sem equipa (ou equipa desconhecida) fica ao centro. Um penálti
	// defendido cai do lado do guarda-redes — ver `defesaNaCronologia`.
	const lado = (e: EventoJogo) => {
		const d = defesaNaCronologia(e, casa, fora);
		if (d) return d.lado;
		return e.equipa === casa ? 'casa' : e.equipa === fora ? 'fora' : null;
	};
</script>

<!-- o que se escreve de um lado: num penálti defendido, o guarda-redes em destaque e quem bateu por
     baixo; em tudo o resto, quem fez e quem assistiu -->
{#snippet conteudo(e: EventoJogo)}
	{@const d = defesaNaCronologia(e, casa, fora)}
	{#if d}
		<span class="que">{d.que}</span>
		<span class="quem">{nomeProprio(d.guardaRedes)}</span>
		{#if d.batedor}<span class="assist">batido por {nomeProprio(d.batedor)}</span>{/if}
	{:else}
		<span class="que">{descricao(e)}</span>
		{#if e.jogador}<span class="quem">{nomeProprio(e.jogador)}</span>{/if}
		{#if e.assistencia}<span class="assist">assist. {nomeProprio(e.assistencia)}</span>{/if}
	{/if}
{/snippet}

{#if omitidos}
	<p class="aviso">Escalão de formação: mostramos o que aconteceu, mas não quem o fez.</p>
{/if}

{#if tempos.size}
	<!-- o relógio decrescente é o do pavilhão, mas sem isto "6:53, 2:01" lê-se como tempo jogado -->
	<p class="nota">O relógio conta o tempo que falta em cada parte.</p>
{/if}

<ol class="linha">
	{#each linhas as linha (linha.ordem)}
		{#if linha.tipo === 'parte'}
			<li class="marca"><span>{linha.nome}</span></li>
		{:else if linha.tipo === 'pausa'}
			<li class="momento"><span>{linha.nome}<b>{linha.placar[0]}–{linha.placar[1]}</b></span></li>
		{:else if linha.tipo === 'fim'}
			<li class="marca fim">
				<span>Fim do jogo{#if linha.placar}<b>{linha.placar[0]}–{linha.placar[1]}</b>{/if}</span>
			</li>
		{:else}
			{@const e = linha.evento}
			{@const l = lado(e)}
			<li class="evento" class:golo={e.tipo === 'golo'}>
				<!--
				  Três colunas: casa | minuto+placar | visitante. A versão anterior era a um
				  só lado, com o visitante recuado — lia-se como uma lista. Assim lê-se como
				  um jogo, que é o que a referência faz.
				-->
				<div class="lado esq">
					{#if l === 'casa'}{@render conteudo(e)}{/if}
				</div>

				<div class="centro">
					<span class="minuto">{tempos.get(e.ordem)?.relogio ?? ''}</span>
					{#if e.tipo === 'golo' && e.golos_casa !== null}
						<span class="placar"><Bola tamanho={11} />{e.golos_casa}–{e.golos_fora}</span>
					{:else}
						{#if e.tipo === 'cartao'}
							<span class="cartao" aria-hidden="true"
								style="background: {COR_CARTAO[e.variante ?? ''] ?? 'var(--suave)'}"
							></span>
						{:else}
							<span class="icone" aria-hidden="true">{guardaRedesDoEvento(e) ? '🧤' : (ICONE[e.tipo] ?? '·')}</span>
						{/if}
					{/if}
				</div>

				<div class="lado dir">
					{#if l === 'fora'}
						{@render conteudo(e)}
					{:else if l === null}
						<span class="que neutro">{descricao(e)}</span>
					{/if}
				</div>
			</li>
		{/if}
	{/each}
</ol>

<style>
	.aviso { font-size: 0.74rem; color: var(--aviso); background: var(--aviso-fundo);
		padding: 0.45rem 0.65rem; border-radius: 8px; margin: 0 0 0.7rem; }

	.linha { list-style: none; margin: 0; padding: 0; }

	.marca { text-align: center; margin: 0.9rem 0 0.5rem; position: relative; }
	.marca::before { content: ''; position: absolute; inset: 50% 0 auto;
		border-top: 1px solid var(--borda); }
	.marca span { position: relative; background: var(--fundo); padding: 0 0.6rem;
		font-size: 0.66rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--suave); }
	.marca.fim span { color: var(--acento); font-weight: 600; }
	/* o resultado no fim do jogo e em cada pausa, a seguir ao nome */
	.marca b, .momento b { margin-left: 0.4rem; color: var(--texto); font-weight: 700;
		letter-spacing: 0; font-variant-numeric: tabular-nums; }
	/* a pausa é um instante e não um título: sem a linha de lado a lado, e mais discreta */
	.momento { text-align: center; margin: 0.6rem 0 0.2rem; }
	.momento span { font-size: 0.66rem; color: var(--suave); background: var(--cartao);
		border: 1px solid var(--borda); border-radius: 999px; padding: 0.15rem 0.6rem; }
	.nota { font-size: 0.68rem; color: var(--suave); margin: 0 0 0.4rem; text-align: center; }

	.evento {
		/* a coluna do meio cresce se precisar: num 21–7 a ficha do resultado não cabia em
		   3.6rem e partia-se em duas linhas ("14–" / "5") */
		display: grid; grid-template-columns: 1fr minmax(3.6rem, auto) 1fr;
		align-items: center; gap: 0.3rem; padding: 0.3rem 0;
	}
	.evento.golo { background: var(--acento-fraco); border-radius: 8px; }

	.lado { display: flex; flex-direction: column; min-width: 0; font-size: 0.74rem; }
	.esq { align-items: flex-end; text-align: right; }
	.dir { align-items: flex-start; text-align: left; }
	.que { color: var(--suave); }
	.neutro { font-size: 0.72rem; }
	.quem { font-weight: 600; font-size: 0.78rem; }
	.assist { font-size: 0.68rem; color: var(--suave); }
	.lado span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 100%; }

	.centro { display: flex; flex-direction: column; align-items: center; gap: 0.1rem; }
	.minuto { font-size: 0.7rem; color: var(--suave); font-variant-numeric: tabular-nums; }
	.placar { display: inline-flex; align-items: center; gap: 0.2rem; white-space: nowrap;
		padding: 0.1rem 0.35rem; border-radius: 999px;
		background: var(--cartao); border: 1px solid var(--acento);
		font-size: 0.74rem; font-weight: 700; font-variant-numeric: tabular-nums; }
	.icone { font-size: 0.72rem; }
	/* o cartão desenhado como cartão, na cor que a fonte dá */
	.cartao {
		display: inline-block; width: 9px; height: 12px; border-radius: 2px;
		box-shadow: 0 0 0 1px rgb(0 0 0 / 0.15) inset;
	}
</style>
