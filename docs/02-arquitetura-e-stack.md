# Arquitetura e stack

> **Revisto a 20/09/2026:** o cliente passa de app Android nativa (Kotlin/Compose) para **PWA**.
> A Decisão 1 mantém-se intacta — e é por isso que a mudança custa quase nada.

## Decisão 1 — A app não faz scraping. Nunca.

```
┌──────────────────────────────┐
│  fpp.assyssoftware.es (HTML) │   ← fonte, servidor pequeno, HTML frágil
└──────────────┬───────────────┘
               │  1 scrape central, a cada N minutos
┌──────────────▼───────────────┐
│  Scraper (Python)            │   ← parsing, normalização, deteção de mudanças
│  + JSON normalizado          │
└──────────────┬───────────────┘
               │  HTTPS, JSON estático em CDN
┌──────────────▼───────────────┐
│  PWA (SvelteKit)             │   ← só consome JSON, nunca vê HTML
└──────────────────────────────┘
```

**Porquê:** se o parser vivesse no cliente, qualquer mudança no HTML da fonte partiria a app para
todos até haver nova versão. E N utilizadores seriam N pedidos ao servidor da federação, o que é
indefensável; com o backend é 1 pedido por intervalo, independentemente do número de utilizadores.

**Esta decisão acabou de se pagar.** Trocámos o cliente inteiro — de Kotlin nativo para web — e o
backend não muda uma linha. Todo o trabalho já feito (`scraper/`, parsers, testes) continua válido.
Um cliente fino sobre JSON estático é descartável de propósito.

## Decisão 2 — O cliente é uma PWA, não uma app nativa (revisto 20/09/2026)

**SvelteKit** com `adapter-static`, empacotado como PWA com `vite-plugin-pwa`, publicado em
**Cloudflare Pages — no mesmo projeto que serve os JSON**.

### Porque a PWA é a escolha certa para esta app em particular

- **A app é um leitor de dados.** Listas, tabelas, um detalhe de jogo. Não usa câmara, Bluetooth,
  sensores nem nada que force código nativo. O que a plataforma nativa dá a mais, aqui, quase não
  se usa.
- **Um código, todos os telemóveis.** Android e iPhone no mesmo dia, em vez de Android primeiro e
  iOS "talvez um dia". Metade dos utilizadores de um clube está em iPhone.
- **Correção em minutos, não em dias.** Sem revisão de loja, sem esperar que o utilizador atualize.
  Numa app cuja fonte de dados é HTML frágil de terceiros, isto não é conforto — é seguro.
- **Mesma origem que os dados.** Ao servir a PWA e os JSON do mesmo Cloudflare Pages, desaparece o
  CORS, a cache fica trivial e o service worker pode pré-carregar os dados com o mesmo mecanismo com
  que carrega o código.
- **Sem custo de entrada.** Sem conta de programador Play (25 USD), sem keystore para guardar e
  perder, sem assinatura, sem ficha de loja.
- **Distribuição por link.** Esta app vive em grupos de WhatsApp de clubes e pais, não na pesquisa
  da Play Store. Um link partilha-se melhor do que "procura na loja".

### O que se perde, e importa saber já

Estas três não são detalhes — mudam itens concretos do backlog:

| Perda | Consequência real |
|---|---|
| **Sem tópicos de push** | No Android nativo, o telefone subscreve um tópico FCM e **não é preciso servidor nenhum**. O Web Push (VAPID) não tem tópicos: cada browser tem um *endpoint* de subscrição que temos de guardar e a quem temos de enviar um a um. **Isto anula o argumento que dei antes de "notificações sem estado"** — na web, notificar exige mesmo um serviço com estado. Estado, note-se, **não** identidade: ver Decisão 3. |
| **Push no iPhone só depois de instalar** | O Web Push funciona em iOS 16.4+, **mas só se o utilizador adicionar ao ecrã principal**. E o iOS não tem API para sugerir a instalação — tem de ser ensinado na interface (Partilhar → Adicionar ao ecrã principal). |
| **Sem escrita no calendário do telefone** | A web não tem API de calendário. O antigo item "adicionar todos os jogos de uma equipa ao calendário local" é **impossível**. Fica só o feed ICS subscritível — ver Decisão 4. |

Compensações que a web dá de volta: instalação sem loja, atualização instantânea, partilha por URL,
e um ecrã de detalhe de jogo que se abre com link direto (deep link de graça).

### Alternativas consideradas

- **React + Vite** — ecossistema maior e mais exemplos. É a alternativa razoável se preferires
  terreno mais pisado. Optei por SvelteKit por ter menos conceitos (sem hooks, sem `useEffect`) e
  produzir bundles menores, o que conta num pavilhão com 3G.
- **Next.js** — desenhado para SSR e servidores; aqui só queremos ficheiros estáticos.
- **Capacitor / TWA desde já** — desnecessário agora. Fica como ponte para as lojas (ver Decisão 5).
- **Kotlin + Compose** — a escolha anterior. Continua a ser a resposta certa *se e quando* a app
  precisar de execução em segundo plano, widgets ou integração profunda com o sistema.

## Decisão 3 — Não há login. (revisto a 03/10/2026)

**O login com Google sai do plano.** Estava lá desde a primeira lista de funcionalidades, e
quando o dono do projecto perguntou *"qual a mais-valia de ter um login, se a informação é
pública?"* a resposta honesta foi: quase nenhuma.

### O que o login dava, e o que custava

Dava **uma coisa só**: recuperar favoritos noutro dispositivo. Para quem tem um telemóvel —
a maioria dos pais que vão usar isto — vale zero.

Custava: o **primeiro componente com estado** do projecto, o **primeiro dado pessoal** que
passamos a guardar (um email, quando hoje não guardamos nada), ecrãs de eliminação de conta,
uma política de privacidade mais pesada, e a manutenção de um consentimento OAuth que
caduca. Trocar "nada guardado em servidor nenhum" por "sincronizar favoritos" é mau negócio.

### A correcção de uma frase que sustentava o item

A versão anterior desta decisão dizia que *"o argumento de que as notificações não precisam
de identidade deixa de ser verdade"*. **Está errado, e era o que mantinha o login vivo.**

As notificações precisam de **estado**, não de **identidade**. Uma subscrição de Web Push é
um `endpoint` que o browser gera; guarda-se esse endpoint com as equipas que quer seguir, e
envia-se para lá. O endpoint **é** o identificador. Nunca é preciso saber quem é a pessoa, e
desligar as notificações apaga o registo. Confundi "guardar algo" com "ter contas".

### E para o problema real — não perder os favoritos

Quem muda de telefone, ou quer as mesmas equipas no telemóvel do cônjuge, não precisa de
conta: precisa de **levar a lista consigo**. Um link que carrega os favoritos resolve isso
sem servidor e sem dados pessoais:

```
/clube?seguir=sub-13:parede-fc-b,seniores-masculinos:cd-paco-arcos
```

Partilha-se por WhatsApp, que é por onde esta app se espalha, funciona offline depois de
abrir, e não há nada para apagar depois. Fica como **W5.26**.

## Decisão 4 — O calendário é um feed ICS. Não havia escolha, e ainda bem. (nova)

A decisão que estava em aberto desde julho — feed ICS subscritível *vs* escrever eventos no
calendário do telefone — **fica resolvida pela plataforma**: a web não pode escrever no calendário.

O backend gera `/v1/{tenant}/{season}/team/{id}.ics`. O utilizador subscreve uma vez e a partir daí
o calendário dele corrige-se sozinho sempre que a federação adia um jogo — sem a app fazer nada e
mesmo que desinstale a PWA.

**Com que rapidez se corrige — verificado a 02/10, e importa:** o ritmo não é nosso, é de quem
serve o calendário. O **Google Calendar** relê os calendários subscritos a cada **~12 a 24 horas**,
não publica o intervalo e **não tem botão para forçar**. O **Apple Calendar** deixa o utilizador
escolher, e chega a cada 15 minutos.

A consequência desenha a funcionalidade: o ICS resolve bem *"ter a época toda no meu calendário"*
e resolve **mal** *"o jogo de amanhã mudou de hora"* — um adiamento à última hora pode levar meio
dia a chegar a um utilizador de Android. **Não substitui as notificações; torna-as necessárias.**
O ICS trata do que é previsível, o push do que é urgente.

**Consequência para o pedido "alteração após confirmação do utilizador":** como o ICS atualiza
sozinho, não há um evento nosso para "confirmar". A funcionalidade muda de forma, não desaparece:
a app **notifica** a alteração e mostra-a num ecrã de "alterações recentes" com o antes → depois.
O calendário do utilizador já ficou certo; a confirmação passa a ser um acto de leitura, não de
escrita. Ver W5.9–W5.11 no backlog.

## Decisão 5 — Caminho para as lojas, quando houver confiança (nova)

Não é preciso reescrever para chegar às lojas:

1. **Play Store: TWA** (Trusted Web Activity). Um invólucro fino que publica a própria PWA como app
   Android. Dias de trabalho, não semanas, e o código é o mesmo.
2. **App Store: Capacitor.** A Apple não aceita TWA; o Capacitor embrulha a PWA numa app nativa.
   Mais trabalho e a revisão da Apple rejeita invólucros que não acrescentem nada — precisa de
   alguma integração nativa a sério para passar.
3. **Nativo a sério** só se a app vier a precisar de widgets, execução em segundo plano ou
   notificações sem a fricção do iOS.

Só vale a pena decidir isto com utilizadores reais em cima. É exatamente o que a PWA permite: ter
utilizadores antes de escolher.

## Decisão 6 — As medições vivem em D1, e só as medições (nova a 09/10/2026)

**A app continua a ler ficheiros estáticos. Isto não é a base de dados da app.** Nada do que
está no D1 é servido a um telemóvel, e se o D1 desaparecer o site não muda uma vírgula: o que
se perde é a consola. Essa separação é o que mantém a Decisão 1 de pé — cliente fino que só lê
JSON do CDN.

Quem escreve, e o quê:

| escreve | onde | quando |
|---|---|---|
| observador (Worker, `cron`) | `observacao`, `pedido_fonte`, `estado` | de minuto a minuto, nas janelas de jogos |
| `_middleware.js` (Pages Function) | `visita` | a cada navegação, e 1 em 10 `meta.json` |
| `contar.js` (Pages Function) | `aparelho` | uma vez por aparelho e por dia |

Uma base de dados, três escritores, nenhum deles no caminho crítico de servir a app: as
Functions escrevem dentro de `waitUntil`, depois de a resposta já ter saído, e cada uma apanha
os seus erros. Uma medição perdida não é motivo para nada.

**Era KV e passou a D1** porque isto são tabelas e porque somar num chave-valor obriga a
ler-somar-escrever, que não é atómico — o raciocínio, com os números medidos, está em
`dados/esquema.sql` e em `docs/03-backlog.md`.

**O que fica de fora de propósito:** nada que identifique uma pessoa. Sem IP, sem cookie, sem
identificador, sem sessão. `aparelho` conta toques que o próprio aparelho decide mandar uma vez
por dia — ver `web/src/lib/presenca.ts` — e por isso não é possível saber se o aparelho de hoje
é o mesmo de ontem. É uma restrição de desenho e não uma configuração: a `/privacidade` promete
isto por escrito.

## Decisão 8 — A GitHub fica só com o código (decidida a 30/11/2026)

**O que aconteceu.** A 28/11/2026 a GitHub desactivou as Actions da conta: produção ficou com os
dados das 12:03, e às 16:52 havia oito jogos acabados sem resultado. A causa mais provável, não
confirmada pela GitHub: os termos das Actions proíbem usá-las como parte de um serviço permanente,
e o nosso ciclo ao vivo eram jobs de até 300 minutos, a pedir e a publicar de 30 em 30 s — ~42 h de
runner na semana de 21 a 28/11. Os termos valem também nos planos pagos e nos runners próprios,
por isso pagar à GitHub não resolve. A conta foi reposta a 29/11.

**A decisão do dono, a 28/11 e a 30/11/2026:** a GitHub fica com o código, o CI e a publicação da
app quando o código muda. As rondas de dados e os ciclos ao vivo saem todos — *"esta situação não
pode acontecer"*. O desenho dos leitores do ao vivo nacional (observações, fusão, escalonador) é a
Decisão 7, da sessão dos seniores; esta é a infraestrutura por baixo dela.

| fase | o quê | estado (revisto a 12/12/2026) |
|---|---|---|
| 1 | **Os dados no R2**: cada escritor envia só os ficheiros que mudou, e o `/v1` é servido do R2 por uma Function no mesmo endereço | **feita**: o site de testes lê do balde dele desde 04/12, e **produção desde 11/12/2026 às 18:25** (#319) |
| 2 | **O raspador num contentor da Cloudflare** (Containers, no Workers Paid), lançado pelo relógio; a ronda e o ao vivo da APL saem das Actions | **feita em DEV**: a ronda do site de testes corre no contentor (04/12), o piloto ao vivo correu sem erros (05–06/12 e 08/12), o modo automático planeou da agenda (10/12). **Em produção, por construir** — ver "A fase 2 em produção" |
| 3 | **Os dados saem do git**: acabam os commits "Dados:"; o R2 é a fonte, a fotografia diária o histórico, e os testes lêem uma fotografia datada (T9 da auditoria de 29/11) | por fazer |
| 4 | **A GitHub só com o CI e a app**: os segredos de produção num ambiente `producao` preso ao `main` (T2), e o **repositório fecha-se** (decisão do dono a 10/12/2026) | por fazer |

**As decisões do dono a 30/11/2026:** subscreve o Workers Paid ($5/mês); o `/v1` passa por uma
Function, e a regra do `AGENTS.md` foi reescrita no mesmo commit; os dados saem do git; e no
fim-de-semana de 5–6/12, com o contentor por fazer, o ao vivo continua nas Actions, mais leve —
com a fase 1 feita, cada volta envia meia dúzia de ficheiros em vez de reenviar o site.

### A migração de produção — o calendário (revisto a 12/12/2026)

**Porque existe.** A 10/12/2026 o dono disse que sentia que andávamos em círculos, e tinha razão:
de 04/12 a 10/12 todos os PRs foram para o DEV ou à volta dele, e nenhum aproximou produção
das fases 1 e 2. No mesmo dia: *"por mim avançava já hoje com tudo"*. A 11/12 a fase 1 foi a
produção, uma semana antes do que este calendário dizia.

**A 11/12 o dono perguntou se íamos fazer mais testes à mesma coisa, e a resposta foi não.** O
que o DEV podia provar já provou: a ronda, o ao vivo até ao apito final e o plano tirado da agenda.
O que falta — muitos jogos ao mesmo tempo, um dia inteiro sem ninguém, o contentor a morrer a meio
— só se prova a correr, e prova-se em produção **com as Actions de rede**, e não com um segundo
leitor da APL no DEV a duplicar os pedidos.

| quando | o quê | quem |
|---|---|---|
| 11/12 (sex) | **A fase 1 em produção** (#319): o balde, a semente (2453 ficheiros), a ligação `DADOS_V1`. **Feito** | dono e eu |
| 12–13/12 (62 jogos) | O primeiro fim-de-semana de produção a ler do R2. Sábado às 18:00: 35 jogos, 1720 pedidos à APL, 0 falhados, o ao vivo a chegar ao balde num segundo | — |
| 13/12 (dom, depois dos jogos) | **A troca**, antecipada pelo dono a 12/12 para haver a segunda para testar: o contentor de produção publicado (#324), o arquivo semeado a partir do `main`, o modo automático ligado às 22:43, as Actions caladas pela variável `DADOS_NO_CONTENTOR`. **Feito** — ver "Fase 2 em produção — a troca" | dono e eu |
| 14–18/12 (1 jogo/dia) | **A semana de prova**, com a rede de emergência nas Actions; e os cortes nos pedidos das rondas que a troca pôs à vista (124 pedidos numa ronda uma hora depois de outra de 112) | eu; o dono valida |
| 19–20/12 (21 jogos) | **Primeiro fim-de-semana com o ao vivo fora das Actions**, com a ronda de emergência nas Actions pronta a correr do mesmo arquivo | — |
| 23/12 a 08/01 (0 jogos) | **A fase 3 por inteiro** (os testes lêem uma fotografia datada, o `/v1` sai do build do site) **e a 4** (o ambiente `producao`, o repositório fechado, #316) | eu, com o dono a validar no fim |
| 09–10/01 (59 jogos) | Primeiro fim-de-semana inteiro na arquitectura nova | — |

### A fase 2 em produção — o desenho (12/12/2026)

**A fase 2 e o princípio da fase 3 vão juntas, e não há maneira de as separar.** Hoje o estado de
produção vive no git: o ciclo ao vivo e as rondas partem da árvore commitada e commitam o que
mudou. O contentor não tem disco que fique; parte de um arquivo no balde e volta a guardá-lo, como
no site de testes. No dia em que o contentor passar a escrever, a árvore do git deixa de ser a
mais nova — e qualquer coisa que parta dela, uma ronda nas Actions ou uma publicação que envie o
pré-jogo ao R2, **põe dados velhos por cima dos novos**. Foi o defeito de 29/11, e o de 05/12 no
site de testes. Por isso, na troca, quem parte do git deixa de escrever no balde, e os commits
"Dados:" acabam.

**As peças, uma por PR:**

1. **Um Worker por ambiente, com o mesmo código.** O `worker/raspador` ganha um ambiente
   `producao` no `wrangler.toml`: o Worker `ok4sticks-raspador`, o objecto `producao` na UE, o
   balde `ok4sticks-dados`, a origem `producao` na consola, e o ao vivo a um pedido por segundo e
   com todos os jogos do plano. O de DEV fica como está: balde de testes, meio pedido por segundo,
   e só os jogos escolhidos. O que muda entre os dois vem do ambiente, e não de constantes no
   código.
2. **"PRODUÇÃO · Publicar o contentor"**, a partir do `main`, como o relógio desde 16/10. **Recusa
   publicar com o contentor a correr**, porque publicar interrompe-o: no DEV isso era uma regra
   escrita; em produção é o jogo de alguém.
3. **A semente do arquivo:** uma opção do "Dados" que faz o `estado/v1.tar.gz` do balde de
   produção a partir da árvore commitada — 0 pedidos à APL. Corre-se uma vez, na troca, depois da
   última ronda das Actions. Fica fora do `v1/`, e por isso a Function nunca o serve.
4. **A ronda de emergência nas Actions, do mesmo arquivo.** O mesmo `hoquei.contentor`, a correr
   num runner da GitHub em vez de na Cloudflare: lê o arquivo do balde, faz a ronda ou o ao vivo, e
   guarda-o. **Antes de começar, desliga o modo automático e cancela o plano do contentor**, para
   nunca haver dois escritores. É a rede do primeiro fim-de-semana, e lança-se à mão ou pelo
   relógio quando o contentor não der sinal.
5. **A troca no relógio:** uma variável diz-lhe se as rondas e o ao vivo são das Actions ou do
   contentor. Com o contentor, o relógio deixa de lançar o `dados.yml` e o `aovivo.yml`, e passa a
   vigiar: se um jogo estiver sem resultado ou o contentor sem dar sinal, avisa e lança a ronda de
   emergência. **Voltar atrás é mudar a variável** — com um passo antes: o arquivo do balde volta
   ao git num commit, para as Actions partirem do estado mais novo.
6. **O "Dados" depois da troca** fica com o que não depende dos dados: publicar o site quando o
   código muda, sem enviar nada ao R2. A fotografia diária passa para a ronda da noite do
   contentor, que tem o arquivo.

**O que a troca muda na APL.** As rondas da grelha (de 2 em 2 h ao fim-de-semana, de 6 em 6 h à
semana) dão lugar ao desenho que o dono pediu a 06/12: uma ronda às 23:30, o ao vivo de cada jogo
e uma ronda 40 min depois de cada bloco. Num dia com um jogo às 14:00 a grelha pedia ~700; o
contentor pede ~210 a 250 (estimado a 06/12). O ao vivo é o mesmo: um pedido por segundo, uma
ficha por jogo a decorrer de 30 em 30 s.

**Os dois segredos novos, do dono:** a `CHAVE_CONTENTOR_PRODUCAO`, que lança o Worker de produção
e não é a do DEV; e nada mais — a chave do balde de produção já existe (`R2_CHAVE_ID`,
`R2_CHAVE_SEGREDO`), e a da Cloudflare para os Workers também (`CLOUDFLARE_TOKEN_CONTENTOR`).

### Fase 1 — como funciona

- **`web/functions/v1/[[caminho]].js`** lê o objecto do balde ligado como `DADOS_V1`, com os
  cabeçalhos que o `_headers` dava ao estático (`web/src/lib/v1.js`, com testes), uma cópia de 5 s
  em cada centro de dados, `ETag` e `304`. **Sem a ligação, ou sem o ficheiro, serve o estático**:
  publicar a Function não muda nada até a ligação existir. **Voltar atrás é tirar a ligação e
  publicar outra vez** ("só publicar o código", 0 pedidos): a Cloudflare só aplica uma ligação
  nova, ou a falta dela, a partir da publicação seguinte. Até 03/12/2026 estava aqui escrito que
  tirá-la bastava, sem publicar; a documentação das ligações do Pages diz o contrário.
  Responde com `X-Dados: r2`, que é por onde os escritores sabem que o site já lê do R2.
- **`scraper/src/hoquei/r2.py`** envia pela API S3 do R2, assinada à mão (com o teste dos exemplos
  publicados pela AWS). **Cada escritor envia só o que ele próprio mudou**: tira um retrato antes de
  trabalhar e envia o que mudou desde aí. Comparar com o R2 diria "diferente" também quando o R2 tem
  a versão mais nova do outro escritor — o defeito de 29/11 noutra forma.
- **O ciclo ao vivo** (`scripts/aovivo.sh`) pergunta ao site se ele já lê do R2. Enquanto não, publica
  no Pages como sempre; a partir daí só envia ao R2, e acaba o deploy de ~17 s dentro de cada volta.
  Um envio que falha fica pendente e repete-se na volta seguinte; três seguidos fazem a corrida sair
  vermelha (T4), e sem a chave do R2, com o site a ler dele, nem arranca. O código novo compara-se com
  o último trazido, e não com o `HEAD` (T5).
- **O que fica por resolver entre os dois escritores, e é escrito.** A ronda envia os ficheiros que
  mudou minutos depois de os ler, e alguns — o `agenda.json`, quase sempre — vão por cima de uma
  versão do ciclo ao vivo mais nova. O ciclo, quando chegam os dados da ronda, relê os jogos sem
  resultado e compara com o balde uma vez (`--tudo`), e o que tiver de mais novo volta a ir. A janela
  é uma volta ou duas, como era com o Pages. Fecha-se de vez com a Decisão 7, em que um escritor só
  decide cada ficha.
- **O que um escritor apaga apaga-se no R2** — um `prejogo/` de um jogo que saiu da agenda —, e só o
  que ele próprio tinha no retrato. O site de testes, que tem um escritor só, apaga o que o balde
  tiver a mais.
- **A ronda** (`dados.yml`) envia ao R2 antes de comitar; uma falha pára a ronda, e a seguinte volta
  a ter os mesmos ficheiros como mudados. **Só publicar não envia nada**, nem o pré-jogo que refaz das
  fichas commitadas, porque o balde pode ter coisas mais novas; e por isso a verificação de "não
  recuar" do #269 deixa de travar entregas quando o site lê do R2.
- **O site de testes** tem o seu balde, `ok4sticks-dados-testes`, ligado no ambiente Preview do
  Pages. Lá há um escritor de cada vez, e por isso compara-se com o balde (`--tudo`).

**O custo, e porque é que o plano pago vem primeiro.** Cada pedido ao `/v1` é uma invocação **logo
que o `_routes.json` novo é publicado**, com ou sem a ligação ao balde: 10 milhões por mês incluídos no plano pago, e
$0,30 por milhão a mais. O tráfego do `/v1` não está medido — desde 13/10 não passava pelas
Functions —, e passa a estar, nas análises do Pages, a partir do primeiro dia.

### Fase 1 — a activação, por esta ordem

**DEV primeiro (decisão do dono a 03/12/2026):** a arquitectura nova começa só no site de testes, e
vai a produção depois de vários testes positivos. Os passos 1 a 4 são do DEV e não mexem em
produção; o 5 e o 6 só depois de o dono dizer *validado*. Por isso a fase 1 já não chega a produção
antes de 5–6/12, como estava previsto a 30/11: até à migração, o ao vivo de produção continua nas
Actions a publicar o site.

1. **O dono subscreve o Workers Paid** no painel da Cloudflare (feito a 03/12/2026). Era a condição
   para isto ir ao `main`: no plano grátis, o `_routes.json` novo põe cada sondagem de dados a
   contar para os 100 000 pedidos por dia, e foi assim que caímos a 13/10.
2. **O balde do site de testes**, `ok4sticks-dados-testes`, sem jurisdição: o `r2.py` fala com
   `<conta>.r2.cloudflarestorage.com`, e um balde na jurisdição da UE só responde em `.eu.`.
3. **O dono cria uma chave do R2 só para esse balde**, com leitura e escrita de objectos, e guarda-a
   na GitHub como `R2_TESTES_CHAVE_ID` e `R2_TESTES_CHAVE_SEGREDO`. Só o "DEV · Site de testes" a
   usa; uma chave de testes com o nome da de produção acabaria um dia a servir a produção.
4. **A ligação** `DADOS_V1` → `ok4sticks-dados-testes` no ambiente **Preview** do Pages, e um merge
   no `dev` que publique — uma ligação nova só vale a partir da publicação seguinte. Valida o dono.
5. **Produção, quando o DEV estiver validado:** o balde `ok4sticks-dados` e uma chave só para ele,
   guardada como `R2_CHAVE_ID` e `R2_CHAVE_SEGREDO` — os nomes que a ronda e o ciclo ao vivo de
   produção já lêem. Depois a semente, num dia sem jogos: o "Dados" com **Só publicar** e **Encher
   o balde do R2** ligados envia-lhe os dados commitados (`enviar --tudo`), 0 pedidos à fonte.
   **Feito a 11/12/2026:** 2453 ficheiros em 162 s, 0 falhas.
6. **Produção:** ligação `DADOS_V1` → `ok4sticks-dados` no ambiente **Production**, e uma publicação.
   O `verificar_producao.py` confirma; o `X-Dados: r2` no `meta.json` é o sinal. **Feito a
   11/12/2026, às 18:25:** `X-Dados: r2`, a agenda e as tabelas iguais byte a byte às commitadas, as
   8 verificações a passar. O código foi ao `main` fora da entrega de segunda, no #319, por decisão
   do dono a 10/12: *"por mim avançava já hoje com tudo"*.

### Fase 2 — o que se mediu antes de escolher o contentor (etapa 2a, 03/12/2026)

**Sem um pedido à APL.** `hoquei.ensaio` corre a ronda inteira (`publicar`) contra as páginas de
`data-samples/paginas/`, com a rede fechada: a `Fonte` responde com páginas gravadas e qualquer
outro pedido rebenta. As páginas são sempre as mesmas, por isso o que se mede é o número de páginas
e de jogos de uma ronda, não o conteúdo de cada uma. Num Mac de 03/12/2026, com a amostra de 37
provas:

| ronda | páginas que pediria | CPU | memória de pico | trabalho sem esperas |
|---|---|---|---|---|
| a frio, destino vazio | 300 (224 fichas) | 6,9 s | 65 MiB | 10 s |
| normal, sobre os 823 jogos publicados | 136 (61 fichas) | 4,3 s | 101 MiB | 12 s |

**E dentro da imagem**, no "DEV · Ensaio do contentor", com `--network none` e os limites de cada
instância (a ronda a frio; a imagem tem 77 MB):

| instância | trabalho sem esperas | por página | memória de pico |
|---|---|---|---|
| `lite` (1/16 de vCPU, 256 MiB) | 100 s | 0,33 s | 54 MiB |
| `basic` (1/4 de vCPU, 1 GiB) | 27 s | 0,09 s | 54 MiB |

A `Fonte` espera um segundo **desde o pedido anterior**, e o trabalho entre dois pedidos cabe nesse
segundo em vez de se lhe somar: a 0,33 s por página, a `lite` não atrasa a ronda, que dura o que
dura a 1 pedido por segundo (~300 s a frio). Uma volta do ciclo ao vivo, com os 15 jogos do pico,
são ~5 s de trabalho em 30.

**O que isto quer dizer para o tamanho.** A instância mais pequena, a `lite`, tem 1/16 de vCPU,
256 MiB e 2 GB de disco. A memória sobra duas vezes e meia, e o `/v1` inteiro ocupa 19 MB. O CPU é
o que aperta: ~23 ms por página no Mac davam ~0,4 s numa 16.ª parte de um processador, e dentro da
imagem mediram-se 0,33 s (tabela acima). **A recomendação é a `lite`**, e a `basic` fica como
saída se o trabalho por página passar do segundo — por exemplo, se a Cloudflare der menos CPU do
que o `--cpus` do Docker.

**O que a documentação dos Containers diz, lida a 03/12/2026:**
- **Não há tempo máximo** para uma instância, mas a Cloudflare não garante nenhum: reinicia
  máquinas "a um ritmo irregular", e numa paragem planeada manda SIGTERM com um tempo que a
  documentação não diz. O disco começa vazio a cada arranque. **O estado vive no R2**, e um ciclo
  interrompido recomeça da última volta — já era o desenho da Decisão 7.
- **A região:** com a política `durable_object`, a instância corre onde a jurisdição do Durable
  Object deixa; um namespace com `jurisdiction("eu")` prende-a à UE. É inferência de duas páginas,
  não uma garantia escrita, e prova-se a correr.
- **O IP de saída:** a documentação não diz se é fixo ou partilhado. A internet está fechada por
  omissão (`enableInternet: false`), e abre-se só para os anfitriões das fontes.
- **O custo:** cobra-se de 10 em 10 ms enquanto corre. O plano pago inclui 25 GiB-hora de memória,
  375 vCPU-minuto e 200 GB-hora de disco por mês. Uma `lite` dez horas por dia, todos os dias, passa
  o incluído em ~$0,45 de memória e ~$0,10 de disco por mês, mais o CPU — contas nossas, não da
  documentação.
- **A imagem** tem de ser `linux/amd64`. O `wrangler deploy` constrói-a com o Docker local, ou nos
  Workers Builds da Cloudflare; uma imagem já num registo dispensa o Docker.

### Fase 2 — a etapa 2b: o contentor na Cloudflare, ainda sem pedidos (03/12/2026)

O dono escolheu a 03/12/2026 que a imagem vai para a Cloudflare pela GitHub, como o relógio. O
"DEV · Publicar o contentor" publica o Worker `ok4sticks-raspador-dev` a partir do `dev`, com a
imagem do `contentor/Dockerfile`, e pede-lhe que corra o ensaio; a corrida só fica verde se o ensaio
acabar com código 0.

- **Um objecto só, e por isso um contentor de cada vez**, na jurisdição da UE
  (`env.RASPADOR.jurisdiction('eu')`): a fonte aguenta um pedido por segundo, e dois raspadores ao
  mesmo tempo eram o dobro.
- **A internet do contentor fechada** (`enableInternet: false`): o ensaio não pede nada, e assim
  nem pode. Abre-se na 2c, só para a ronda — ver lá porque não dá para a abrir só para a fonte.
- **Só quem tem a chave o lança** (`CHAVE_CONTENTOR`): o Worker está num endereço público.
- **Dois segredos do dono:** `CLOUDFLARE_TOKEN_CONTENTOR`, uma chave da Cloudflare só para os
  Workers e os Containers, separada da que publica o site; e o `CHAVE_CONTENTOR`. Sem eles a corrida
  avisa e não publica nada.
- **O que esta etapa prova:** que a imagem corre na Cloudflare, quanto demora lá o ensaio (no CI,
  com os limites da `lite`, foram 100 s), e em que região a instância arrancou.
- **A primeira publicação, a 04/12/2026, publicou e não ensaiou.** O token chegou: a imagem
  (77 MB) foi para o registo da Cloudflare e o Worker publicou com o wrangler 4.150.0, sem
  permissões em falta. O pedido de ensaio saiu 0,1 s depois e recebeu `error code: 1042` da própria
  Cloudflare, e não do Worker; dez segundos depois o `/estado` já respondia. O passo aceitava
  qualquer resposta como lançamento, e foi esse o defeito: agora só conta a que traz o JSON do
  Worker, e tenta durante 2 minutos.
- **A segunda, no mesmo dia, ensaiou e acabou com código 0** — e o código 0 não chegou para dar a
  etapa por medida. O painel confirmou o que interessava: a instância arrancou em **Milão** (a
  jurisdição da UE funciona), com **1/16 de vCPU e 256 MiB** (a `lite`), e viveu **9 s**, das
  00:14:15 às 00:14:24 UTC. No CI, com o `docker --cpus 0.0625`, o mesmo ensaio levou 100 s. Ou a
  `lite` não é um tecto tão duro como o do Docker, ou a ronda não correu inteira, e o painel não
  deixou distinguir: os registos só tinham os eventos do Worker, sem a linha que o ensaio escreve, e
  as métricas de uma vida de 9 s marcavam 0,88 MiB e 0 % de CPU. Por isso o ensaio passou a correr
  por `exec` dentro do contentor, e a sua linha de medida volta ao Worker e aparece no resumo da
  corrida na GitHub; sem ela, a corrida falha.
- **A terceira, ainda a 04/12/2026, mediu a ronda inteira — e fecha a 2b.** No resumo da corrida:

  | | na Cloudflare, `lite` | no CI, `docker --cpus 0.0625` |
  |---|---|---|
  | páginas que pediria (fichas) | 300 (224) | 300 (224) |
  | CPU | 5,85 s | — |
  | trabalho, sem as esperas | **5,96 s** | 100 s |
  | memória de pico | **53,2 MiB** de 256 | 54 MiB |
  | ficheiros escritos | 257 | — |
  | da chamada ao fim, com o arranque | 12,4 s | — |

  **A `lite` da Cloudflare não é um tecto de 1/16 de vCPU, pelo menos neste ensaio:** 5,85 s de
  CPU em 5,96 s de parede é um núcleo inteiro. A documentação não diz se é um mínimo garantido com
  folga ou uma folga que pode desaparecer, por isso a decisão não conta com ela: mesmo travada como
  no CI, a ronda cabe na `lite`, porque é o segundo entre pedidos que manda. A ronda a frio
  demora o que a fonte deixa, 300 s; o trabalho cabe dentro das esperas. **Fica a `lite`.**
  A memória deixa 200 MiB de folga, e é ela, e não o tempo, que pediria a `basic`.

### Fase 2 — a etapa 2c: a ronda do site de testes no contentor (04/12/2026)

Aprovada pelo dono a 04/12/2026. O botão **"DEV · Ronda no contentor"** manda o contentor fazer a
ronda normal do site de testes — **~40 pedidos à APL** fora de jornada, a um por segundo, contados
na consola como os do botão do site de testes (`ORIGEM_RONDA=testes`). Só no botão: zero pedidos
quando ninguém está a testar. O código está em `scraper/src/hoquei/contentor.py`.

- **O estado vem do balde e volta para lá.** O contentor não tem disco que fique, por isso lê o
  arquivo do `/v1` e dos emblemas do site de testes, faz a ronda, guarda o arquivo e envia os
  ficheiros que mudaram. O site serve-os do balde logo a seguir, **sem publicar o Pages**.
- **O arquivo mudou de balde**, de `ok4sticks-historico/testes/v1.tar.gz` para
  `ok4sticks-dados-testes/estado/v1.tar.gz`: a chave de testes que o contentor recebe só chega ao
  balde de testes. Fica fora do `v1/`, e a Function não o serve. O "DEV · Site de testes" lê do
  sítio novo, e enquanto lá não houver nada lê do antigo e guarda no novo na mesma corrida.
- **Dois escritores do mesmo arquivo, nunca ao mesmo tempo**: os dois workflows partilham o grupo
  de `concurrency` `ramo-dev`.
- **O arquivo guarda-se antes dos ficheiros.** O "DEV · Site de testes" publica o balde a partir do
  arquivo com `--tudo --apagar`; se o envio dos ficheiros falhar, o botão seguinte repara o balde.
  Ao contrário, punha os ficheiros velhos por cima dos novos.
- **Nunca do vazio**: sem arquivo no balde, a ronda recusa — uma ronda normal por cima de nada
  leria a época inteira, ~560 pedidos.
- **A internet só abre para a ronda**; o ensaio continua fechado. O que a Cloudflare oferece é
  ligar ou desligar a internet do contentor, e não uma lista de destinos: com ela ligada, o
  contentor chega à fonte, ao R2 e à consola, que são os três de que precisa.
- **Os emblemas de uma equipa nova** entram no arquivo, mas o site de testes só os mostra depois da
  publicação seguinte do Pages: são ficheiros do site, e não do `/v1`.

### Fase 2 — o piloto ao vivo no site de testes (05–06/12/2026)

**Decisão do dono a 04/12/2026**, entre três opções com o custo escrito: seguir ao vivo no site de
testes **uns poucos jogos escolhidos por ele**, lidos pelo contentor, ao lado do ciclo de produção.
As outras duas eram seguir todos (~5 000 pedidos a mais no sábado) ou esperar pelo leitor único.

- **Custo à APL: ~150 pedidos por jogo seguido** — estimativa, não medida: um pedido por volta de
  30 s durante o jogo e a convocatória antes. Quatro jogos por dia são ~600.
- **A meio ritmo**: um pedido de 2 em 2 s (`--intervalo 2`). É a conta das ligas nacionais ao lado
  do ao vivo: meio pedido por segundo de cada leitor.
- **Só os escolhidos** (`cli aovivo --so-jogos`). A agenda fica inteira; a escolha só decide quem
  se vai buscar. Produção não passa nenhuma das duas opções, e nada muda para ela.
- **O despertador é da Cloudflare**: o dono entrega o plano (ids e horas) uma vez, e o Durable
  Object acorda 30 min antes de cada jogo, lança o contentor e, enquanto ele corre, acorda de 10
  em 10 min para ver se continua vivo. Esperar sem contentor não custa nada. É o primeiro passo do
  que a fase 4 faz em grande: a GitHub fora da decisão de quando trabalhar.
- **Dez minutos entre duas corridas, no mínimo**, para um contentor que saia logo não ser
  relançado de 5 em 5 s a noite inteira.
- **O contentor avisa o Worker em cada volta** (`/progresso`), e é pelo aviso final que o
  despertador sabe que a corrida acabou, mesmo que o objecto tenha sido despejado a meio.
- **Não se funde nada no `scraper/` nem no `worker/raspador/` durante o piloto**: o "DEV · Publicar
  o contentor" publica a cada merge, e publicar com o contentor a correr interrompe-o.
- **Medido a 08/12/2026**, já com o pré-jogo de 5 em 5 min (B9.34): três jogos das 14:30 às
  16:12, 219 voltas, **303 pedidos** (300 fichas e 3 tabelas), ~100 por jogo e não os ~150 da
  estimativa; 68,7 MiB de memória no pico; o contentor parou sozinho quando os três terminaram.
- **O plano entrega-se no botão "DEV · Seguir jogos no contentor"** (`contentor-seguir.yml`),
  desde 09/12/2026: os números dos jogos, e a hora sai da agenda do site de testes
  (`scripts/plano_do_contentor.py`), sem pedidos à APL. O mesmo botão vê o estado, cancela o
  plano e liga ou desliga o modo automático. Nasceu de o dono estar fora do Mac a 08/12 e o plano
  só se poder entregar com um `curl` e a chave à mão.

### Fase 2 — o modo automático: rondas marcadas pelos jogos (06/12/2026)

**Pedido do dono a 06/12/2026**, depois de ver o diagrama de todas as idas à APL num dia com um
jogo: *"uma ronda noturna para identificar as provas, e depois para cada prova, as chamadas de 30
em 30 segundos"*. Hoje produção faz a grelha do relógio — uma ronda de 2 em 2 h ao fim-de-semana,
de 6 em 6 h à semana —, e num dia com um jogo às 14:00 isso dá ~700 pedidos, a maior parte em
rondas marcadas pelo relógio e não pelos jogos. O contentor passa a fazer o desenho que ele descreveu, e mede-se
no site de testes **antes** de tocar no relógio de produção.

- **Uma ronda às 23:30** (o `cron` do `worker/raspador`), a mesma hora do fecho de produção, com
  a revisita dos boletins e do Mérito (`--noite`). Se um jogo das 22:00 ainda estiver a ser
  seguido, fica pendente e corre quando o contentor ficar livre.
- **O plano sai dessa ronda** (`contentor.plano_da_agenda`): os jogos com hora entre 3 h atrás e
  36 h à frente, sem os terminados. O dono deixa de o entregar à mão. Medido de 01/10 a 06/12: a
  agenda da noite acertou em 691 de 692 jogos — um mudou de dia, e 6 foram adiados, que o
  pré-jogo de 5 em 5 min (B9.34) larga sozinho.
- **O ao vivo de cada jogo** é o que já era: o despertador acorda 30 min antes e lança o contentor.
- ~~**Uma ronda 40 min depois do último jogo de cada bloco**~~ — **substituída a 17/12/2026** pela
  ficha de cada jogo até ao boletim e pela tabela depois do último jogo da prova (secção "As
  leituras seguem os jogos", abaixo). O que se segue é o desenho de 06/12: dentro da mesma corrida, e nunca mais
  de 2 h depois do primeiro. É ela que traz a classificação, o boletim e os jogos que não se
  seguiram. Dois jogos às 14:00 e um às 14:30 dão **uma** ronda, às ~16:10, e não três.
- **Os terminados acumulam-se entre avisos**, e o `fim` de uma corrida antiga já não passa para a
  seguinte: no piloto, a lista do domingo perdia os jogos de sábado, e um `fim` velho podia dar
  por acabada uma corrida nova.
- **Um histórico das últimas 40 corridas** no `/estado`, para a medição se ler sem consola.

**Desligado por omissão** (`POST /automatico {"ligado": true}` liga-o). Ligado, e enquanto
produção correr ao lado, **a APL recebe os pedidos do site de testes além dos de produção**: ~59
à noite, ~95 a 135 por jogo seguido e ~59 por bloco. Num dia com um jogo são ~210 a 250 pedidos a
mais; com três jogos em bloco, ~400 a 520. Por isso liga-se para uma medição com data, decidida pelo dono, e
desliga-se a seguir. O que se mede é o que faz a troca valer: quantos pedidos, se a ronda depois
do bloco traz tudo o que a grelha trazia, e quanto tempo de contentor custa.

**O que fica para a fase seguinte:** a ronda depois do bloco é a completa, as 59 páginas, e não só
as provas que jogaram. Pedir só essas pede que o `publicar` aceite uma lista de provas, e isso
mexe no raspador de produção. Faz-se depois de a medição dizer que o desenho serve.

**O que tira este segundo leitor é o leitor único**, proposto ao dono a 04/12/2026 e ainda por
decidir: uma leitura da APL, e o que se reparte entre ambientes é a página lida e não o JSON, para
cada um a interpretar com o seu código — senão o site de testes voltava a depender do raspador de
produção, que é o que o dono recusou a 30/10/2026.

### Fase 2 em produção — a troca (domingo, 13/12/2026, depois dos jogos)

**A data é do dono, a 12/12/2026:** *"no decorrer da próxima semana temos 1 jogo em cada dia (à
exceção de sexta), e se fizermos o deploy no domingo após os jogos, temos a segunda-feira para
testar a nova solução, e corrigi-la durante a semana com poucos jogos"*. O desenho e as razões
estão na secção "A fase 2 em produção — o desenho (12/12/2026)", acima; aqui ficam as peças e
a ordem da troca.

**Feita a 13/12/2026, às 22:43**, e a primeira ronda do contentor correu às 23:30 com código 0:
124 pedidos, 111 MiB, o plano com o jogo de segunda, e o site a servir o que ela escreveu
(`X-Dados: r2`). Antes da troca apareceu um bloqueio que não estava no guião: as rondas das 18:00,
20:00 e 22:00 tinham abortado num teste do pré-jogo preso a um número (#328), e o git estava nos
dados das 16:04. Semear assim punha o contentor a arrancar de um estado velho; corrigiu-se o teste,
correu-se uma ronda à mão, e só depois se semeou.

**A rede fica até ao fim da semana de 14/12**, por decisão do dono a 13/12: *"no final da semana se
tudo estiver a correr bem, tiramos a rede"*.

**A fase 2 e o princípio da fase 3 vão juntas.** No dia em que o contentor escreve, a árvore do git
deixa de ser a mais nova, e quem partir dela põe dados velhos por cima dos novos. Por isso, na
troca, as rondas e o ao vivo das Actions calam-se, e os commits "Dados:" acabam.

| peça | onde |
|---|---|
| O Worker `ok4sticks-raspador`, com o balde de produção, a origem `producao` e o ao vivo de todos os jogos a um pedido por segundo | `worker/raspador/wrangler.producao.toml`, `AMBIENTES` em `src/regras.js` |
| Quem o publica, a partir do `main`, e recusa com o contentor a trabalhar | "PRODUÇÃO · Publicar o contentor" (`contentor-producao.yml`) |
| A semente do arquivo, a emergência nas Actions e o caminho de volta | "PRODUÇÃO · Contentor — troca e emergência" (`contentor-troca.yml`), e `semear`/`trazer` no `hoquei.contentor` |
| O interruptor | a variável do repositório `DADOS_NO_CONTENTOR`: a `sim`, o `dados.yml` não pede, não comita e não escreve no balde, e o `aovivo.yml` não corre |

**A troca, por esta ordem**, depois da ronda das 22:00 e antes das 23:30:

1. **O dono** cria o segredo `CHAVE_CONTENTOR_PRODUCAO`, e funde a 1.15 e este PR. O push publica o
   site ("Só publicar", 0 pedidos), o observador e o contentor de produção, que corre o ensaio
   (0 pedidos, não escreve no balde). As três corridas têm de ficar verdes.
2. **O dono** põe a variável `DADOS_NO_CONTENTOR` a `sim` (Settings → Secrets and variables →
   Actions → Variables). A partir daqui as Actions não escrevem.
3. "Troca e emergência" → **semear o arquivo a partir do git**. Recusa com uma ronda das Actions a
   correr ou em fila, confirmada pelo id e perguntada 3 vezes (ver abaixo, 17/12). 0 pedidos.
4. "Troca e emergência" → **ligar o contentor**. Recusa sem a variável a `sim`.
5. **A prova**, às 23:30: o `/estado` do contentor com a ronda `codigo 0` no histórico e o plano com o
   jogo de segunda; o `meta.json` do site com o `generated_at` dessa ronda; a consola a contar os
   pedidos com a origem `producao`.

**Voltar às Actions:** "troca e emergência" → **desligar o contentor**, depois **trazer o arquivo de
volta ao git** (comita no `main` o estado mais novo), e a variável a `nao`. A ronda seguinte das
Actions parte dele.

**A rede do primeiro fim-de-semana:** a **ronda de emergência** e o **ao vivo de emergência**, nas
Actions, a partir do mesmo arquivo. Desligam primeiro o contentor, para nunca haver dois escritores.
O observador continua a vigiar a idade dos dados e os jogos sem resultado, como antes, e é ele que
avisa.

**O que fica para depois da troca:** o relógio continua a lançar o `dados.yml` e o `aovivo.yml`
nas horas de sempre — saem sem pedir nada, e o `dados.yml` das 23:30 tira a fotografia do dia a
partir do arquivo do balde. Ensiná-lo a vigiar o contentor e a lançar a emergência sozinho é a peça
seguinte, com a semana de poucos jogos para a fazer.

**A medição do intervalo por escalão (desde 14/12/2026).** Ao intervalo o ciclo ao vivo pede a
ficha de 30 em 30 s, como em tempo de jogo, e o dono propôs deixar de pedir e voltar um ou dois
minutos antes do fim — com o tempo de cada escalão, porque varia. A ficha não guarda a hora do
intervalo, por isso o ciclo passou a escrevê-la no arquivo privado do contentor
(`medicoes/intervalos.jsonl`, ver `hoquei.intervalos`), 0 pedidos. Lê-se com "troca e emergência" →
**medir os intervalos**, que dá a mediana por escalão. Foi ao `main` sem esperar pela entrega de
21/12, por decisão do dono a 14/12: entre o Natal e 09/01 quase não há jogos, e a medição só
começaria em janeiro.

**Uma volta que falha não pára o ciclo, e o erro fica onde se lê (desde 16/12/2026).** Na noite de
16/12 o ciclo ao vivo do contentor parou duas vezes, ~10 min de cada, com 3 e 2 jogos a decorrer: nas
Actions cada volta era um processo e uma falha só atrasava a seguinte, e no contentor são todas o
mesmo processo — uma excepção numa volta acabava com a corrida. E **não se soube porquê**: o erro da
primeira ficou só no registo `ultimo` do Worker, que a corrida seguinte apagou, e a segunda morreu sem
o Worker receber o fim do `exec` e não deixou linha nenhuma no histórico. Desde então:

| onde | o que fica |
|---|---|
| o ciclo (`contentor.aovivo`) | uma volta que falha regista-se e o ciclo continua; só desiste ao fim de `FALHAS_SEGUIDAS_MAX` (10, 5 min) seguidas, com código 1, e o despertador relança |
| `medicoes/erros.jsonl`, no arquivo | cada falha com a hora, a volta, o sítio do nosso código e o rasto inteiro |
| o `/estado` do Worker | `erros`: as últimas 30 voltas que falharam; e no `historico` cada corrida com `erro`, `onde` e `motivo` |
| corrida perdida | quando a seguinte arranca e a anterior ainda diz "a correr", fica no histórico como "sem registo do fim", com o último aviso dela |
| "ver o estado" | o resumo do "PRODUÇÃO · Contentor — troca e emergência" mostra tudo isto em tabelas (`scripts/estado_do_contentor.py`) |

**O fim do `exec` perde-se quase sempre, e a corrida passa a fechar-se pelo aviso final (18/12/2026).**
Na noite de 17/12, das 5 corridas do ao vivo — 2 em produção, 3 no DEV —, **4 ficaram "sem registo do
fim"**: o contentor correu, escreveu e mandou avisos de 30 em 30 s até ao fim, mas a promessa do `exec`
no Worker nunca resolveu, e com ela perderam-se os pedidos, os tipos e o início do bloco, que só iam na
última linha do `stdout`. Não começou com o A1 de 16/12: a corrida das 21:17 dessa noite, antes dele,
já se tinha perdido assim — o A1 só a tornou visível. A documentação da Cloudflare, lida a 18/12, diz
que um Durable Object pode reiniciar por actualização do runtime ou por decisão de onde o alojar, que o
`waitUntil` e o `monitor()` só o seguram 15 min, e que uma promessa em memória não sobrevive ao
reinício; cada aviso volta a acordá-lo, por isso o resto continua a funcionar. Por isso:

| onde | o que muda |
|---|---|
| o aviso final (`contentor.aovivo`) | leva a medida inteira, com os pedidos, os tipos e a memória |
| o Worker (`fimPeloAviso`) | fecha a corrida com ele, como se o `exec` tivesse acabado — `fechada_por: "aviso final"` —, e o fim do `exec`, se ainda chegar, encontra-a fechada e não a repete |
| o Worker (`reinicioDoObjecto`) | cada instância do objecto tem um `arranque`; um aviso que chega a outra conta um reinício, e o histórico diz quantos houve e quando foi o primeiro. É a medição que falta para saber a causa |

**O que se mediu a 19/12/2026, e o que muda.** O aviso final e o contador de reinícios não apanharam
nada no sábado, e foi isso que mostrou o caminho: as 6 corridas do ao vivo desse dia morreram **todas
ao minuto exacto** em que a ronda depois dos jogos arrancava — o fim de um jogo mais 40 min (10:54,
12:11, 14:48, 17:23, 19:28 e 20:30, contra a última escrita de cada jogo no arquivo). Essa ronda corre
dentro do ciclo e passa 2 a 3 min sem avisar o Worker. O contentor desapareceu (0 instâncias vivas no
`wrangler containers list`), sem fim do `exec`, sem aviso final e sem linha no `erros.jsonl`, e o
despertador de 10 em 10 min só o relançou 12 a 21 min depois: **13 dos 19 jogos do dia** tiveram esse
buraco, a meio ou no apito inicial. Nenhuma corrida do ao vivo em produção acabou bem desde 13/12.

A causa mais provável está na documentação da Cloudflare, lida nesse dia: cada instância do objecto
tem o seu tempo de inactividade, uma instância nova "starts without one", e "without a timeout,
Cloudflare stops the container shortly after the Durable Object becomes inactive". Um objecto sem
pedidos durante a ronda era despejado e levava o contentor. **Não está provado** — a falta de memória
na mesma ronda explica as mesmas horas, embora o ciclo do DEV meça 70 MiB e uma ronda sozinha 64 MiB
num `lite` de 256 MiB. Por isso a correcção não aposta numa das duas:

| | o quê | o que cobre |
|---|---|---|
| pulso | o contentor manda `POST /pulso` de 30 em 30 s, num fio à parte, com há quantos segundos o ciclo não pede nada à fonte nem acaba uma volta (`parado_s`) | o objecto nunca fica sem pedidos |
| construtor | uma instância nova, com o contentor de pé, repõe o tempo de inactividade e o `monitor()` | reinícios por publicação ou actualização do runtime |
| vigia | o despertador acorda **de minuto a minuto** enquanto o ao vivo corre (`vigiar`, em `regras.js`): sem aviso nem pulso há 150 s, ou com `parado_s` acima de 300, pára o contentor, deixa a linha "parada pelo vigia" com o motivo e relança-o logo | **qualquer** morte ou encravamento, seja qual for a causa: o buraco passa de 12–21 min a 3–4 |
| despertador | um `alarm()` que lança erro guarda-o na lista `erros` e volta a marcar-se | a Cloudflare desiste de um alarme ao fim de 6 erros, e o dia de jogos acabava ali |
| aviso final | também quando o ciclo rebenta com uma excepção | a corrida não fica "a correr" |
| fim tardio | o fim de um `exec` antigo já não escreve por cima da corrida nova nem destrói o contentor dela | o vigia relança, e o fim da corrida velha pode chegar depois |
| corrida morta | o `/estado` e o despertador fecham uma corrida "a correr" que já não tem contentor (`corridaMorta`) | a 19/12 uma corrida morta havia 3 h bloqueou a publicação da reparação; há sete guardas que lêem esse estado |
| uma ficha não leva a volta | no `cli aovivo`, uma ficha que falha fica para a volta seguinte e os outros jogos seguem; com a APL em baixo (rede, 429, 5xx) o resto da volta não se pede; 1 tentativa e 10 s por ficha em vez de 3 e 30 s; e uma ficha igual com a agenda atrasada corrige a agenda e o calendário | até 19/12 a primeira ficha que falhasse rebentava o comando: os jogos seguintes ficavam parados, e o resultado de um jogo já escrito ficava novo na ficha e velho na lista e na tabela calculada até à noite. No `scripts/aovivo.sh` das Actions, a saída sem `a_decorrer=` dava o dia por acabado |
| R2 igual ao arquivo | no arranque de cada corrida do ao vivo e no fim de cada ronda, o que falta ou difere no R2 envia-se (`reconciliar`, por md5, sem apagar nada); e o ao vivo volta a tentar na volta seguinte o que não conseguiu enviar | até 19/12 um envio que falhasse nunca mais se repetia — a volta seguinte já via o ficheiro no retrato —, e o site ficava com uma tabela velha ou um jogo "a decorrer" até à próxima jornada. 0 pedidos à APL; ~3 listagens ao R2 |
| plano de amanhã | uma ronda que falha deixa o plano tirado da agenda que já estava no arquivo (0 pedidos), a ronda manda-o também pelo aviso final e leva o pulso, e às 07:00 UTC o Worker repete a ronda da noite **só** se nenhuma entregou plano nas últimas 12 h (`faltaPlano`) | até 19/12 uma ronda da noite falhada deixava o plano de ontem, e o dia seguinte inteiro ficava sem ao vivo, sem aviso. Custo: 0 pedidos nos dias normais; nos outros, os de uma ronda da noite (1 a ~80) |
| relançar já | uma corrida do ao vivo que trabalhou e acabou — processo morto, 10 voltas a falhar, o tecto das 5 h — relança-se logo; a pausa de 10 min fica só para a que saiu nos primeiros 3 min (`pausaAntesDeRelancar`) | até 20/12 qualquer fim esperava 10 min, com jogos a decorrer; visto a ler o código para o ensaio de avarias |
| o que cada volta fez | o `cli aovivo` diz quem leu (`lidos=`), e cada aviso de volta leva também o que o R2 recusou (`por_enviar`), que fica nos `erros` do `/estado` com o sítio | sem isto, um jogo parado e um ficheiro por enviar só se viam a olhar para o site |

No `dev` a ronda depois dos jogos já não existe (A6), mas há outros passos longos dentro do ciclo: o
início do bloco, quando a agenda mudou e pede uma ronda (A3), e a tabela depois do último jogo de uma
prova, que é um `publicar` a partir do disco — 4 a 16 s no portátil, dezenas de segundos num `lite`
(A5). As 2 corridas do DEV que se perderam a 17/12 não se mediram ao minuto, e por isso não se afirma
que foram estes passos; o pulso cobre-os de qualquer maneira.

**O ensaio de avarias (20/12/2026).** O que está acima diz o que cada peça faz; não prova que o
conjunto aguenta. Por decisão do dono a 19/12, nenhuma entrega que toque no ciclo ao vivo sai do
`dev` sem passar o "DEV · Ensaio de avarias" (`scripts/ensaio_avarias.py`, que tem a linha do tempo
e os limites). É o ciclo verdadeiro — o objecto do Worker, o despertador, o vigia, o contentor, o
`contentor.aovivo` e o `cli aovivo` — numa segunda instância do objecto do DEV (`ENSAIO_AVARIAS`),
com três diferenças, todas em `scraper/src/hoquei/avarias.py`: a APL é simulada (zero pedidos, e o
contentor recusa qualquer pedido ao anfitrião dela), o balde tem o prefixo `ensaio-avarias/`, e há
oito avarias marcadas ao minuto. O veredicto (`veredictoDoEnsaio`) mede, jogo a jogo, o tempo entre
duas voltas que o leram e enviaram, e exige que cada avaria tenha deixado rasto no `/estado`.
Desde 28/12/2026 exige também que as avarias da plataforma (destruir, reiniciar, perder o despertador)
tenham chegado ao objecto, que as regista ao recebê-las: a 24/12 o portátil que corria o ensaio
ficou sem rede e nenhuma aconteceu, e a F7 "deixou rasto" com o reinício da F5. Nas voltas do objecto
um reinício entre voltas não deixa rasto, e não é defeito — a Cloudflare descarrega o objecto entre
quase todas (377 em 382, medido a 21/12) —, por isso a prova da F7 é a volta seguinte a horas.

O que não reproduz, e fica escrito: a APL verdadeira (as fichas simuladas são JSON, e não a página
da fonte), a memória de um dia inteiro (o ensaio dura ~50 min), e o despejo do objecto pela
Cloudflare — o `reiniciar` é um `ctx.abort()`, que é o mais parecido que se pode pedir.

**E um limite conhecido: os emblemas novos.** Um clube que apareça pela primeira vez traz o
emblema para o arquivo do balde, mas os emblemas são ficheiros do site, e o site só os leva quando
o Pages é publicado a partir do git — que já não os tem. Até à fase 3 servir os emblemas do balde,
um emblema novo fica pelo emblema por omissão. Acontece poucas vezes por época.

### As leituras seguem os jogos, e não o relógio (17/12/2026)

**Pedido do dono a 15/12/2026:** *"quero tornar esta aplicação leve como uma pena"*. As regras são
as do item A em `docs/03-backlog.md` ("As leituras à APL passam a seguir os jogos"), e vivem em
`scraper/src/hoquei/leituras.py`, uma função pura cada:

| quando | o que se pede | antes |
|---|---|---|
| à noite (23:30) | **1** pedido à agenda da fonte; os calendários só das provas em que ela difere da nossa | os 65 calendários: 77 a 79 pedidos |
| segunda-feira à noite, ou agenda que não se lê ou vem estranha | tudo, como antes | — |
| no início de cada bloco de jogos | **1** pedido à agenda; o calendário só das provas com mudanças **hoje** | nada |
| quando acaba o último jogo de uma prova no dia | **1** pedido à tabela dela | uma tabela por jogo terminado |
| depois de cada jogo | a ficha de 10 em 10 min até chegar o boletim, **4 no máximo** | uma ronda completa 40 min depois do bloco, ~60 a 77 pedidos |

Pelas contas de `leituras.custo_do_dia`: um dia sem jogos custa **1** pedido; um jogo, 100; quatro a
horas diferentes, 397; um domingo de 27 jogos em 17 provas, 2 638 — dos quais ~2 565 são o ciclo ao
vivo, que não mudou. São contas de um modelo e não uma medição: a medição faz-se no site de testes.

**A peça que tudo isto pede é o `publicar` ler calendários do disco** (`--calendarios`,
`--competicoes-do-disco`): reconstrói-se o `Calendario` a partir do `comp/<id>.json` publicado,
incluindo os emblemas, que voltam ao endereço da fonte. Provado por um teste que publica a árvore
inteira dos dois modos e compara todos os ficheiros da app — iguais, byte a byte.

**Porque é que a ficha depois do jogo não é um `publicar`.** Medido a 17/12/2026, no portátil, sobre
a árvore real (64 provas, 977 fichas): um `publicar` com tudo do disco e **um** pedido gastou 1,5 a
4,5 s de CPU e 4 a 16 s de parede, a reescrever tudo. A instância do ciclo ao vivo é a `lite`, 1/16 de
vCPU: seriam dezenas de segundos parado a cada ficha, com o relógio do ao vivo a correr. Por isso há
um comando próprio, o `cli fichas`, que pede só as fichas dadas e reescreve só o que elas tocam (o
jogo, o Mérito da prova e a agenda).

**O que fica escrito, para se ver depois se a agenda falhou alguma coisa:** cada leitura dela, com o
que mudou e o que se decidiu ler, vai para `medicoes/agenda_da_fonte.jsonl` no arquivo do balde. No
histórico do `/estado` cada corrida diz a leitura (`leitura`, `calendarios`, `inicio_do_bloco`), as
`fichas_depois_dos_jogos` e os jogos que ficaram `sem_boletim` — e o "ver o estado" mostra-o numa
coluna "leituras". Uma agenda que falha fica também em `medicoes/erros.jsonl`, com o rasto.

**Para testar a noite no site de testes sem ligar o automático**, o "DEV · Ronda no contentor" tem
a caixa **noite** (17/12/2026): corre a ronda das 23:30 à mão. Ligar o automático num dia de jogos
punha o DEV a seguir os jogos também, ~100 pedidos a mais à APL por jogo.

**E as guardas dos botões do DEV passaram a ver o contentor de produção** (17/12/2026). Desde a
troca de 13/12 o ao vivo de produção corre no contentor, e as guardas do "DEV · Ronda no contentor"
e do "DEV · Site de testes" só olhavam para o `aovivo.yml` das Actions: durante um jogo, um clique
no DEV passava, e a APL recebia dois pedidos por segundo. Agora lêem o `/estado` de produção
(`scripts/producao_a_pedir.py`, 0 pedidos à APL): o ao vivo recusa, uma ronda faz esperar, e um
estado que não se lê recusa também — em dúvida, não se pede.

**E a pergunta "há uma corrida das Actions a correr?" deixou de confiar na lista da GitHub**
(17/12/2026). O primeiro "semear" de 13/12 foi recusado às 22:40:28 por "dados.yml: 1 a correr",
quando a última corrida do `dados.yml` tinha acabado às 22:33:25 e nenhuma outra começou antes das
23:30: a lista filtrada por estado atrasou-se uns 7 minutos, e a mesma pergunta 65 s depois deu 0.
As guardas do "troca e emergência", do "DEV · Ronda no contentor" e do "DEV · Site de testes"
perguntam agora por `scripts/corridas_a_correr.py`: cada corrida que a lista dá como a correr
confirma-se pelo id, pergunta-se 3 vezes de 10 em 10 s antes de recusar, e a recusa diz qual
corrida, o estado, desde quando e o endereço. Não sabemos qual era a corrida de 13/12, porque a
guarda de então só escrevia a contagem.

**E a suite deixou de poder ir à rede.** Ao ligar isto, quatro testes antigos chegaram ao leitor
verdadeiro da agenda e fizeram **até 4 pedidos reais à APL**, um por teste — pelo menos um
respondeu, porque o teste chegou ao passo seguinte —, antes de falharem por outra razão. Desde
17/12 o `conftest.py` recusa qualquer pedido HTTP fora de um `MockTransport`.

## Decisão 9 — O ao vivo em voltas curtas, e um só recolhedor (20/12/2026, a construir no DEV)

**O que o dono pediu**, com as palavras dele: *"de 30 em 30 segundos vou acordando e vou ao saco
apanhar uma peça. se essa peça já for igual a uma que eu já coloquei no meu tabuleiro descarto. caso
contrário, substituo apenas essa peça, e volto a dormir"*. E antes disso, no mesmo dia: um só
componente fala com a APL, com a configuração do que pede, quando e quantas vezes, e entrega aos
ambientes — o DEV deixa de duplicar os pedidos.

**Porque é que o ciclo longo acabou.** O ensaio de avarias de 20/12/2026 reiniciou o objecto do
Worker a meio do ciclo ao vivo: o processo de horas morreu, o contentor ficou de pé e calado, e os
três jogos ficaram **307 s** sem se actualizar. Um Durable Object reinicia quando a Cloudflare quer
(publicações, mudança de máquina), no plano pago como no grátis; um processo de 5 h preso a ele vai
morrer a meio. Cada correcção desde 16/12 — o pulso, o vigia, o aviso final, a corrida morta — tapou
um sintoma disto, e o ensaio mostrou o seguinte.

**O desenho:**

| | |
|---|---|
| quem acorda | o despertador do Durable Object, de 30 em 30 s enquanto há jogos no plano |
| o que faz | uma volta: uma ficha por jogo a decorrer, em fila, ao ritmo do ambiente; troca só os ficheiros que mudaram; sai |
| onde vive o estado | no R2 (o arquivo e os ficheiros), e o da corrente de voltas em `medicoes/voltas.json` dentro do arquivo |
| um reinício do objecto | perde no máximo a volta em curso: o despertador seguinte já estava marcado **antes** de ela correr |
| uma volta que encrava | o `timeout` do sistema mata-a aos 150 s (600 s na primeira do bloco, que pode trazer a agenda da fonte) |
| duas voltas ao mesmo tempo | não: um trinco do sistema na árvore; a segunda sai logo, sem pedir nada (`voltas.OCUPADO`) |
| quantos objectos | **um por fonte**: um para a APL, e um para a FPP quando os séniores entrarem. Não um por jogo: a regra de 1 pedido/s é da fonte, e não de quem pede; quinze objectos a acordar no mesmo segundo eram quinze pedidos de uma vez, e os golos não chegavam mais cedo |
| mais de ~25 jogos ao mesmo tempo | a volta estica para lá dos 30 s; nada parte. Jogos ao intervalo e por começar lêem-se menos vezes; na FPP há a página de jogos em directo (`data-samples/paginas/fpp-direto-*`), que diz numa leitura que fichas mudaram |

**Primeira etapa, só no DEV (20/12/2026):** a volta é o mesmo `cli aovivo` de Python, chamado por
`exec` num contentor que fica de pé entre voltas a dormir — o custo à APL é o mesmo do ciclo longo,
uma ficha por jogo a decorrer. Produção fica no ciclo longo (`AMBIENTES.producao.voltas: false`) até
as voltas passarem o ensaio de avarias, com o reinício do objecto incluído. A segunda etapa leva a
leitura da ficha para JavaScript, dentro do próprio objecto e sem contentor no ao vivo, com um teste
que exige o mesmo resultado do leitor de Python em todas as fichas gravadas; e a terceira faz deste
objecto o recolhedor dos dois ambientes.

**O leitor da ficha em JavaScript (segunda etapa, começada a 20/12/2026)** vive em `worker/ficha/`,
fora do `worker/raspador/` que os publicadores constroem, e ainda não entra em Worker nenhum. É a
tradução do `parsers/jogo.py` e do `boletim.py`, função a função; não melhora nada, porque dois
leitores só são seguros se derem o mesmo. O `scripts/fichas_esperadas.py` grava em
`data-samples/fichas-esperadas/` o que o leitor de Python tira de cada ficha da APL; um teste do
raspador exige que esses ficheiros sejam o que o Python dá hoje, e o `worker/ficha/teste.mjs` exige
que o de JavaScript dê exactamente o mesmo, campo a campo. Mudar um dos leitores sem o outro parte o
CI de um dos lados. A árvore constrói-se com o `parse5`, que segue as regras do HTML5 como o `lexbor`
por baixo do `selectolax`: a APL fecha mais `</div>` do que abre antes do boletim, e o
`node-html-parser`, experimentado primeiro, perdia o boletim em 3 das 5 fichas. As 5 fichas gravadas
são pouco — nenhuma a decorrer com relógio, nenhuma ao intervalo —, e por isso o DEV guarda as fichas
brutas das voltas (`brutas/` no R2): o mesmo teste corre sobre elas com
`node teste.mjs PASTA_HTML PASTA_JSON`.

**A volta dentro do objecto (passo 2b, decidido a 20/12/2026).** O dono perguntou porque é que o
contentor tinha de estar ligado durante os jogos, e a resposta é que deixa de ter: o objecto passa
a fazer a volta ele próprio. **O objecto só pede fichas à APL** — uma por jogo a decorrer, como
hoje — e com o que cada ficha traz escreve os três ficheiros que a app lê para esse jogo: a ficha
(`match/<id>.json`), a lista do dia (`agenda.json`) e a linha do calendário da prova
(`comp/<id>.json`), mais o `meta.json`. A agenda e o calendário custam zero pedidos; vão no mesmo
passo porque são ecrãs diferentes da app, e escrever só a ficha deixava a lista do dia com o
resultado velho. **O fecho de cada jogo fica no contentor** — a tabela da fonte depois do último
jogo da prova, a nossa tabela calculada, os marcadores e o boletim —, que o objecto liga uns minutos
quando um jogo acaba. Foi a opção do dono ("apenas o essencial") contra a de passar a volta toda
para JavaScript: ~300 linhas em vez de ~1000, ao preço de o contentor arrancar no fim de cada jogo.

Por partes, cada uma no DEV antes da seguinte:

| | |
|---|---|
| 2b.1 | as regras da volta em JavaScript, sem rede nem R2: `worker/ficha/src/volta.js` |
| 2b.2 | a volta no objecto do DEV, a escrever no R2, sem contentor nos directos |
| 2b.3 | o fecho de cada jogo, no contentor, ligado pelo objecto |
| depois | o ensaio de avarias e um dia inteiro igual à produção; só então se fala em produção |

**2b.1 (20/12/2026).** A volta em JavaScript é a tradução do `comando_aovivo`, pela mesma ordem e
com os mesmos contadores, e **escreve o mesmo que a de Python, byte a byte** — o objecto decide se
troca um ficheiro comparando o texto, e uma vírgula a mais era uma escrita a cada 30 s em cada jogo.
O `scripts/voltas_esperadas.py` corre o `cli aovivo` verdadeiro com uma fonte falsa, que responde
com as fichas de `data-samples/paginas/` (às vezes com o estado trocado, para fazer de um jogo
terminado um a decorrer ou ao intervalo), e grava doze casos em `data-samples/voltas-esperadas/`:
a primeira ficha, nada mudou, um golo, o intervalo, o apito final, a APL em baixo, uma ficha que dá
404, a ficha de outro dia, a cadência antes do apito, o jogo atrasado, o Mérito que fica e o
`--so-jogos` do DEV. O `worker/ficha/teste-volta.mjs` exige os mesmos ficheiros e as mesmas linhas, e
o `scraper/tests/test_voltas_esperadas.py` exige que os casos sejam o que o Python dá hoje. Nenhum
caso fecha uma prova, de propósito: aí o Python pede a tabela, e isso é do contentor. Verificado que
o teste morde: tirar a regra do Mérito, mudar a cadência para 5 em 5 min, mudar um separador do
JSON ou um contador do `a_decorrer` faz falhar entre 1 e 7 dos 12 casos.

**Quem é a verdade, com dois escritores.** Hoje é o arquivo (`estado/v1.tar.gz`): o contentor parte
dele e reenvia para o R2 tudo o que lá estiver diferente. Com o objecto a escrever directamente no
R2, uma ronda que partisse do arquivo punha por cima as fichas velhas — os resultados andavam para
trás. Por isso o 2b.2 traz a regra: **o objecto guarda a lista do que escreveu desde o último
arquivo, e qualquer tarefa do contentor começa por ir buscar esses ficheiros ao R2**; só então
trabalha e guarda o arquivo, e a lista esvazia.

**2b.2 (20/12/2026, à noite).** No DEV, a volta corre dentro do objecto (`voltaNoObjecto` no
`worker/raspador/src/index.js`), com o `AMBIENTES.dev.voltaNoObjecto` e a ligação `BALDE` ao balde
do site de testes — **que só o `wrangler.toml` do DEV tem**. Produção constrói o mesmo `index.js`, mas
sem o balde ligado não tem onde escrever: o código vai lá dentro adormecido, e é isso que deixa a
segunda-feira levar o `dev` sem levar a mudança. O que mudou, peça a peça:

- **A ida à APL** é o `worker/ficha/src/fonte.js`: o mesmo `User-Agent` do raspador, 10 s de espera e
  sem repetir (a volta seguinte é a repetição), as mesmas respostas a contar como "a APL está mal", e
  um descodificador de Windows-1252 escrito à mão, porque a documentação dos Workers não promete o
  `TextDecoder` além do UTF-8. Entre duas fichas, o espaçamento do ambiente (2 s no DEV).
- **O custo para a APL é o mesmo da volta do contentor**: uma ficha por jogo a decorrer em cada volta
  de 30 s. Não se acrescenta pedido nenhum; tira-se o contentor de seis horas de pé para isto.
- **A mesma medida.** A volta do objecto deixa a medida que a do contentor deixava
  (`medidaDoObjecto`), e o resto do Worker — o bloco, o `/estado`, os erros, o despertador — não
  distingue uma da outra. Com uma melhoria pedida pelas duas "fichas por ler" desta tarde (14:45 e
  15:01), que só diziam o número do jogo: **cada ficha que fica por ler leva o motivo** ("tempo
  esgotado aos 10 s", "HTTP 503").
- **Os pedidos contam na consola** como os do contentor, de 10 em 10 min e no fim do bloco, e não a
  cada volta: uma linha por volta eram ~2 900 envios por dia ao observador.
- **A lista do objecto** (`do_objecto` no armazenamento dele): cada tarefa do contentor recebe-a em
  `DO_OBJECTO` e começa por trazer esses ficheiros do balde (`contentor.trazer_do_objecto`); quando a
  ronda guarda um arquivo que os leva, saem da lista — só esses, e não o que uma volta tenha escrito
  entretanto. O teste que o prova é o de uma ronda com a ficha a 0–0 no arquivo e 5–2 no balde: sem
  o `trazer`, o 0–0 voltava ao balde.
- **Um bloco de voltas aberto conta como ocupado**, com ou sem contentor: a ronda das 23:30 espera
  pelo fim dele, como esperava pelo contentor.
- **O ensaio de avarias continua no contentor**: as avarias são injectadas no Python, e durante um
  ensaio o objecto devolve as voltas ao contentor.

O que **ainda não** faz, e fica para o 2b.3: o fecho de cada prova (a tabela da fonte, a nossa, os
marcadores, o boletim) e a ronda do início do bloco. Até lá, no DEV, isso chega com a ronda da
noite. A medida já diz que provas fecharam em cada volta (`provas_a_fechar`), que é por onde o 2b.3
vai começar.

**Como se sabe que funciona.** O `worker/raspador/teste-objecto.mjs` corre o `Raspador` verdadeiro, com
um balde, um armazenamento e uma APL de mentira, sobre os doze casos do 2b.1: os ficheiros que ficam
no balde são os do Python byte a byte, e o `/estado` diz o mesmo. Não há esbuild nem miniflare no
projecto: um gancho de módulos do Node troca o `cloudflare:workers` por uma classe vazia. O teste
morde: um descodificador em UTF-8 faz falhar 8 casos, e esquecer a lista do objecto faz falhar 7.

**E os doze casos tinham um buraco, que se viu nessa mesma noite.** Nenhum tinha decimais, e 36 dos
57 calendários publicados a 20/12/2026 têm-nos — o `racio` da classificação, `2.75` ou `0.0`. O
`pyjson` só sabia escrever inteiros: com o #390 no `dev`, a volta do objecto rebentava em cada jogo
dessas provas ao reescrever o calendário, e os quatro jogos de 21 e 22/12 eram todos de provas assim.
Visto a ler os ficheiros verdadeiros para o 2b.3, antes de haver jogos. A correcção guarda o texto
de cada decimal como o Python o escreveu (`lerJson`, `NumeroPy`): converter não chegava, porque o
JavaScript lê `0.0` como `0` e escreve `1e-07` como `1e-7`. Os casos passam a ter decimais nos
quatro feitios, e **os 68 ficheiros verdadeiros desse dia** (65 calendários, a agenda, o meta e as
competições), lidos e reescritos, saem iguais byte a byte. A lição é a do anti-oco: casos feitos à
mão provam o que se lembrou de pôr neles; os ficheiros verdadeiros provam o resto.

**2b.3 (20/12/2026, à noite) — o fecho de cada jogo, no contentor, chamado pelo objecto.** Quando
uma volta vê acabar um jogo que tinha visto a decorrer, o objecto arranca o contentor para o
`hoquei.contentor fecho`: a tabela da fonte se foi o último jogo da prova hoje, a nossa tabela e os
marcadores (`cli fechar`, que é o fim do `comando_aovivo` tirado para uma função, `_fechar_provas`);
e de 10 em 10 min, quatro vezes no máximo, a ficha à espera do boletim (`cli fichas`), só no modo
automático, como no contentor. As contas de quando — o jogo visto e depois acabado, o que já vinha
acabado do início do bloco, a cadência do boletim, um fecho de cada vez, o fecho perdido ao fim de
10 min — são o `planoDoFecho`, função pura. O bloco não acaba enquanto faltar fechar alguma coisa.

**Decisão do dono, nesse dia: os marcadores só no fim do jogo.** No ciclo longo refaziam-se a cada
volta com golos; agora refazem-se no fecho. Durante o jogo, a ficha e o resultado continuam ao vivo.
Custo para a APL: o mesmo de antes — uma tabela por prova depois do último jogo dela, onde a fonte
publica, e as fichas do boletim. Custo de contentor: alguns minutos por jogo acabado, em vez de horas.

**Dois escritores ao mesmo tempo, e nenhum apaga o outro.** Enquanto o fecho corre, as voltas
continuam e escrevem o calendário da prova, a agenda e o `meta.json`. O fecho **não envia** estes
três: devolve os campos que mudou neles (`contentor.remendos`: no calendário, tudo menos os `jogos`;
na agenda, os campos de cada jogo; no meta, só as `tabelas_incompletas`), e é o objecto que os aplica
ao que está no balde antes da volta seguinte (`worker/raspador/src/remendos.js`). O que é só do fecho
— marcadores, Mérito, as fichas dos jogos acabados — vai directo ao balde, e as chaves entram na lista
do objecto. **O fecho não guarda o arquivo**: as voltas escrevem durante ele, e um arquivo guardado
ali ficava para trás; guarda-o a ronda, que corre sozinha. Os remendos guardam-se **em texto** no
objecto, porque o armazenamento copia os valores e a cópia de um decimal perdia a forma (`0.0`).

**Como se sabe.** O `scripts/remendos_esperados.py` grava em `data-samples/remendos-esperados.json` o
ficheiro antes, a linha que o contentor escreve e o ficheiro que o Python escreveria — com decimais
nos três feitios que partem —, e o `teste.mjs` exige o mesmo texto do objecto, byte a byte. O
`teste-objecto.mjs` faz o caminho inteiro com o `Raspador` verdadeiro: uma volta vê o jogo acabar,
o fecho lança-se num contentor de mentira, e a volta seguinte deixa no balde o calendário com o
resultado da volta e a tabela do fecho por cima. Morde: sem aplicar os remendos, com os remendos
guardados em objecto, ou com o contentor a enviar os ficheiros partilhados, falha.

**O primeiro dia, 21/12/2026: os dois fechos correram, e os reinícios não eram.** O 10099 acabou
perto das 21:04 e os marcadores da prova foram escritos às 21:05:08; a ficha com o boletim, às 21:15:19,
à primeira tentativa. O 10182: 22:47:02 e 22:57:12. Os dados dos dois jogos ficaram iguais aos de
produção. Mas o `/estado` do DEV contou **377 reinícios em 382 voltas**: a Cloudflare descarrega o
objecto entre duas voltas, porque fica ~25 s parado à espera do despertador, e o `reinicioDoObjecto`
— feito para o contentor, que avisava um objecto novo — viu em cada volta uma instância nova. Os 30
lugares da lista `erros` encheram-se disso e empurraram para fora tudo o que lá estava antes das
22:33, isto é, um erro verdadeiro dessa noite não se teria visto. Agora, nas voltas do objecto, conta
só a volta que outra instância deixou a meio (`voltaInterrompida`: a marca `volta_em_curso` ficou),
e o `teste-objecto.mjs` corre três voltas em três instâncias e exige zero erros.

**O ensaio de avarias com as voltas dentro do objecto (22/12/2026), e o "sábado sintético".** O
ensaio de 20/12 injecta as avarias no Python do contentor, e por isso o `despertarVoltas` desviava
qualquer ensaio para as voltas do contentor — o caminho que produção deixa de usar. Visto a 22/12,
ao listar o que faltava para produção passar. Depois desse dia só voltava a haver jogos a 7/01 (1),
9/01 (27) e 10/01 (31), e o dono decidiu fechar a passagem com um dia sintético em vez de esperar por
um verdadeiro. O perfil `sabado` do `scripts/ensaio_avarias.py` (por omissão no "DEV · Ensaio de
avarias") põe **30 jogos com um pico de 15** em simultâneo — 9/01 tem um pico de 13, 12 deles às 16:30
—, as voltas dentro do objecto e **o espaçamento de produção, 1 s**. A APL simulada, o balde noutro
prefixo e as avarias da volta estão em `worker/raspador/src/ensaio.js`, com as mesmas regras que o
`avarias.py`; os ficheiros soltos que a volta lê semeiam-se no `/comecar`, e o fecho corre no
contentor com a fonte simulada, como no ensaio de 20/12. Duas avarias mudam, porque nas voltas do
objecto não há processo: o "processo morto" passa a ser **o objecto a morrer a meio de uma volta**
(`volta_morre`), e o "ciclo encravado" uma **leitura do R2 que não responde** (`r2_encrava`). O F6, o
contentor destruído, só se dispara com um fecho a correr.

Preparar o ensaio apanhou dois defeitos antes de acontecerem, e os dois têm teste que falha no código
antigo:

- **A volta do objecto não tinha tecto.** O `fetch` de cada ficha desiste aos 10 s, mas uma leitura do
  R2 presa prendia a volta e, com ela, todas as seguintes — a instância espera pela sua própria volta
  antes de lançar outra. Agora a volta é abandonada aos 120 s (`VOLTA_OBJECTO_TECTO_S`), diz-se nos
  erros, e **uma volta abandonada não pede mais nada à APL nem escreve no balde**.
- **Um fecho que falhava esquecia as provas.** O `planoDoFecho` tira-as da lista ao lançar, e um
  contentor destruído a meio não as devolvia: a tabela e os marcadores ficavam para a ronda da noite.
  Agora voltam à lista do fecho seguinte, duas vezes (`FECHO_REPETICOES`), e à terceira falha ficam
  nos erros com o nome das provas.

**O que a vigia de fora vê é o mesmo de antes:** enquanto há jogos, o `/estado` diz "a correr" com
`modo: voltas`, e o fim do bloco fica no histórico com as voltas, as falhadas, as que encontraram
outra a correr, os arranques a frio e os pedidos. Cada volta que falha fica nos `erros`, numa frase e
com o sítio: o `timeout`, o processo morto, o `exec` recusado, o contentor que já não estava de pé a
meio do bloco, e o reinício do objecto.

**O reinício do objecto custa uma volta, e não mais.** Quando o objecto reinicia a meio de uma volta,
o `exec` morre com a instância velha mas o processo continua no contentor, com o trinco; a volta
seguinte, já na instância nova, pode encontrá-lo e sair com 75. Até 20/12/2026 esperava então o
compasso inteiro: no ensaio de avarias desse dia o reinício pedido (F7) deixou os jogos **110 s** sem
leitura, com 105 permitidos. Agora repete aos 5 s (`depoisDeOcupada`), sem pedidos à APL — o trinco é
a primeira coisa que a volta vê. Uma publicação do Worker a meio de um bloco é o mesmo reinício,
cerca de 5 min depois do deploy: no mesmo ensaio, a das 11:17 custou **84 s** sem leitura às 11:23.

**O despertador vigiado** (20/12/2026, tarde). Nas voltas é o despertador que faz tudo, e um que se
perdesse deixava os jogos parados até à ronda das 07:00 ou das 23:30 — visto a ler o código, antes de
acontecer. O DEV tem um `cron` de minuto a minuto que o marca outra vez se faltar ou estiver mais de
90 s atrasado (`despertadorPerdido`), e o ensaio de avarias tem o F9 para o provar. Custo: uma
invocação do Worker por minuto, nenhum pedido à APL.

**E a rede apanhou um caso a sério na mesma noite.** Às 21:31 de 20/12/2026 o bloco do DEV acabou,
correu o ensaio que a publicação das 20:55 tinha deixado para depois, e no fim dele o objecto ficou
sem despertador com o plano ainda aberto: o fim de uma tarefa só marcava o despertador quando a
tarefa era o ao vivo. O `cron` remarcou-o um minuto depois. **Produção não tem esse `cron`**, e lá o
objecto dormia até às 07:00. Agora o fim de qualquer tarefa marca-o sempre que há alguma coisa por
fazer (`despertarDepoisDe`).

**As fichas brutas** (20/12/2026, tarde). Cada volta do DEV guarda a ficha da APL tal como veio — a
primeira de cada jogo, uma de 3 em 3 min quando mudou, e a do fim — em
`brutas/aplisboa/partido/<id>/` no balde de testes, fora do `v1/` que o site serve. **Zero pedidos a
mais**: é a página que a volta já pediu. É com elas que o leitor em JavaScript da segunda etapa se
compara com o de Python, em todos os estados de um jogo, e não só nas cinco fichas da APL em
`data-samples/`. Os nomes que lá estão são os mesmos que já publicamos.

**A publicação a meio de um bloco** não interrompe as voltas: o ensaio do "DEV · Publicar o
contentor" fica para o fim do bloco, e o passo diz que ficou adiado.

### Fase 4 — o repositório fecha-se (decisão do dono a 10/12/2026)

**A decisão.** O dono quer o repositório **privado**: *"foi-me indicado que é melhor ter o
repositório privado"*. Não é um projecto ao lado desta decisão — é o fim dela. A fase 4 já dizia
que a GitHub fica só com o CI e a app; um repositório privado é a consequência, e só se segura
porque as fases 1 a 3 tiram de lá tudo o que não é código.

**Porque é que o preço desaparece em vez de se pagar.** Medido a 10/12/2026 sobre os sete dias
anteriores: **249 corridas, 5 793 minutos**, ou seja ~**24 800 min/mês**. Destes, **93,7% são o
`PRODUÇÃO · Jogos ao vivo`** — 27 corridas e 5 430 minutos, que são os ciclos de 300 minutos.
Tudo o resto junto, CI incluído, são **363 minutos em sete dias**, ~**1 554 min/mês**.

| quando se fecha | minutos/mês | franquia privada | custo |
|---|---|---|---|
| hoje, com o ao vivo nas Actions | ~24 800 | 2 000 (Free) · 3 000 (Pro, ~$4/mês) | ~**183 $/mês** (excedente a $0,008/min) |
| com a fase 2 em produção | ~1 554 | as mesmas | **0** |

Num repositório público os minutos não se contam; é ao fechar que passam a contar. **Por isso a
ordem não é negociável: fecha-se depois de a fase 2 chegar a produção**, e não antes. Fechar
primeiro era pagar ~183 $/mês para nada — e não resolvia o que aconteceu a 28/11, porque os termos
das Actions valem também nos planos pagos, como está escrito no princípio desta decisão.

A folga, depois, é pequena: 1 554 de 2 000. O **GitHub Pro**, ~$4/mês, dá 3 000 e compra-a — mais
barato do que qualquer minuto de excedente.

**As quatro adaptações, e onde cada uma encaixa.** Medidas no `dev` a 10/12/2026:

| | o quê | onde encaixa |
|---|---|---|
| 1 | O observador lê o diário de rondas em `raw.githubusercontent.com/<repo>/main/data-samples/rondas/aplisboa.jsonl` (`worker/observador/src/index.js:1037`), **sem autenticação**. Num repositório privado dá 404 e a consola perde o diário — e o próprio comentário no código diz *"lido do repositório público"* | **fase 3**, que já tira os dados do git: o diário vai para o R2 com o resto, e deixa de haver leitura pública para arranjar |
| 2 | **Sete `User-Agent` em seis ficheiros** apontam para `github.com/pmontezinho17/HoqueiApp` (`scraper/src/hoquei/fonte.py`, `registo.py`, `scripts/observar.py`, `scripts/verificar_producao.py`, `worker/observador`, `worker/relogio` ×2). Em privado é um **link morto**, e a postura com a fonte exige um `User-Agent` identificável com contacto que funcione — o do `fonte.py` é o que a APL vê | independente das fases; faz-se a qualquer altura. Passam a apontar para o site |
| 3 | O **token que os Workers usam** nos `dispatches` (`api.github.com/repos/<repo>/actions/workflows/…`) tem de ver um repositório privado. Um token de âmbito `public_repo` deixa de o ver, e o relógio e o observador ficam sem como lançar nada | verificação do dono no dia, antes de fechar. Não se lê um segredo para confirmar |
| 4 | O `LICENSE` e o aviso do `README` foram escritos para quem chega a um repositório **público** — *"público para ser lido"* | texto, no mesmo dia em que se fecha |

**O que se perde, e é a única perda real.** O **secret scanning** e a **protecção de push** estão
ligados hoje (confirmado na API a 09/12/2026) e são gratuitos **só em repositórios públicos**; num
privado exigem o GitHub Secret Protection, que é pago por programador. O **Dependabot mantém-se**.
Isto importa porque há uma regra no `AGENTS.md` — *não guardar credenciais nem segredos no
repositório* — e a protecção de push é o que a aplica sozinha; sem ela, a regra passa a depender de
quem comita. A substituição barata é um verificador de segredos no CI, que corre no mesmo `ci.yml`
que já bloqueia; decide-se no dia de fechar, não antes.

**O que não muda, e é quase tudo.** As publicações do Pages e dos Workers usam tokens e continuam
iguais; a chave de implantação `CHAVE_ESCRITA` também; o site, o contrato `/v1`, os feeds ICS e a
consola não vêem a GitHub em lado nenhum. Quem lê o repositório hoje por curiosidade deixa de o
ler — e é essa a intenção.

#### Revisto a 28/12/2026: o que ainda corre na GitHub sem ser código

**A decisão é a de 30/11/2026**, a desta fase desde o princípio: a GitHub serve só para gerir e
versionar o código. O dono lembrou-a a 28/12, quando a revisão de 10/12 propunha pôr a vigia a
correr menos vezes em vez de a tirar de lá: *"tudo o que são vigias e acções ou fluxos passam para a
Cloudflare."* O CI e as publicações ao fundir ficam: são código a ser verificado e entregue. O resto
sai **antes** de fechar, e não se fecha para depois arrumar.

**O que ainda corre na GitHub sem ser código**, medido de 14 a 27/12/2026 (670 corridas):

| | workflow | quem o lança | o que faz hoje | corridas em 14 dias |
|---|---|---|---|---|
| 1 | "PRODUÇÃO · Vigia do observador" (`vigia.yml`) | `cron` de 15 em 15 min, das 7 às 22 | vê se o observador está calado, acorda-o, e abre uma issue | 41 (de ~900 marcadas: a GitHub salta-as num repositório público) |
| 2 | "PRODUÇÃO · Aviso da cadeia" (`aviso.yml`) | o observador | abre a issue de aviso | 83 |
| 3 | `saude.yml` | o `/contar` que falha, e cada publicação | pergunta ao site se está bem | — |
| 4 | "PRODUÇÃO · Arquivar as sugestões" (`sugestoes.yml`) | `cron` diário | copia a D1 para o repositório privado das sugestões | 14 |
| 5 | "PRODUÇÃO · Dados e publicação" (`dados.yml`), as rondas | o relógio, ~44 por semana | com `DADOS_NO_CONTENTOR=sim`, só a fotografia do dia; as outras rondas saem sem fazer nada | 94 |
| 6 | "PRODUÇÃO · Jogos ao vivo" (`aovivo.yml`) | o relógio, de 10 em 10 min com jogos | nada: o job é saltado desde a troca de 13/12 | 249 |
| 7 | "DEV · Site de testes", finalidade "ligas nacionais ao vivo" (`ramo.yml`) | ele próprio, de 6 em 6 h | o ao vivo das ligas nacionais no site de testes | — |

O 6 e as rondas vazias do 5 apagam-se no relógio: não há nada para levar. O 1 a 4 e a fotografia
do dia passam para Workers ou para o objecto. O 7 é do ao vivo nacional, e vai com ele.

**A vigia, e o risco que fica.** O 1 foi posto **fora** da Cloudflare de propósito: a 09/10/2026 o
observador esteve catorze horas morto com a consola a dizer "tudo em ordem", e o que falhou foram os
`cron` dos Workers. Dentro da Cloudflare separa-se do observador por **outro mecanismo** — o
despertador de um objecto próprio, e não um `cron` — e o aviso sai por email, e não por uma issue.
**Fica de fora uma avaria da Cloudflare inteira**, que cala os dois ao mesmo tempo. É um risco
aceite pela decisão de 30/11, e fica escrito aqui para ninguém o redescobrir.

**O ruleset precisa do GitHub Pro, e isso muda a tabela de cima.** Num repositório privado de uma
conta pessoal, o plano grátis não aplica rulesets nem protecção de ramos — e o `main protegido` é o
que obriga a PR e aos checks `scraper` e `web` (`docs/10-processo.md`). O Pro deixa de ser "folga
comprada" e passa a ser a condição para o `main` continuar protegido. Isto é o que a documentação da
GitHub diz; confirma-se nas definições no dia, antes do clique.

**Os minutos, com o 1 a 7 fora:** ficam o CI (dois jobs por commit e por PR) e as publicações ao
fundir. De 14 a 27/12 isso foi a maior parte das ~1 190 corridas-minuto facturáveis — um limite
superior, porque conta os jobs saltados do 6, que a GitHub não factura. O ensaio de avarias de 5 h
gasta 300 minutos, mas é temporário.

**O que mudou desde 10/12 na lista das adaptações:**
- os `User-Agent` (2) já foram feitos a 10/12, e o `scraper/tests/test_agente.py` impede que voltem;
  os exemplos com `curl` do `docs/11-ligas-nacionais.md` ainda apontam para o repositório;
- o diário de rondas do observador (1) está parado desde 13/12, quando as rondas passaram para o
  contentor: o painel já mostra dados velhos, e apaga-se em vez de se mudar para o R2;
- **o texto (4) é mais do que o `LICENSE` e o `README`**: a página de privacidade, que é vista na
  app, diz que o registo público de uma alteração feita a partir de uma sugestão fica no HoqueiApp;
  e o mesmo está no `AGENTS.md`, no `sugestoes.yml`, no `scripts/sugestao_para_registo.mjs`, nos
  READMEs do observador e do relógio, no `docs/10-processo.md` e em comentários. A página de
  privacidade vai pelo `dev` e pela entrega de segunda, como qualquer texto mostrado.

**A ordem:** produção nas voltas → os fluxos 1 a 7 na Cloudflare → os textos e o painel → o Pro →
o clique em Settings, pelo dono.

## Contrato de dados (v1)

Ficheiros estáticos, versionados por caminho para nunca quebrar clientes antigos:

```
/v1/seasons.json                          → temporadas disponíveis, por tenant
/v1/{tenant}/{season}/competitions.json   → lista de competições + escalões
/v1/{tenant}/{season}/teams.json          → equipas (id, nome, slug, associação)
/v1/{tenant}/{season}/comp/{id}.json      → calendário + classificação da competição
                                            (`classificacao` é a da fonte;
                                             `classificacao_calculada` é a nossa, e só existe
                                             onde a fonte não publica nenhuma). Desde
                                            17/12/2026, `tabela_depois_do_ultimo_jogo`: o dia
                                            em que a tabela se leu depois do último jogo da
                                            prova — é do raspador, a app não a lê
/v1/{tenant}/{season}/match/{id}.json     → ficha de jogo: cabeçalho, estatística por
                                            jogador, cronologia e boletim oficial; nos
                                            Escolares e Benjamins, `em_pista` — quem jogou
                                            cada período e os golos em cada um (07/11/2026)
/v1/{tenant}/{season}/scorers/{comp}.json → quadro de marcadores agregado; desde 02/12/2026,
                                            `defesas_por_equipa` — os penáltis e livres
                                            directos que cada equipa sofreu e defendeu (S23).
                                            A app também lê o `texto` dos eventos da
                                            cronologia (o "Defendido por"), por isso ele
                                            faz parte do contrato
/v1/{tenant}/{season}/prejogo/{id}.json   → o que se sabe de um jogo antes de ele começar:
                                            forma, confronto directo, a época com o lugar na
                                            série e as sequências; quando marcam e sofrem, a
                                            disciplina e os treinadores (S13). Feito a partir das
                                            fichas em disco, sem pedidos. Fica depois do jogo,
                                            com os números de antes dele (desde 07/11/2026); não
                                            existe para os Torneios Particulares nem para um
                                            disputado em que nenhuma das equipas tinha jogado
/v1/{tenant}/{season}/team/{id}.ics       → feed de calendário subscritível
/v1/events.json                           → alterações detetadas (base das notificações)
/v1/meta.json                             → última atualização, versão do parser, estado
```

Nota de dimensionamento: um `match/{id}.json` completo sai de ~80 KB de HTML para 5–15 KB de JSON.
Vale a pena separar o boletim (`match/{id}-acta.json`), por ser o bloco maior e menos consultado.

Regras:
- Todos os ficheiros com `generated_at` (ISO 8601, UTC) e `source_url`.
- IDs mantêm os IDs da fonte (`id_comp`, `id_equipo`, `id` do jogo) para permitir re-verificação manual.
- Nunca remover campos de `/v1/`. Campos novos são sempre opcionais. Quebras vão para `/v2/`.
- **Nem reutilizar um campo para dizer outra coisa.** É o mesmo problema visto do outro lado, e
  custou uma decisão de desenho a 07/10/2026: as tabelas que calculamos para os Escolares e os
  Benjamins (B9.14/B9.15) não entraram na `classificacao` vazia que já existia, porque um
  telemóvel com um *build* antigo em cache mostrá-las-ia **sem o rótulo de "não oficial"** — o
  rótulo é interface nova. Foram para uma chave nova, `classificacao_calculada`, que o código
  antigo ignora. Acrescentar é seguro; mudar o significado do que já está em cache não é.
- `meta.json` é o primeiro pedido do cliente: permite mostrar "dados de há X minutos" e detetar
  backend em falha.
- **Servir tudo do mesmo domínio da PWA** — sem CORS, e o service worker trata dados e código da
  mesma maneira.

### O histórico do contrato: uma fotografia por dia (09/10/2026)

A ronda das 00:30 — a canónica, a que sela o dia que acabou — guarda um `tar.gz` de todo o
`/v1` no R2, em `ok4sticks-historico/fotografias/AAAA-MM-DD.tar.gz`. **A data é a do dia que a
fotografia fecha**, não a do instante em que foi tirada: a ronda corre depois da meia-noite,
logo sela o dia anterior.

Medido a 09/10/2026: **506 KB** por fotografia, 7,3 MB e 552 ficheiros por dentro. Dá ~185 MB
ao ano, contra os 10 GB do plano gratuito do R2 — e uma escrita por dia, contra o milhão de
operações por mês.

**Uma só por dia.** Uma segunda às 23:00 foi considerada e não acrescenta nada: o que ela
apanhasse seria sempre um dia por fechar, e a das 00:30 apanha-o fechado umas horas depois.
Uma fotografia tirada à mão a meio da tarde é provisória, e a ronda da manhã seguinte
substitui-a pela definitiva, com a mesma chave.

**Porquê, se o git já guarda todas as rondas.** Guarda — 24 commits de dados, ~278 KB de
objectos novos cada um, medido no mesmo dia. Dois motivos à mesma. O primeiro é a forma: um
comando devolve o dia inteiro, contra reconstruí-lo de uma árvore git. O segundo é o que vem a
seguir: se um dia os commits de dados pesarem de mais — e crescem todos os dias —, a saída é
deixar de os commitar, e isso só é possível se o histórico já viver noutro sítio.

Ver e trazer de volta:

```bash
cd web
npx wrangler r2 object get ok4sticks-historico/fotografias/2026-10-08.tar.gz \
  --file=/tmp/2026-10-08.tar.gz --remote
tar -tzf /tmp/2026-10-08.tar.gz | head          # o que lá está
tar -xzf /tmp/2026-10-08.tar.gz -C /tmp/esse-dia  # extrair para ver
```

**Um aviso para quem for confirmar:** o `wrangler r2 bucket info` diz `object_count: 0` e
`bucket_size: 0 B` durante um bom par de horas depois da primeira escrita — as métricas do R2
são calculadas periodicamente e não em tempo real. Quem quiser ter a certeza faz um `object
get`, que responde pelo objecto a sério. Verificado a 09/10/2026: `info` a zero e o `get` a
devolver 469 577 bytes e 559 ficheiros.

**Restaurar é a mão, de propósito.** Nada no sistema escreve por cima do `/v1` a partir de uma
fotografia: pôr um dia antigo no CDN é uma decisão com consequências — telemóveis em cache,
resultados a andar para trás — e não uma operação de rotina.
