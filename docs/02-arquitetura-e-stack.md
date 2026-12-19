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

| fase | o quê | estado |
|---|---|---|
| 1 | **Os dados no R2**: cada escritor envia só os ficheiros que mudou, e o `/v1` é servido do R2 por uma Function no mesmo endereço | em curso (30/11) |
| 2 | **O raspador num contentor da Cloudflare** (Containers, no Workers Paid), lançado pelo relógio; a ronda e o ao vivo da APL saem das Actions. Piloto no site de testes; um VPS na UE é a saída se o contentor não aguentar | por fazer |
| 3 | **Os dados saem do git**: acabam os commits "Dados:"; o R2 é a fonte, a fotografia diária o histórico, e os testes lêem uma fotografia datada (T9 da auditoria de 29/11) | por fazer |
| 4 | **A GitHub só com o CI e a app**: os segredos de produção num ambiente `producao` preso ao `main` (T2) | por fazer |

**As decisões do dono a 30/11/2026:** subscreve o Workers Paid ($5/mês); o `/v1` passa por uma
Function, e a regra do `AGENTS.md` foi reescrita no mesmo commit; os dados saem do git; e no
fim-de-semana de 5–6/12, com o contentor por fazer, o ao vivo continua nas Actions, mais leve —
com a fase 1 feita, cada volta envia meia dúzia de ficheiros em vez de reenviar o site.

### Fase 1 — como funciona

- **`web/functions/v1/[[caminho]].js`** lê o objecto do balde ligado como `DADOS_V1`, com os
  cabeçalhos que o `_headers` dava ao estático (`web/src/lib/v1.js`, com testes), uma cópia de 5 s
  em cada centro de dados, `ETag` e `304`. **Sem a ligação, ou sem o ficheiro, serve o estático**:
  publicar a Function não muda nada até a ligação existir, e tirá-la é voltar atrás sem publicar.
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

Cada passo é reversível, e nenhum mexe em produção até ao 6.

1. **O dono subscreve o Workers Paid** no painel da Cloudflare. **Nada disto vai ao `main` antes**:
   no plano grátis, o `_routes.json` novo põe cada sondagem de dados a contar para os 100 000
   pedidos por dia, e foi assim que caímos a 13/10.
2. **Os dois baldes**: `ok4sticks-dados` e `ok4sticks-dados-testes`.
3. **O dono cria uma chave do R2** limitada a esses dois baldes, com leitura e escrita de objectos, e
   guarda-a na GitHub como `R2_CHAVE_ID` e `R2_CHAVE_SEGREDO`. A partir daqui as rondas e os ciclos
   escrevem no R2 — e o site continua a ler o estático, porque ainda não há ligação.
4. **O site de testes:** ligação `DADOS_V1` → `ok4sticks-dados-testes` no ambiente **Preview** do
   Pages; o botão "DEV · Site de testes" envia os dados e publica. Valida o dono.
5. **Produção, a semente:** o dono cria o balde `ok4sticks-dados` e uma chave só para ele, guardada
   na GitHub como `R2_CHAVE_ID` e `R2_CHAVE_SEGREDO`. Depois, num dia sem jogos, o "Dados" com
   **Só publicar** e **Encher o balde do R2** ligados envia-lhe os dados commitados (`enviar
   --tudo`), que são os que estão no ar — 0 pedidos à fonte. A opção existe desde 10/12/2026: o
   passo estava escrito, mas não havia sítio com a chave de produção onde o correr.
6. **Produção:** ligação `DADOS_V1` → `ok4sticks-dados` no ambiente **Production**, e uma publicação.
   O `verificar_producao.py` confirma; o `X-Dados: r2` no `meta.json` é o sinal.
   **Feito a 11/12/2026, às 18:25** (#319), uma semana antes do previsto.

### Fase 2 em produção — a troca (domingo, 13/12/2026, depois dos jogos)

**A data é do dono, a 12/12/2026:** *"no decorrer da próxima semana temos 1 jogo em cada dia (à
exceção de sexta), e se fizermos o deploy no domingo após os jogos, temos a segunda-feira para
testar a nova solução, e corrigi-la durante a semana com poucos jogos"*. O desenho e as razões
estão na secção "A fase 2 em produção" do `docs/02` do `dev`; aqui fica o que está no `main` e a
ordem da troca.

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
   correr ou em fila. 0 pedidos.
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

**E um limite conhecido: os emblemas novos.** Um clube que apareça pela primeira vez traz o
emblema para o arquivo do balde, mas os emblemas são ficheiros do site, e o site só os leva quando
o Pages é publicado a partir do git — que já não os tem. Até à fase 3 servir os emblemas do balde,
um emblema novo fica pelo emblema por omissão. Acontece poucas vezes por época.

## Contrato de dados (v1)

Ficheiros estáticos, versionados por caminho para nunca quebrar clientes antigos:

```
/v1/seasons.json                          → temporadas disponíveis, por tenant
/v1/{tenant}/{season}/competitions.json   → lista de competições + escalões
/v1/{tenant}/{season}/teams.json          → equipas (id, nome, slug, associação)
/v1/{tenant}/{season}/comp/{id}.json      → calendário + classificação da competição
                                            (`classificacao` é a da fonte;
                                             `classificacao_calculada` é a nossa, e só existe
                                             onde a fonte não publica nenhuma)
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
