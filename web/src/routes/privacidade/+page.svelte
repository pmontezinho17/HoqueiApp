<script lang="ts">
	/**
	 * L7.4 — política de privacidade.
	 *
	 * Escrita a partir de uma auditoria ao código, e não de memória: zero cookies, zero
	 * `sessionStorage`, zero rastreio, zero tipos de letra externos, e um punhado de chaves
	 * possíveis em `localStorage` — nenhuma delas com nada que identifique uma pessoa. Se
	 * alguma destas coisas mudar, esta página tem de mudar no mesmo commit — é a única forma
	 * de continuar verdadeira.
	 *
	 * **E a 21/10/2026 esteve errada de uma maneira pior.** Dizia, nomeando a ferramenta, que
	 * não há "a Web Analytics da Cloudflare" — e produção servia o `beacon.min.js` dela em todas
	 * as páginas, injectado na borda por um interruptor do painel que não existe em commit
	 * nenhum. Nenhum teste ao código o podia ver, porque o script não estava no código. Ficou
	 * uma verificação no `scripts/verificar_producao.py` a perguntar isso ao site depois de cada
	 * publicação, e a frase acima só volta a ser verdade quando o interruptor for desligado.
	 *
	 * No mesmo dia, e por decisão do dono, esta página passou a declarar o **tipo de aparelho**:
	 * é a primeira coisa que o projecto guarda sobre o aparelho de quem visita, e foi escrita
	 * aqui no mesmo commit em que passou a ser recolhida.
	 *
	 * Ela já esteve errada antes: dizia "uma única chave" e eram duas. O guia passou a guardar
	 * `guia-visto` a 06/10/2026 e esta página não foi corrigida no mesmo commit, que é
	 * exactamente o que esta regra existe para impedir. Corrigido a 06/10/2026, com a
	 * terceira chave — a do tema — no mesmo commit em que ela nasceu.
	 */
	import { CONTACTO } from '$lib/contacto';
	import { SITIO_NOME, APP_NOME } from '$lib/sitio';
	const ACTUALIZADA = '26 de outubro de 2026';
</script>

<svelte:head><title>Privacidade — {APP_NOME}</title></svelte:head>

<h1>Privacidade</h1>
<p class="resumo">
	Esta aplicação <strong>não tem conta, não tem servidor e não te segue</strong>. Os teus
	favoritos ficam no teu telemóvel e nunca nos chegam. O que publicamos são os dados que a
	Associação de Patinagem de Lisboa e a Federação de Patinagem de Portugal já publicam nos
	seus sites.
</p>

<section>
	<h2>O que fica guardado, e onde</h2>
	<dl>
		<dt>As tuas equipas seguidas</dt>
		<dd>
			No armazenamento do teu próprio browser, numa chave chamada
			<code>hoquei:favoritos:v1</code>. É o clube e o escalão, mais nada.
			<strong>Não sai do aparelho</strong> e não temos forma de o ler. Apagas limpando os
			dados do site, ou deixando de seguir as equipas.
		</dd>
		<dt>Se já viste o guia</dt>
		<dd>
			Numa chave chamada <code>hoquei:guia-visto:v2</code>, para a apresentação dos ecrãs
			não voltar a aparecer sozinha. É um sim ou não, mais nada. Quando o guia mudar o
			suficiente para valer a pena mostrá-lo outra vez, o número sobe e ele reaparece uma
			única vez.
		</dd>
		<dt>Uma data, para não te contarmos duas vezes</dt>
		<dd>
			Numa chave chamada <code>hoquei:contado:v1</code>, com a data de hoje, e outra com um
			sim/não em <code>hoquei:conhecido:v1</code>. Servem para o teu aparelho avisar o
			contador <strong>uma vez por dia</strong> em vez de a cada abertura. Não há ali
			nenhum número que te identifique, e é por isso que nós conseguimos saber que
			"hoje abriram isto catorze aparelhos" e <strong>não</strong> conseguimos saber que
			"este aparelho abriu nove dias seguidos" — para isso seria preciso um
			identificador, e não existe nenhum.
		</dd>
		<dt>Uma marca de tempo, para saber quantas vezes a app é aberta</dt>
		<dd>
			Numa chave chamada <code>hoquei:sessao:v1</code>, com a hora a que abriste a app da
			última vez. Serve para o teu aparelho avisar o contador quando a abres — ou quando a
			retomas depois de meia hora parada — e ficar calado nas vezes seguintes. É a mesma
			ideia da data acima: <strong>quem decide é o teu aparelho</strong>, e o que chega
			aqui é um toque sem nada que te identifique. Substituiu uma contagem que fazíamos
			do nosso lado, a contar pedidos de dados, e que dizia muito menos: não distinguia a
			app esquecida no bolso de alguém a usá-la.
		</dd>
		<dt>A última versão que viste</dt>
		<dd>
			Numa chave chamada <code>hoquei:versao-vista:v1</code>, com um número como
			<code>1.0</code>. Serve para a nota do <strong>"o que mudou"</strong> aparecer uma
			vez depois de uma actualização e não a cada vez que abres a app. É um número de
			versão, igual para todos — não te identifica nem diz quando é que abriste.
		</dd>
		<dt>O tema, se o escolheres à mão</dt>
		<dd>
			Numa chave chamada <code>hoquei:tema:v1</code>, com a palavra
			<code>claro</code> ou <code>escuro</code>. Enquanto seguires o tema do sistema
			<strong>não fica nada escrito</strong>: a chave só nasce se discordares dele.
		</dd>
		<dt>A cor da aplicação, se escolheres uma</dt>
		<dd>
			Numa chave chamada <code>hoquei:cor:v1</code>, com o nome da cor —
			<code>azul</code>, <code>vermelho</code> e assim. Enquanto ficares no verde
			<strong>não fica nada escrito</strong>: a chave só nasce se escolheres outra.
		</dd>
		<dt>Os enfeites de Natal, se os desligares</dt>
		<dd>
			Numa chave chamada <code>hoquei:natal:v1</code>, com a palavra
			<code>desligado</code>. Enquanto ficarem em automático — de 1 de dezembro ao Dia de Reis
			— <strong>não fica nada escrito</strong>: a chave só nasce se os desligares.
		</dd>
		<dt>O convite para guardar a app no ecrã principal, se o dispensares</dt>
		<dd>
			Numa chave chamada <code>hoquei:convite-visto:v1</code>, com um
			<code>1</code>. Serve para o aviso não voltar depois de o fechares. Só existe em
			iPhone e iPad, que são os únicos onde esse aviso aparece.
		</dd>
		<dt>A consola de manutenção — só se fores tu a abri-la</dt>
		<dd>
			Em três chaves, <code>ok4sticks:consola:chave</code>,
			<code>ok4sticks:consola:tema</code> e <code>ok4sticks:consola:servidor</code>. Existem <strong>apenas</strong>
			em quem abra a consola de manutenção em <code>/consola</code> e lá cole a chave de
			acesso — uma página que não faz parte da aplicação e a que ninguém chega a usá-la
			normalmente. Se nunca abriste essa página, estas chaves não existem no teu aparelho.
			Guardam a chave de acesso, para não ter de ser escrita outra vez, o tema escolhido
			nessa página e o servidor que o gráfico dos pedidos mostra. Nada mais.
		</dd>
		<dt>Uma cópia dos jogos, para funcionar sem rede</dt>
		<dd>
			A aplicação guarda os ficheiros que já leu, para abrir depressa num pavilhão com má
			rede. Fica no teu aparelho e desaparece quando limpas os dados do site.
		</dd>
	</dl>
</section>

<section>
	<h2>O que não fazemos</h2>
	<ul class="nao">
		<li>Não há conta, registo nem início de sessão.</li>
		<li>Não usamos <em>cookies</em>.</li>
		<li>
			Não há Google Analytics, nem a Web Analytics da Cloudflare, nem qualquer ferramenta
			de medição de terceiros. A única contagem que existe é nossa e está descrita a seguir.
		</li>
		<li>
			Não carregamos tipos de letra nem código de terceiros — usamos as letras do teu
			próprio sistema.
		</li>
		<li>
			Não vendemos nem partilhamos dados com ninguém. O <strong>único</strong> texto teu que
			guardamos é o que escreveres na caixa "O que está mal" — e isso está descrito a
			seguir, com o que fica, por quanto tempo, e como pedir que desapareça.
		</li>
		<li>Não há publicidade.</li>
	</ul>
</section>

<section>
	<h2>O que o alojamento vê</h2>
	<p>
		O site é servido pela <strong>Cloudflare Pages</strong>. Como qualquer servidor na
		internet, a Cloudflare recebe o teu endereço IP e o tipo de browser para te poder
		responder, e guarda registos técnicos por pouco tempo. Isso não passa por nós, e não
		temos acesso a nada que identifique quem visita.
	</p>
</section>

<section>
	<h2>A única contagem que fazemos</h2>
	<p>
		Queremos saber se alguém usa isto, e quais os ecrãs que valem a pena melhorar. Desde
		<strong>6 de outubro de 2026</strong> contamos, <strong>no servidor</strong>, duas coisas:
	</p>
	<dl>
		<dt>Quantos ecrãs foram abertos por dia, por <em>tipo</em> de ecrã</dt>
		<dd>
			"jogos do dia", "o meu clube", "uma equipa", "um jogo". <strong>Agregado</strong>:
			fica registado que alguém abriu uma página de equipa, não <em>qual</em> equipa.
		</dd>
		<dt>Quantas vezes a aplicação foi aberta</dt>
		<dd>
			Contado <strong>uma vez por cada vez que abres a app</strong>, ou que voltas a ela
			depois de meia hora parada. É o teu próprio aparelho que decide, com a hora da última
			vez guardada nele — ver acima. Até 13 de outubro de 2026 isto era uma estimativa, tirada
			de um em cada dez pedidos de dados; deixou de ser, e agora é uma contagem exacta de
			aberturas, que é menos e diz mais.
		</dd>
	</dl>
	<dl>
		<dt>Quantos aparelhos distintos abriram a aplicação, por dia</dt>
		<dd>
			E destes, quantos a abriam pela primeira vez. É o teu próprio aparelho que decide
			se já foi contado hoje, guardando uma data — ver acima. São <strong>aparelhos</strong>
			e não pessoas: o telemóvel e o computador da mesma pessoa contam dois.
		</dd>
	</dl>
	<p>
		O que isto <strong>não</strong> inclui, e não é por acaso: nenhum endereço IP, nenhum
		identificador, nenhum cookie, nenhuma sessão, nada que ligue duas visitas à mesma
		pessoa ou ao mesmo telemóvel. Se abrires a aplicação cinco vezes, o contador diz cinco
		e não tem forma de saber que foste tu. E não carregamos código de terceiros para isto
		acontecer: quem conta somos nós.
	</p>
	<p>
		<strong>Desde 21 de outubro de 2026 guardamos mais uma coisa: o tipo de aparelho.</strong>
		Quando o teu telemóvel avisa que abriu a aplicação, lemos o <em>User-Agent</em> — o
		cabeçalho que todos os browsers mandam a dizer em que sistema correm — e guardamos dele
		<strong>uma de três palavras</strong>: <code>ios</code>, <code>android</code> ou
		<code>computador</code>. Até 31 de dezembro de 2026 havia uma quarta, <code>outro</code>,
		para o que não diz em que sistema corre — ver abaixo os robôs. O que fica guardado é uma
		contagem por dia:
		<em>"a 21 de outubro, 47 iPhones"</em>. A cadeia do <em>User-Agent</em> em si
		<strong>não</strong> se guarda, e continua a não haver IP nem identificador nenhum — nada
		disto liga uma visita a outra.
	</p>
	<p class="nota">
		Dois avisos sobre esse número, porque um número mal explicado é pior do que nenhum. O
		<strong>iPad conta como computador</strong>: desde o iPadOS 13 o Safari do iPad
		anuncia-se como um Mac, e não temos como os distinguir.
	</p>
	<p>
		<strong>Os robôs não contam como pessoas, e deles guardamos o nome.</strong> Motores de
		busca e outros programas abrem as páginas sozinhos — a 29 de dezembro de 2026 um deles
		abriu mais de mil e fez parecer que tinham chegado novecentas pessoas. Desde 31 de
		dezembro, um pedido que se anuncia como robô (<code>googlebot</code>,
		<code>bingbot</code>...) ou que não diz em que sistema corre fica fora das contagens
		acima. O que guardamos dele é <strong>o nome que o próprio programa anuncia</strong> e
		quantas páginas abriu por dia: <em>"a 29 de dezembro, bingbot, 1 500 páginas"</em>. É o
		nome de um programa, não diz nada sobre pessoa nenhuma, e a cadeia do
		<em>User-Agent</em> continua a não se guardar.
	</p>
	<p class="nota">
		Os números ficam guardados <strong>120 dias</strong> e apagam-se sozinhos. São
		contadores, não um registo de visitas: o que existe é "a 6 de outubro abriram-se 14
		páginas de equipa", e mais nada.
	</p>
</section>

<section>
	<h2>Se nos escreveres pela caixa "O que está mal"</h2>
	<p>
		Desde <strong>13 de outubro de 2026</strong>, o que escreveres nessa caixa é
		<strong>guardado por nós</strong>. Antes abria o teu programa de email; agora é enviado
		directamente, para não se perder numa caixa de correio à espera de alguém o ler.
	</p>
	<dl>
		<dt>O que fica guardado</dt>
		<dd>
			Três coisas: o <strong>texto que escreveste</strong>, o <strong>ecrã</strong> onde
			estavas, e a <strong>versão</strong> da aplicação que tinhas. O ecrã e a versão vão
			escritos à vista na própria caixa, antes de enviares.
		</dd>
		<dt>O que não fica</dt>
		<dd>
			<strong>Nada que diga quem és.</strong> Não guardamos o teu endereço de IP, nem
			identificador nenhum, nem o teu nome ou email — a caixa nem os pede. Se escreveres o
			teu nome no texto, ele fica no texto; a decisão é tua.
		</dd>
		<dt>Onde fica, e quem o lê</dt>
		<dd>
			Na nossa base de dados na Cloudflare, e depois num arquivo <strong>privado</strong> no
			GitHub a que só nós temos acesso. <strong>Não fica público.</strong> Quando uma
			sugestão der origem a uma alteração, o registo público dessa alteração é escrito por
			nós, com as nossas palavras — nunca com as tuas.
		</dd>
		<dt>Quanto tempo</dt>
		<dd>
			<strong>180 dias.</strong> Passado isso é apagado, porque uma sugestão de há seis meses
			ou já deu origem a uma correcção ou já não é verdade sobre a aplicação que existe.
		</dd>
		<dt>Se te arrependeres</dt>
		<dd>
			Escreve-nos para <a href="mailto:{CONTACTO}">{CONTACTO}</a> e apagamos. Não tens de
			explicar porquê — é a mesma promessa que fazemos para os nomes de atletas, a seguir.
			Diz-nos mais ou menos quando escreveste, para sabermos qual é.
		</dd>
	</dl>
	<p>
		<strong>Uma pergunta é outra coisa, e vai por outro caminho.</strong> Desde 26 de outubro
		de 2026 a caixa tem dois separadores. O da sugestão é o que está descrito acima. O da
		pergunta <strong>não grava nada na nossa base de dados</strong>: abre o teu programa de
		email com o texto já escrito, e és tu que o envias, do teu endereço, para
		<a href="mailto:{CONTACTO}">{CONTACTO}</a>. Só assim ficamos a saber o teu email — porque nos
		escreveste dele — e usamo-lo só para te responder. Fica na nossa caixa de correio como
		qualquer email; se quiseres que o apaguemos, diz-nos.
	</p>
</section>

<section>
	<h2>Nomes de atletas — a parte séria</h2>
	<p>
		As fichas de jogo que republicamos incluem <strong
			>nomes de atletas em todos os escalões, incluindo os de formação</strong
		>, tal como a fonte os apresenta. A decisão foi tomada por já serem públicos no site da
		associação.
	</p>
	<p>
		Nos Escolares e Benjamins mostramos também, como a ficha oficial do jogo, <strong
			>em que períodos cada atleta esteve em pista</strong
		> e quantos golos marcou em cada um. O pedido de remoção, mais abaixo, tira também o nome
		dessa grelha.
	</p>
	<p>
		Dizemos isto com franqueza: <strong
			>"já é público" não é o mesmo que "pode ser republicado"</strong
		>. Juntar estes dados num sítio novo, pesquisável e agregado é um tratamento diferente
		do original, e a protecção é reforçada quando se trata de menores.
	</p>
	<p class="compromisso">
		Por isso o compromisso é simples e sem condições: <strong
			>se pedires que um nome saia, sai</strong
		> — o teu, ou o de um filho ou filha de quem sejas responsável. Não pedimos justificação
		e não discutimos o pedido. Basta escreveres para
		<a href={`mailto:${CONTACTO}?subject=Remover nome — ${SITIO_NOME}`}>{CONTACTO}</a>.
	</p>
	<p>
		O mecanismo para omitir todos os nomes dos escalões de formação está construído e
		testado, e pode ser ligado de uma vez. A associação foi contactada a 1 de outubro de
		2026 sobre este assunto, entre outros.
	</p>
</section>

<section>
	<h2>Quando carregas em botões que saem daqui</h2>
	<dl>
		<dt>"Adicionar ao calendário"</dt>
		<dd>
			Abre o Google Calendar ou o calendário do teu telefone. A partir daí estás nas mãos
			desse serviço e das regras de privacidade dele — nós só fornecemos os dados do jogo.
			Se subscreveres o calendário de uma equipa, quem te serve o calendário (a Google, por
			exemplo) passa a ir buscar esse endereço periodicamente.
		</dd>
		<dt>Ligações para a fonte</dt>
		<dd>
			Levam-te ao site da Associação de Patinagem de Lisboa ou ao da Federação de Patinagem
			de Portugal, que têm regras próprias.
		</dd>
		<dt>"Escreve-nos"</dt>
		<dd>
			Abre o teu programa de email com o texto já escrito. <strong>Nada sai do teu aparelho
			sem seres tu a carregar em enviar</strong>, e o que vai junto — o ecrã em que estavas e
			a data dos dados — está à vista no corpo da mensagem antes de a enviares.
		</dd>
		<dt>A caixa "O que está mal"</dt>
		<dd>
			Essa <strong>envia para nós</strong>, e o que escreves fica guardado. Está descrito em
			detalhe mais abaixo, nesta mesma página: o que fica, por quanto tempo, para onde vai, e
			como pedir que desapareça.
			<br />
			<em>
				Até 16 de outubro de 2026 este parágrafo dizia que não havia servidor nenhum a
				receber opiniões. Era verdade quando foi escrito e deixou de ser a 13 de outubro,
				quando a caixa passou a enviar directamente. Ficou três dias errado, e é por isso
				que está corrigido assim, à vista, em vez de apagado.
			</em>
		</dd>
	</dl>
</section>

<section>
	<h2>Notificações</h2>
	<p>
		<strong>Ainda não existem.</strong> Quando existirem, esta página muda antes de elas
		funcionarem, porque aí haverá a primeira coisa guardada fora do teu aparelho: um
		endereço de subscrição que o teu browser gera, necessário para te enviar o aviso. Serão
		sempre opcionais, e desligá-las apaga esse registo.
	</p>
</section>

<section>
	<h2>Site não oficial</h2>
	<p>
		Não temos ligação à Associação de Patinagem de Lisboa nem à Federação de Patinagem de
		Portugal. É um projecto feito por adeptos, sem fins comerciais, e os dados são da
		associação e da federação.
	</p>
</section>

<p class="rodape">
	Actualizada a {ACTUALIZADA}. Dúvidas ou pedidos:
	<a href={`mailto:${CONTACTO}?subject=Privacidade — ${SITIO_NOME}`}>{CONTACTO}</a>.
</p>

<style>
	h1 {
		font-size: 1.1rem;
		margin: 0 0 0.6rem;
	}
	.resumo {
		font-size: 0.86rem;
		line-height: 1.5;
		margin: 0 0 1.4rem;
		padding: 0.7rem 0.8rem;
		border-radius: 10px;
		border: 1px solid var(--acento);
		background: var(--acento-fraco);
	}

	section {
		margin-bottom: 1.4rem;
	}
	h2 {
		font-size: 0.72rem;
		margin: 0 0 0.5rem;
		color: var(--suave);
		letter-spacing: 0.04em;
		text-transform: uppercase;
	}
	p {
		font-size: 0.82rem;
		line-height: 1.55;
		margin: 0 0 0.6rem;
	}

	dl {
		margin: 0;
	}
	dt {
		font-size: 0.82rem;
		font-weight: 600;
		margin-top: 0.6rem;
	}
	dd {
		font-size: 0.8rem;
		line-height: 1.5;
		margin: 0.2rem 0 0;
	}

	ul.nao {
		margin: 0;
		padding-left: 1.1rem;
		font-size: 0.82rem;
		line-height: 1.6;
	}

	/* o detalhe que não é promessa nem aviso: recua um grau */
	.nota {
		font-size: var(--t-micro);
		color: var(--suave);
	}
	.compromisso {
		padding: 0.7rem 0.8rem;
		border-radius: 10px;
		background: var(--aviso-fundo);
		color: var(--aviso);
	}
	.compromisso a {
		color: inherit;
	}

	code {
		font-size: 0.74rem;
		padding: 0.05rem 0.25rem;
		border-radius: 4px;
		background: var(--cartao);
		border: 1px solid var(--borda);
	}
	a {
		color: var(--acento);
	}
	.rodape {
		font-size: 0.72rem;
		color: var(--suave);
		border-top: 1px solid var(--borda);
		padding-top: 0.8rem;
	}
</style>
