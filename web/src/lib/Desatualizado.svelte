<script lang="ts">
	import { onMount } from 'svelte';
	import { idadeDosDados } from './idade';

	let { geradoEm, agenda = [] }: {
		geradoEm: string;
		agenda?: { data: string | null; hora: string | null }[];
	} = $props();

	/*
	 * O relógio desta etiqueta. Até 29/11/2026 a idade era um `$derived` de `Date.now()`, que
	 * não depende de nada que mude: calculava-se uma vez e ficava, e com a app aberta (ou
	 * retomada no dia seguinte) "agora mesmo" continuava a dizer "agora mesmo". Avança de
	 * minuto a minuto, e logo que a app volta ao primeiro plano. Ver U7 em docs/03-backlog.md.
	 */
	let agora = $state(Date.now());
	onMount(() => {
		const acertar = () => (agora = Date.now());
		const relogio = setInterval(acertar, 60_000);
		const aoVoltar = () => document.visibilityState === 'visible' && acertar();
		document.addEventListener('visibilitychange', aoVoltar);
		return () => {
			clearInterval(relogio);
			document.removeEventListener('visibilitychange', aoVoltar);
		};
	});

	const idade = $derived(idadeDosDados(geradoEm, agenda, agora));
</script>

<span class="idade" class:velho={idade.atrasado} title={idade.frase} aria-label={idade.frase}>
	{idade.rotulo}
</span>

<style>
	.idade { font-size: 0.72rem; color: var(--suave); white-space: nowrap; }
	.velho { color: var(--aviso); background: var(--aviso-fundo);
		padding: 0.12rem 0.4rem; border-radius: 999px; }
</style>
