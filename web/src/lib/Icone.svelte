<script lang="ts">
	/**
	 * Os ícones da caixa de informação do jogo. Em linha e com `currentColor`, como os do
	 * cabeçalho: nada de tipos de letra de ícones nem de pedidos a terceiros — a política de
	 * privacidade diz que não carregamos código de fora, e isso tem de continuar verdade.
	 *
	 * Decorativos: quem lê por voz ouve o texto da linha, que diz a mesma coisa e melhor.
	 */
	let { nome, tamanho = 15 }: { nome: string; tamanho?: number } = $props();
</script>

<svg
	viewBox="0 0 20 20"
	width={tamanho}
	height={tamanho}
	aria-hidden="true"
	fill="none"
	stroke="currentColor"
	stroke-width="1.8"
	stroke-linecap="round"
	stroke-linejoin="round"
>
	{#if nome === 'guia'}
		<!-- um mapa dobrado: o guia é o passeio pelos ecrãs -->
		<path d="M2.5 5.5 7.5 3.5v11l-5 2Z" /><path d="M7.5 3.5 12.5 5.5v11l-5-2Z" />
		<path d="M12.5 5.5 17.5 3.5v11l-5 2Z" />
	{:else if nome === 'novidades'}
		<!-- um brilho: duas estrelas de quatro pontas, a grande e a pequena. É o sinal de "novo"
		     que as pessoas já conhecem de outras apps, e não precisa de texto para se ler. -->
		<path d="M8 2.8 9.4 6.6 13.2 8 9.4 9.4 8 13.2 6.6 9.4 2.8 8 6.6 6.6Z" />
		<path d="M14.6 11.6 15.4 13.6 17.4 14.4 15.4 15.2 14.6 17.2 13.8 15.2 11.8 14.4 13.8 13.6Z" />
	{:else if nome === 'opiniao'}
		<!-- um balão de fala -->
		<path d="M17 11.5a2.5 2.5 0 0 1-2.5 2.5H8l-4 3v-3H5.5A2.5 2.5 0 0 1 3 11.5v-5A2.5 2.5 0 0 1 5.5 4h9A2.5 2.5 0 0 1 17 6.5Z" />
	{:else if nome === 'aparencia'}
		<!-- meio sol, meia lua: a escolha entre claro e escuro -->
		<circle cx="10" cy="10" r="6" /><path d="M10 4v12a6 6 0 0 0 0-12Z" fill="currentColor" stroke="none" />
	{:else if nome === 'natal'}
		<!-- um pinheiro de Natal, em três andares, com o tronco: o interruptor dos enfeites -->
		<path d="M10 2.5 13.5 7h-2l3 4h-2l3 4.5h-11l3-4.5h-2l3-4h-2Z" /><path d="M10 15.5V18" />
	{:else if nome === 'cores'}
		<!-- a paleta -->
		<path d="M10 3a7 7 0 1 0 0 14c1 0 1.5-.6 1.5-1.3 0-.8-.8-1.2-.8-2 0-.6.5-1.2 1.3-1.2H14a3 3 0 0 0 3-3C17 5.9 13.9 3 10 3Z" />
		<circle cx="7" cy="8" r="1" fill="currentColor" stroke="none" />
		<circle cx="10.5" cy="6.5" r="1" fill="currentColor" stroke="none" />
		<circle cx="13.5" cy="8.5" r="1" fill="currentColor" stroke="none" />
	{:else if nome === 'partilhar'}
		<!-- caixa com uma seta a sair por cima: o "partilhar" que o iOS e o Android usam -->
		<path d="M10 3v9" /><path d="M7 6l3-3 3 3" />
		<path d="M5.5 10H4.5v6.5h11V10h-1" />
	{:else if nome === 'ajuda'}
		<!-- ponto de interrogação num círculo -->
		<circle cx="10" cy="10" r="7" />
		<path d="M8.2 8a1.8 1.8 0 1 1 2.3 1.8c-.4.2-.5.5-.5.9v.4" /><path d="M10 14h.01" />
	{:else if nome === 'privacidade'}
		<!-- um cadeado -->
		<rect x="4.5" y="9" width="11" height="7.5" rx="1.5" />
		<path d="M7.5 9V7a2.5 2.5 0 0 1 5 0v2" />
	{:else if nome === 'directo'}
		<!-- uma câmara de vídeo: o corpo e o bico. É o símbolo de "isto está a ser filmado",
		     e não o triângulo de "carrega para ver" — o que a marca anuncia é que existe
		     transmissão, e isso é verdade antes de alguém carregar em nada. -->
		<rect x="2.5" y="6" width="11" height="8" rx="2" />
		<path d="M13.5 9.5 17.5 7v6l-4-2.5Z" />
	{:else if nome === 'prova'}
		<!-- taça -->
		<path d="M6.5 3h7v3.5a3.5 3.5 0 0 1-7 0Z" />
		<path d="M6.5 4.2H4.3v1.1a2.4 2.4 0 0 0 2.2 2.4M13.5 4.2h2.2v1.1a2.4 2.4 0 0 1-2.2 2.4" />
		<path d="M10 10v3.5M7 17h6M8.5 13.5h3L12 17H8Z" />
	{:else if nome === 'data'}
		<rect x="3.2" y="4.6" width="13.6" height="12.2" rx="2" />
		<path d="M3.2 8.4h13.6M7 3.2v2.6M13 3.2v2.6" />
	{:else if nome === 'recinto'}
		<!-- pavilhão: telhado e porta -->
		<path d="M2.8 9 10 4l7.2 5" />
		<path d="M4.6 9.6v7.2h10.8V9.6" />
		<path d="M8.4 16.8v-4.2h3.2v4.2" />
	{:else if nome === 'local'}
		<path d="M10 17.5s5.3-5 5.3-9A5.3 5.3 0 0 0 4.7 8.5c0 4 5.3 9 5.3 9Z" />
		<circle cx="10" cy="8.4" r="1.9" />
	{:else if nome === 'arbitro'}
		<!-- apito -->
		<path d="M3 9.2h6.4l5.4-2.1v7l-5.4-2.1H3Z" />
		<path d="M5.6 12v2.6a1.9 1.9 0 0 0 3.8 0V12" />
	{:else if nome === 'jogos'}
		<!-- O rinque visto de cima: a linha do meio, o círculo central e as duas áreas. Até
		     31/10/2026 era um placar — um rectângulo com um traço e dois hífenes — e o dono,
		     ao vê-lo no separador da equipa, não o percebeu. Um campo visto de cima é o sinal
		     de "jogo" que as aplicações de desporto já ensinaram a ler. -->
		<rect x="1.9" y="4.4" width="16.2" height="11.2" rx="3" />
		<path d="M10 4.4v11.2M1.9 7.9h1.7a2.1 2.1 0 0 1 0 4.2H1.9M18.1 7.9h-1.7a2.1 2.1 0 0 0 0 4.2h1.7" />
		<circle cx="10" cy="10" r="1.9" />
	{:else if nome === 'clube'}
		<path d="M10 3.1l5.6 1.9v5.1c0 3-2.3 5.4-5.6 6.8-3.3-1.4-5.6-3.8-5.6-6.8V5Z" />
	{:else if nome === 'eventos'}
		<!-- Stick e bola. Comparei cinco desenhos a 22px, que é o tamanho a que isto vive:
		     o gancho fechado lia-se como uma vírgula, a lâmina recta ficava dura, e dois
		     sticks cruzados liam-se como um X de fechar. A lâmina curva é a que se parece
		     mesmo com um stick. -->
		<path d="M15.2 3 9.8 12.4c-1 1.8-2.6 2.9-4.9 3.3" />
		<circle cx="14.4" cy="16.4" r="1.6" fill="currentColor" stroke="none" />
	{:else if nome === 'antes'}
		<!-- uma prancheta: o relatório que se prepara antes do jogo. Até 07/11/2026 eram quatro
		     barras, e o dono pediu outro — lia-se como mais um gráfico ao lado do pódio da
		     classificação. Comparei cinco a 22px: o cronómetro chocava com o ⏱ do desconto de
		     tempo nos eventos, a ampulheta lia-se como "à espera", o apito não se reconhecia, e
		     uma prancheta com uma jogada desenhada dentro ficava num borrão. -->
		<rect x="4" y="3.6" width="12" height="13.8" rx="2" />
		<path d="M7.6 3.6V2.6h4.8v1" />
		<path d="M7 8.4h6M7 11.4h6M7 14.4h3.4" />
	{:else if nome === 'tabela'}
		<!-- pódio: o 1º ao meio, como em qualquer classificação. A lista numerada que estava
		     aqui punha o 2 e o 3 em cima um do outro a 22px. -->
		<path d="M8 4.4h4v13H8z" />
		<path d="M3 9.2h5v8.2H3zM12 11.6h5v5.8h-5z" />
	{:else if nome === 'marcadores'}
		<!-- a baliza em perspectiva, com rede, e a bola lá dentro: o golo. Até 02/12/2026 era uma
		     pessoa e uma bola, e o dono achou que "não parece nada um ícone de jogadores que
		     marcam golos"; escolheu este entre quatro (o remate, o stick ao lado da baliza e a
		     camisola). Uma baliza vista de frente já tinha sido posta de parte por se ler como uma
		     caixa a 22px — a rede e o fundo em perspectiva são o que a distingue. -->
		<path d="M2.6 15.8V6.2h14.8v9.6" />
		<path d="M2.6 6.2l2.6 2.6h9.6l2.6-2.6M5.2 8.8v7M14.8 8.8v7M5.2 12.2h9.6" />
		<circle cx="10" cy="14.2" r="1.9" fill="currentColor" stroke="none" />
	{:else if nome === 'guarda-redes'}
		<!-- uma luva: o guarda-redes é a única posição que a usa. Quatro dedos e o polegar
		     aberto, para não se ler como uma mão a acenar nem como o ✋ das faltas de equipa. -->
		<path d="M7.4 17.4V11L5.2 8.9a1.35 1.35 0 0 0-2 1.8l3 4.2" />
		<path d="M7.4 11V4.9a1.25 1.25 0 0 1 2.5 0v4.4M9.9 9.3V3.9a1.25 1.25 0 0 1 2.5 0v5.4M12.4 9.3V4.7a1.25 1.25 0 0 1 2.5 0v4.8M14.9 9.5V6.8a1.25 1.25 0 0 1 2.5 0v6.1c0 2.7-1.9 4.5-4.4 4.5H7.4" />
	{:else if nome === 'merito'}
		<!-- mais e menos numa placa: a conta do jogo, o que se ganhou e o que se perdeu -->
		<rect x="3" y="3.4" width="14" height="13.2" rx="2.4" />
		<path d="M6.2 7.6h3.6M8 5.8v3.6M10.4 13.2h3.6" />
	{:else if nome === 'equipas'}
		<!-- duas pessoas: os convocados -->
		<circle cx="7.6" cy="7" r="2.6" />
		<path d="M3.2 16.4c0-2.4 2-4.2 4.4-4.2s4.4 1.8 4.4 4.2" />
		<path d="M13.4 5.1a2.6 2.6 0 0 1 0 5.1M14.4 12.5c1.5.5 2.5 1.9 2.5 3.9" />
	{:else if nome === 'informacoes'}
		<circle cx="10" cy="10" r="7.2" />
		<path d="M10 9.2v4.4" />
		<circle cx="10" cy="6.4" r="0.1" stroke-width="2" />
	{:else if nome === 'feedback'}
		<!-- balão de fala -->
		<path d="M17 11.4c0 2.5-2.1 4.5-4.7 4.5H9.8l-3.9 2.3.6-2.6A4.5 4.5 0 0 1 3 11.4V8.1c0-2.5 2.1-4.5 4.7-4.5h4.6c2.6 0 4.7 2 4.7 4.5Z" />
	{:else if nome === 'visto'}
		<!-- o visto dentro de um círculo: a confirmação de que alguma coisa chegou ao fim bem.
		     Círculo e não só o visto solto porque a esta dimensão um `v` sozinho lê-se como
		     parte do texto ao lado. -->
		<circle cx="10" cy="10" r="7.6" />
		<path d="m6.6 10.2 2.4 2.4 4.4-5" />
	{:else if nome === 'faltas'}
		<!-- contagem -->
		<path d="M4.4 6h11.2M4.4 10h7.6M4.4 14h9.4" />
	{:else if nome === 'falta'}
		<!--
		  A mão aberta: a falta. **Cheia e não em contorno**, e isso não é gosto — é legibilidade
		  a 13 px, que é o tamanho a que isto vive no placar. Em contorno, os quatro dedos e a
		  palma colapsam numa mancha.

		  Escolhida de entre seis candidatos desenhados a 17/10/2026, vistos lado a lado aos 13,
		  15 e 17 px nos dois temas, depois de o dono recusar o apito: *"não gosto muito do ícone
		  que escolheste. não consegues encontrar outro mais fácil de perceber que é uma falta?"*.
		  Os três apitos liam-se como um megafone, uma chave e uma mancha.

		  E ganha por uma segunda razão, que vale mais do que o desenho: **a cronologia já marca
		  as faltas de equipa com ✋** desde que existe. Quem desce o ecrã vê a mesma silhueta ao
		  lado de "Falta 9"; usar outra coisa no placar seria dar dois símbolos à mesma ideia.
		-->
		<path
			fill="currentColor"
			stroke="none"
			d="M6.1 11.2V5.6a1.15 1.15 0 0 1 2.3 0v4.1h.5V4.3a1.15 1.15 0 0 1 2.3 0v5.4h.5V5.1a1.15 1.15 0 0 1 2.3 0v4.6h.5V7.3a1.15 1.15 0 0 1 2.3 0v5.2c0 3.1-2.1 5.2-5.1 5.2-3 0-5.3-1.7-6.3-4.3l-.9-2.3a1.1 1.1 0 0 1 1.9-1.1Z"
		/>
	{:else if nome === 'estrela' || nome === 'estrela-contorno'}
		<!--
		  Duas estrelas com o mesmo contorno, e é de propósito: a cheia diz "esta equipa é
		  minha", a vazia diz "há aqui dentro alguma que é". Se fossem desenhos diferentes
		  deixavam de se ler como o mesmo sinal em dois graus.
		-->
		<path
			d="M10 3.2l2.06 4.18 4.61.67-3.34 3.25.79 4.59L10 13.72l-4.12 2.17.79-4.59L3.33 8.05l4.61-.67z"
			fill={nome === 'estrela' ? 'currentColor' : 'none'}
		/>
	{/if}
</svg>

<style>
	svg {
		flex: 0 0 auto;
		color: var(--suave);
	}
</style>
