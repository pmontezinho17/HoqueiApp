<script lang="ts">
	import Emblema from '$lib/Emblema.svelte';
	import { APP_NOME } from '$lib/sitio';
	import { favoritos } from '$lib/favoritos.svelte';
	import { procurarEquipas } from '$lib/procura';
	import { caminhoEquipa } from '$lib/slug';
	import type { EquipaIndice } from '$lib/tipos';

	let { data } = $props();
	let procura = $state('');
	let campo = $state<HTMLInputElement | null>(null);

	$effect(() => campo?.focus());

	const achados = $derived(procurarEquipas(data.equipas as EquipaIndice[], procura));
	const achadas = $derived(achados.lista);
</script>

<svelte:head><title>Procurar — {APP_NOME}</title></svelte:head>

<h1 class="sr">Procurar equipa</h1>

<input bind:this={campo} type="search" bind:value={procura}
	placeholder="Nome do clube" aria-label="Procurar clube" />

{#if achados.total > achadas.length}
	<p class="nada" role="status">
		{achadas.length} de {achados.total} equipas — escreve mais letras para afinar.
	</p>
{/if}

<!--
  O nome abre a equipa, e o "Seguir" é um botão à parte. Até 29/11/2026 o resultado não
  levava a lado nenhum: encontrava-se a equipa e não se conseguia abri-la, e quem usa leitor
  de ecrã ouvia uma lista de "Seguir" todos iguais. Ver U2 em docs/03-backlog.md.
-->
{#each achadas as e (e.equipa + e.categoria)}
	{@const segue = favoritos.segue(e.equipa, e.categoria)}
	<div class="resultado">
		<a class="abrir" href={caminhoEquipa(e.equipa, e.categoria)}>
			<Emblema equipa={e.equipa} src={data.emblemas[e.equipa]} tamanho={22} />
			<span class="quem">
				<span class="nome">{e.equipa}</span>
				<span class="cat">{e.categoria}</span>
			</span>
		</a>
		<button
			class:segue
			onclick={() => favoritos.alternar(e.equipa, e.categoria, e.competicoes)}
			aria-pressed={segue}
			aria-label={`${segue ? 'A seguir' : 'Seguir'} ${e.equipa} ${e.categoria}`}
		>{segue ? '✓ A seguir' : '+ Seguir'}</button>
	</div>
{/each}

{#if procura.trim().length >= 2 && achadas.length === 0}
	<p class="nada">Nenhum clube encontrado para “{procura}”.</p>
{:else if procura.trim().length < 2}
	<p class="nada">Escreve pelo menos duas letras — por exemplo “parede” ou “benfica”.</p>
{/if}

<style>
	input { width: 100%; padding: 0.6rem 0.7rem; margin-bottom: 0.8rem; font-size: 1rem;
		border-radius: 8px; border: 1px solid var(--borda);
		background: var(--cartao); color: inherit; }
	.resultado { display: grid; grid-template-columns: 1fr auto; align-items: center;
		gap: 0.5rem; padding: 0.45rem 0.2rem; border-bottom: 1px solid var(--borda); }
	/* a área de toque é a linha toda menos o botão, e com 44px de altura como ele */
	.abrir { display: flex; align-items: center; gap: 0.5rem; min-width: 0; min-height: 44px;
		color: inherit; text-decoration: none; }
	.quem { min-width: 0; }
	.nome { display: block; font-size: 0.82rem; overflow: hidden;
		text-overflow: ellipsis; white-space: nowrap; }
	.cat { display: block; font-size: 0.66rem; color: var(--suave); }
	button { min-height: 44px; padding: 0.25rem 0.6rem; font-size: 0.7rem; cursor: pointer;
		white-space: nowrap; border-radius: 999px; border: 1px solid var(--borda);
		background: none; color: var(--suave); }
	button.segue { border-color: var(--acento); color: var(--acento); font-weight: 600; }
	.nada { color: var(--suave); font-size: 0.8rem; }
</style>
