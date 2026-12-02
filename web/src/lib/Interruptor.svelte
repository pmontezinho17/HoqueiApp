<script lang="ts">
	/**
	 * O interruptor da app: um comprimido de 36×20 com a bolinha a deslizar.
	 *
	 * Nasceu nos enfeites de Natal (20/11/2026), onde dois botões do tamanho dos do tema eram,
	 * nas palavras do dono, "gigantes". A 02/12/2026 o dono quis o mesmo nos Marcadores e nos
	 * Guarda-redes, para trocar entre jogador e equipa — por isso saiu do `MenuMais.svelte` para
	 * aqui: duas cópias do mesmo CSS são duas cópias a divergir, que foi o que aconteceu aos
	 * separadores (ver o `Escolha.svelte`).
	 *
	 * Com `antes` e `depois`, as duas palavras ficam de cada lado e a que vale acende; sem elas,
	 * é só o comprimido, e quem o usa põe o rótulo onde quiser (o menu ☰ põe-no à esquerda,
	 * na linha inteira).
	 */
	let {
		ligado,
		mudar,
		rotulo,
		antes = null,
		depois = null
	}: {
		ligado: boolean;
		mudar: (ligado: boolean) => void;
		/** o que se ouve por voz */
		rotulo: string;
		/** a palavra do lado desligado */
		antes?: string | null;
		/** a palavra do lado ligado */
		depois?: string | null;
	} = $props();
</script>

<span class="interruptor">
	{#if antes}<button type="button" class="palavra" class:vale={!ligado} tabindex="-1" aria-hidden="true"
		onclick={() => mudar(false)}>{antes}</button>{/if}
	<button type="button" role="switch" aria-checked={ligado} aria-label={rotulo}
		class="comprimido" class:ligado onclick={() => mudar(!ligado)}><i></i></button>
	{#if depois}<button type="button" class="palavra" class:vale={ligado} tabindex="-1" aria-hidden="true"
		onclick={() => mudar(true)}>{depois}</button>{/if}
</span>

<style>
	.interruptor { display: inline-flex; align-items: center; gap: var(--e-2); }
	/* as palavras também se tocam: a bolinha sozinha é um alvo de 36×20, abaixo dos 44 */
	.palavra { min-height: 44px; padding: 0 2px; border: 0; background: none; cursor: pointer;
		font: inherit; font-size: var(--t-pequeno); color: var(--suave); }
	.palavra.vale { color: var(--texto); font-weight: 600; }
	.comprimido { position: relative; width: 36px; height: 20px; flex: 0 0 auto;
		padding: 0; border: 0; border-radius: 999px; background: var(--borda); cursor: pointer;
		transition: background 0.2s ease; }
	.comprimido.ligado { background: var(--acento); }
	.comprimido i { position: absolute; top: 2px; left: 2px; width: 16px; height: 16px;
		border-radius: 50%; background: #fff; box-shadow: 0 1px 2px rgb(0 0 0 / 0.25);
		transition: transform 0.2s ease; }
	.comprimido.ligado i { transform: translateX(16px); }
	.comprimido:focus-visible { outline: 2px solid var(--acento); outline-offset: 2px; }
	@media (prefers-reduced-motion: reduce) { .comprimido, .comprimido i { transition: none; } }
</style>
