# Project Agent Guide

Este repositório é o **hoqueiAPP**: uma PWA que acompanha hóquei em patins em Portugal —
resultados, calendários, classificações e fichas de jogo jogada a jogada. Está no ar em
`hoquei.pages.dev` e é um repositório **público**.

Este ficheiro é a única fonte canónica de instruções do repositório. O `CLAUDE.md` é só um
ponteiro para aqui.

> **Este ficheiro foi gerado pela skill `create-agentic-project` a 05/10/2026, reescrito à
> mão, e o vault que a acompanhava foi abandonado no mesmo dia.** Cinco regras do andaime
> contradiziam o projecto como ele existe; ficam em tabela, com o motivo, na secção
> "Adopção do padrão Agentic Project" de `docs/03-backlog.md`. Correr o andaime outra vez
> repõe uma delas — verificado: o `--dry-run` diz `AGENTS.md [append reporting rule]`.

## First Read

1. Este ficheiro.
2. `docs/00-onde-retomar.md` — o estado do projecto e por onde continuar.
3. `docs/02-arquitetura-e-stack.md` — as cinco decisões de arquitectura e o contrato de dados.
4. `docs/03-backlog.md` — itens com ID, critério de aceitação e a secção "Próximo incremento".
5. `docs/10-processo.md` — do pedido ao ar: quem valida o quê, e porque é que o `main` entrega
   mas não liberta.
6. Só depois o resto, e só o que a tarefa pedir.

**O conhecimento deste projecto vive em `docs/`.** São doze documentos numerados e são a
fonte, sem segunda casa: o vault do andaime foi abandonado a 05/10/2026 precisamente para não
haver duas. Os comentários do código citam estes documentos por caminho (`docs/04-...`), e é
assim que se chega ao raciocínio a partir do sítio onde ele importa — quem mover ou renomear
um documento tem de corrigir quem o cita.

## Source Hierarchy

1. O pedido do utilizador na conversa em curso.
2. As regras locais deste ficheiro.
3. Os documentos em `docs/`.

Não existe `AGENTS.md` de workspace acima deste: esta máquina não tem workspace Agentic OS
(sem `projects.yml`, sem `WORKSPACE.md`). O andaime gerado apontava para `../../AGENTS.md`,
que não existe.

## SDLC method (central)

This project adopts the central Agentic SDLC method. Source of truth for the
method (profiles, phases, G0 Intake ready to G8 Learning captured gates,
operational patterns):
`../../AgenticSuite/dvt-agentic-suite/` (start with `00 - Map/Vault map.md`).
Adapt, do not copy: the central method governs the form; this project governs
the local instantiation (stack, commands, thresholds).

- adopted agentic_sdlc_version: 2026-09-24
- Deltas since then: `../../AgenticSuite/dvt-agentic-suite/CHANGELOG.md` (focus on the
  "Downstream impact" section).
- Knowledge navigation scale: medium.
- Adoption contract: `../../AgenticSuite/dvt-agentic-suite/ADOPTION.md`.
- Agent entry rule: for delivery or coding work, use the `agentic-sdlc` gateway
  before acting. If the runtime does not load skills automatically, read
  `../../AgenticSuite/dvt-agentic-suite/skills/agentic-sdlc/SKILL.md` and follow it.

> Estes caminhos são relativos e só resolvem na máquina do dono, onde a suite está em
> `Documents/Devoteam/AgenticSuite/`. Num clone deste repositório público não existem. Quem
> clonar isto de fora ignora esta secção.

<!-- agentic-project:runtime-profile:start -->
## Agentic Project runtime defaults

- Selected by default when available: `rtk-ai-cli`. Compress noisy development command output before it enters agent context.
- These are project runtime preferences, not Agentic SDLC dependencies or gate
  criteria. The user can opt out of a default for a task.
- Explicit operator modes such as `modo-compacto` remain opt-in only.
- EU AI Act layer: off. The layer runs on request only, so a WorkItem runs it when a named human asks for it.

<!-- agentic-project:runtime-profile:end -->

## A regra que manda em tudo

**A app não faz scraping. Nunca.** É a Decisão 1 em `docs/02-arquitetura-e-stack.md` e não
está em discussão. O caminho é: raspador em Python → JSON estático no CDN → cliente fino que
só lê. Qualquer proposta que ponha o telemóvel a falar com a fonte está errada por desenho.

## A postura com a fonte

Os dados vêm do servidor de uma associação desportiva sem fins lucrativos, com o
conhecimento dela. Isso impõe regras que não são negociáveis por conveniência:

- Um pedido por segundo, no máximo. Uma raspagem central, nunca uma por utilizador.
- `User-Agent` identificável, com contacto. Zero ferramentas de evasão ou de disfarce.
- **Contar o custo antes de acrescentar pedidos.** Toda a ronda nova diz, em comentário,
  quantos pedidos faz no pico da época e porquê vale a pena. O ciclo ao vivo existe porque
  foi medido: 15 jogos à mesma hora, 15 pedidos por ronda de 30 s.
- **Num dia sem jogos não se pede nada.** A agenda publicada responde a "há jogos hoje?" sem
  custar um pedido, e a ronda das 00:30 — que corre sempre — é quem a estabelece. Esta regra
  nasceu de uma pergunta do dono a 08/10/2026 e de a medir: as rondas de dias sem jogos eram
  **28% de tudo** o que pediríamos à APL até dezembro. A excepção é a dúvida: se a agenda não
  se ler, corre-se.
- Um jogo sem resultado não se pergunta para sempre: há limites de tempo e de cadência, e
  eles estão lá de propósito.

## Onde vive o quê

| | |
|---|---|
| `scraper/` | o raspador em Python (`uv`, `httpx`, `selectolax`), os *parsers* e 538 testes |
| `web/` | a PWA (SvelteKit 2, runes, `adapter-static`, `@vite-pwa/sveltekit`) e 827 testes |
| `web/static/v1/` | os JSON publicados — o contrato de dados |
| `scripts/` | o ciclo ao vivo (`aovivo.sh`) e utilitários |
| `worker/relogio/` | o Cloudflare Worker que serve de relógio e cão de guarda às Actions |
| `worker/raspador/`, `contentor/` | o raspador num contentor da Cloudflare, só no DEV (fase 2 da Decisão 8): por agora corre o ensaio, sem pedidos |
| `.github/workflows/` | `ci.yml`, `dados.yml`, `aovivo.yml`, `ramo.yml`, e os que vigiam e publicam os Workers |
| `docs/` | o conhecimento: doze documentos numerados |
| `data-samples/` | HTML real da fonte, para os testes correrem sem rede |

## Rules

- **O trabalho acumula-se no `dev`; o `main` é produção.** Ramos de funcionalidade saem do `dev`
  e voltam ao `dev`; o site de testes publica a cada merge lá. À **segunda-feira** vai um PR do
  `dev` para o `main` com o pacote da semana. O processo inteiro está em `docs/10-processo.md`.
  Até 17/10/2026 era ao contrário — juntar um PR publicava, e o dono via a alteração já no ar.
  Numa noite saíram três versões em duas horas, todas aprovadas a ler uma descrição e nenhuma
  validada a usar.
- **O `main` não aceita pushes directos, e isso agora é o servidor que o garante.** O ruleset
  `main protegido`, desde 18/10/2026, exige PR e os checks `scraper` e `web`. O robô dos dados
  passa por uma **chave de implantação** (`CHAVE_ESCRITA`), porque o bypass do
  `github-actions[bot]` não existe em repositórios pessoais — medido contra a API. Quem
  acrescentar um workflow que escreva no `main` tem de lhe dar a mesma chave no `checkout`, senão
  é recusado. O porquê completo está em `docs/10-processo.md`.
- **Nada sai do `dev` sem o dono dizer *validado*.** O CI é a verificação; o UAT no site de testes
  é a validação. Eram a mesma coisa, e esse era o erro.
- **Sem interruptores como mecanismo de entrega.** Decisão do dono a 17/10/2026: *"não quero que
  esteja deployed em produtivo mas com o tal switch de ativo ou inativo, pois isso pode ter algum
  impacto"*. As bandeiras ficam só onde já estavam.
- **Desde a troca de 13/12/2026, os dados de produção são do contentor da Cloudflare**, e não
  das Actions (`docs/02`, "Fase 2 em produção — a troca"). Com a variável `DADOS_NO_CONTENTOR` a
  `sim`, o `dados.yml` só publica o site quando o código muda e o `aovivo.yml` não corre; o estado
  vive no arquivo `estado/v1.tar.gz` do balde, e **a árvore `web/static/v1` do git deixou de ser a
  mais nova**. Quem fizer alguma coisa que parta dela — uma ronda, uma publicação que envie dados ao
  balde — põe dados velhos por cima dos novos. As regras abaixo que falam do publicador, dos dois
  publicadores e dos commits "Dados:" descrevem as Actions, que ficam como caminho de volta.
- **Os dados não esperam pela segunda, e não é escolha nossa.** O publicador corre entre 2 e 14
  vezes por dia e o que leva é o resultado do jogo das 21:00. Uma publicação do Pages é atómica e
  inteira — não há como actualizar um ficheiro de dados sem reenviar o site e o código que esteja
  na árvore. Daí os dois ramos. O que **repara** vai a qualquer dia, directo ao `main`; o que
  **acrescenta** espera pela segunda.
- **Nunca publicar sem o dono pedir.** E saber o que publicar significa: o `git push` só
  corre testes. Quem leva código novo ao site é o `dados.yml`, com o disparo
  `publicar_sempre` ou `so_publicar`. Um push não publica.
- **O `main` é produção. Trabalho não aprovado vive no `dev`.** Há **um** site de testes,
  `https://testes.hoquei.pages.dev`, e é só nesse que as funcionalidades novas aparecem. Um
  ramo novo não ganha endereço nenhum — o `ramo.yml` só dispara no `dev`, e isso está no
  ficheiro e não na memória de quem trabalha. **O endereço continua a dizer `testes` embora o
  ramo se chame `dev`**: o que escolhe o ambiente é a flag `--branch` do comando, e esse endereço
  está partilhado e escrito na política de privacidade — não podia mudar com o nome do ramo.

  **Excepção temporária, desde 23/12/2026: `https://ensaio.hoquei.pages.dev`**, pedida pelo dono
  para acompanhar no telemóvel a simulação do sábado 9/01/2027. É a app do `dev` a mostrar o ensaio
  de avarias mais recente, publicada pelo "DEV · Site do ensaio" (`ensaio.yml`) só quando esse ficheiro muda no `dev`, sem dados
  seus, e **apaga-se depois de validado** (`docs/03-backlog.md`, secção do ao vivo à prova de bala).

  A 10/10/2026 criei um sítio por funcionalidade e o dono parou-me: *"se temos o site de
  testes, é SÓ neste que eu quero ter as novas funcionalidades"*. Quatro sítios de testes são
  quatro sítios para alguém se enganar a partilhar — que foi exactamente o que aconteceu
  nessa manhã — e quatro cópias de dados a envelhecer em ritmos diferentes.

  **Uma experiência que não pode ir a produção fecha-se no código, não no calendário.**
  Confiar em que alguém se lembre, no dia da publicação, de que havia uma experiência lá
  dentro é confiar de mais. O `directos.ts` teve essa trava amarrada ao anfitrião durante
  umas horas de 10/10/2026 e deixou de a ter quando o dono decidiu que a capacidade podia ir
  a produção; o que ficou no lugar dela é a mesma ideia noutra forma — **cada transmissão só
  conta no dia do jogo**, e por isso a lista vale vazia em qualquer outro dia sem ninguém a
  esvaziar à mão.

  **E o site de testes tem dados seus, e não depende de produção para nada.** Decisão do dono a
  30/10/2026: *"não quero dependência entre ambientes"*. De 10/10 a 30/10 o site de testes lia
  os dados de produção, e isso obrigava um ecrã novo que precisasse de um campo novo a esperar
  que o raspador fosse ao `main`. Agora os dados do site de testes vivem no R2
  (`ok4sticks-dados-testes/estado/v1.tar.gz`, desde 04/12/2026) e só mudam quando se carrega no
  botão do `ramo.yml` ou no "DEV · Ronda no contentor", com o raspador do `dev`. **Cada finalidade do botão diz o que custa à APL**, e o botão recusa
  correr enquanto o ciclo ao vivo estiver a pedir. A idade dos dados é a do último clique, e isso
  foi escolhido: zero pedidos quando ninguém está a testar. O ciclo ao vivo não corre lá.

  Isto não é arrumação: a 09/10/2026 comitei para `main` um redesenho que ele queria ver em
  testes primeiro, e as **sete** publicações seguintes — todas para outras coisas — levaram-no
  ao ar sem aprovação. Eu tinha-lhe escrito esse risco por palavras minhas e segui a publicar
  na mesma. Enquanto algo não aprovado estiver em `main`, **qualquer** publicação o leva.
- **Uma funcionalidade que não pode aparecer ainda vai a produção desligada, e o interruptor
  está registado.** `web/src/lib/bandeiras.ts` tem a lista, cada entrada com o que esconde, o
  que apagar quando sair, e uma **data** até à qual tem de estar resolvida — e um teste que
  falha quando essa data passa. É o que permite publicar tudo e mostrar só o aprovado, sem um
  ramo a servir de sala de espera. Quem acrescentar um interruptor acrescenta-o ali no mesmo
  commit; quem vir o teste a falhar resolve o interruptor ou empurra a data **por escrito**,
  e não apaga o teste.
- **Subir a versão em `web/src/lib/versao.ts` quando a alteração se nota a usar a app**, e
  escrever uma linha em `NOVIDADES` para quem a vai ver. Uma publicação que só mexe na
  consola, no raspador ou num workflow **não sobe a versão** — e é isso que impede o aviso de
  actualização de aparecer a toda a gente por nada.

  **O número sobe uma vez por entrega em produção, e não a cada merge no `dev`.** O `VERSAO` é
  o da **próxima** entrega: sobe na primeira alteração visível depois de uma segunda-feira, e
  as seguintes juntam-se à mesma entrada de `NOVIDADES`. Quem está em produção passa sempre
  de uma versão para a seguinte.

  Esta regra já esteve ao contrário, e as duas versões custaram alguma coisa. A 21/10/2026
  deixei cinco alterações debaixo da `1.7` e a app instalada do dono, no site de testes, nunca
  foi avisada — *"parece-me tudo igual"*. Corrigi passando a subir a cada merge, e a 26/10 ele
  viu no telemóvel o custo disso em produção: da `1.6` para a `1.8`, porque a `1.7` só existiu
  no `dev`. As duas coisas pediam números diferentes. **O aviso do site de testes vem agora de
  uma marca automática** — o `ramo.yml` passa o commit e a construção fica `1.9+40a5273` (ver
  `versaoDaConstrucao`) —, por isso cada merge no `dev` avisa sem ninguém subir nada à mão.
- **Guardamos texto de outras pessoas, e isso tem três obrigações.** A caixa "O que está mal"
  escreve na tabela `sugestao` da D1 desde 13/10/2026 — é a primeira vez que este projecto tem
  dados de alguém que não o próprio aparelho. Por isso: a política de privacidade enumera-a e
  diz a retenção; a caixa avisa **antes** de a pessoa escrever; e apaga-se a pedido, como já
  prometemos para os nomes de atletas. **Nem IP nem identificador** — o preço é não haver
  limite por pessoa, só um tecto diário global e um limite de tamanho. Um processo diário
  arquiva num repositório **privado**: palavras de outras pessoas não vão para uma issue
  pública, e o registo público de uma alteração é escrito pelas nossas.
- **O `/v1/*` passa por uma Function só, a que o lê do R2, e só com o plano pago.** De 13/10 a
  30/11/2026 a regra era o contrário: no plano grátis cada invocação conta para os 100 000 pedidos
  diários da conta Workers, e esgotá-los faz a Cloudflare **ignorar as Functions e servir só os
  ficheiros estáticos** — a 13/10 isso aconteceu duas vezes num dia, porque o `_routes.json`
  mandava todos os pedidos pelas Functions. A 30/11 o dono decidiu tirar os dados da GitHub
  (Decisão 8 em `docs/02-arquitetura-e-stack.md`), e os dados passaram a viver no R2, servidos por
  `web/functions/v1/` no mesmo endereço, para os builds antigos. **Isto só é seguro no Workers
  Paid**, onde passar dos 10 milhões incluídos é uma conta ($0,30 por milhão) e não uma queda: quem
  voltar ao plano grátis tem de pôr o `/v1/*` outra vez no `exclude` do mesmo commit. E a Function
  **cai no estático** sem a ligação `DADOS_V1` e quando o R2 não tem o ficheiro — há testes para as
  duas. Qualquer outro caminho muito pedido continua no `exclude`.
- **Publicar não é ter publicado: confirma-se a pedir ao site.** O
  `scripts/verificar_producao.py` corre depois de cada publicação, nos **dois** publicadores, e
  verifica nove coisas no site que está no ar — as Functions, a consola, os links directos, a
  cache do `/v1/*`, o contrato `/v1`, as ligas nacionais quando a publicação as leva, o
  `/versao.json`, a página sem código de terceiros e a caixa de sugestões. Nasceu a 13/10/2026, depois de
  produção servir **só os ficheiros estáticos durante 18 horas**: sem consola, sem contador,
  com os links de jogo a dar 404 e com os dados a congelar sete dias na borda. O CI estava
  verde e estava certo — o código, o build e o upload estavam bem, e a Cloudflare serviu mal.
  **Nenhum teste ao código apanha esta classe de avaria; só pedir ao site depois de publicar.**
  Quem acrescentar uma Function, uma regra no `_headers` ou um campo ao contrato acrescenta-lhe
  aqui a verificação no mesmo commit.
- **Durante uma janela de jogos há dois publicadores** — até produção ler o `/v1` do R2 (Decisão
  8): a partir daí um deploy do Pages só leva código, e cada escritor envia ao R2 só os ficheiros
  que ele mudou. Nunca fazer `wrangler pages deploy`
  a partir de uma cópia local: a árvore local é a do último commit e o CDN tem o que o ciclo
  ao vivo escreveu entretanto. Já apagou resultados reais duas vezes.
- **Publicar à mão publica a tua cópia, não o que está no GitHub — e isso vale para os
  Workers.** A 16/10/2026 o dono fundiu dois PRs e correu `npx wrangler deploy` no
  `worker/relogio`. Correu bem e publicou o Worker **antigo**: a cópia local estava cinco
  commits atrás e a vigia de produção que o PR trazia não ia lá dentro. Desde então o
  `relogio.yml` publica-o a partir do `main` quando o `worker/relogio/**` muda, corre os testes
  antes e sonda o Worker depois. **Um `wrangler deploy` à mão passa a ser a excepção**, e quem
  o fizer faz `git pull` primeiro e confirma com o `?producao` que publicou o que queria.
- **O contrato de dados `/v1/...` é público e há builds antigos em cache nos telemóveis.**
  Renomear um campo ou um caminho deixa esses telefones com uma app vazia e sem explicação.
  Texto mostrado ao utilizador não tem este problema; a forma dos dados tem.
- **Tudo em português**: identificadores, comentários, documentos, mensagens de commit. Um
  `const ganhouCasa` ao lado de um `const homeWin` é uma base de código em duas línguas.
- **Os comentários registam o *porquê*, não o *quê*.** E quando houve medição, registam o
  número e a data: "medido a 04/10: das 8 corridas saíram 2". É isso que impede o próximo a
  passar por aqui de repetir um erro já pago. Um comentário que descreve o código é ruído.
- **Código e documento no mesmo commit** quando o documento afirma algo sobre o código. A
  página de privacidade tem isto escrito dentro dela: ela enumera uma chave em
  `localStorage`, zero cookies e zero tipos de letra externos, e se alguma dessas coisas
  mudar a página deixa de ser verdade no mesmo instante.
- **Correr os dois conjuntos de testes antes de dar trabalho por feito:**
  `cd scraper && uv run pytest` e `cd web && npm run check && npx vitest run`.
- **Medir em vez de afirmar.** Este projecto tem um historial de conclusões erradas tiradas
  a olho e corrigidas por medição — a altura de um cabeçalho, a fiabilidade de um cron, o
  número de grafias de clube erradas. Quando há forma de medir, mede-se primeiro.
- **Verificar no browser o que é visível no browser.** As correcções de interface confirmam-se
  a 375×812, nos dois temas, e com os dados reais — não por leitura do código.
- **Quando um tipo de dado desaparece ou é substituído, abrir *todos* os ecrãs que o mostravam.**
  A 10/10/2026 o Mérito substituiu a tabela de pontos nos Escolares e Benjamins; verificou-se o
  ecrã da competição e não o da equipa, que ficou a dizer *"Esta equipa não tem classificação
  publicada"* durante quatro dias. Quem deu por isso foi o dono, no telemóvel. Verificar o ecrã
  que se mexeu não chega — a avaria aparece no outro.
- **A decisão de "o que é que este ecrã mostra" vive numa função pura, não dentro do `.svelte`.**
  Nenhum dos testes do `web/` monta um componente — não há jsdom nem testing-library no projecto,
  e isso é uma escolha. O preço é que qualquer defeito que viva no `{#if}` de um ecrã é invisível
  para a suite inteira. Trazer a decisão para um módulo (como o `classificacaoDaEquipa` no
  `lib/classificacao.ts`) põe-na ao alcance de um teste com os dados publicados verdadeiros, que
  é o que se pode fazer sem mudar a stack de testes. **Um ecrã com uma mensagem de "não há nada"
  tem de ter um teste que prove que ela não aparece num caso real.**
- **Um número medido que surpreende investiga-se até à causa antes de virar alarme.** Ao escrever
  o teste acima apareceram 44 equipas sem classificação; fui ver uma a uma e 39 eram Torneios
  Particulares e as outras equipas que só jogam eliminatórias, inscritas pela APL com o nome do
  clube sem sufixo. Nenhuma era defeito nosso. O teste fixa a **razão** e não o número, senão
  falha de cada vez que uma equipa entra ou sai.
- **Cuidado com a faixa que se arrasta.** Estão três dias montados ao mesmo tempo, por isso
  um `querySelector` apanha o vizinho fora do ecrã. Já enganou um teste e o tour guiado.
- Nomes de atletas são publicados em todos os escalões, por decisão do dono a 30/09/2026. O
  filtro que os omite abaixo de sub-17 continua implementado e testado
  (`--anonimizar-formacao`). Não o remover.
- A política de privacidade promete remover um nome a pedido, sem justificação. O endereço de
  suporte vive num só sítio: `web/src/lib/contacto.ts`.
- Repeatability rule: when a task, or a stable part of it, is reasonably
  expected to run more than once, the work is not complete until it leaves the
  smallest suitable deterministic path under version control. Reuse an existing
  path first. Otherwise add a script or task, hook or CI check, scheduled job,
  skill or pipeline, or a loop only when iteration and a verifiable done-rule
  are required.
  Size the mechanism against its payback before building it: state the
  expected number of runs over a named horizon, the cost of one manual run,
  and the cost of building and owning the path. When the build does not pay
  back inside that horizon, keep the task manual and record that decision
  where the next operator will look. Frequency alone does not justify
  automation, and neither does a paid subscription.
  Document the trigger and verification. Keep irreducible judgement as an
  explicit human checkpoint; do not automate an unstable process or oracle.
- Não reverter nem sobrepor alterações de outro agente. Inspeccionar o estado sujo antes de
  editar.
- Não guardar credenciais nem segredos no repositório. O token da GitHub vive como segredo
  do Cloudflare Worker e o dono nunca o passa a ninguém.

## Confidencialidade

**O conteúdo deste projecto não sai deste contexto.** Por instrução do dono a 06/10/2026:
nada do que aqui está ou aqui se cria — código, dados, decisões, documentos, medições,
números — é reutilizado em propostas, apresentações, conversas com clientes ou qualquer outro
trabalho. Não é material de exemplo, não é caso de estudo, e não alimenta nenhuma skill de
pré-venda ou de arquitectura.

O limite honesto desta regra: ela vale onde este ficheiro é lido, isto é, ao trabalhar neste
repositório. Uma sessão aberta noutra pasta não o lê — e nessa sessão também não há acesso a
este projecto, a não ser que alguém lho entregue. Se isso acontecer, a regra é esta.

## Writing Conventions

- **Reportar: telegráfico por omissão, prosa quando a conclusão muda.** Estado, progresso e
  confirmações em poucas linhas — "corri, passou, publiquei" não precisa de parágrafos.
  Prosa com a evidência em três casos: quando uma medição muda a conclusão, quando discordo
  do dono, e quando me corrijo. Aí dizer o que se mediu, onde, e porque é que a conclusão
  anterior estava errada — foi assim que se apanharam os quatro jogos sem resultado e a lista
  com dez minutos de atraso, e foi assim que o dono me corrigiu duas vezes com razão.
- **Nunca sacrificar a gramática pela concisão.** É o que transforma notas curtas em notas
  que ninguém relê. Cortar palavras, não cortar o porquê.
- O travessão (`—`) usa-se à vontade: está em 113 sítios só no backlog. E o traço de meia
  risca (`–`) é o traço dos resultados na interface, `1 – 0`, em quatro componentes. A regra
  do andaime que proibia os dois era incompatível com o projecto.
- Identificadores curtos aparecem sempre com o nome legível ao lado.
- Mensagens de commit: uma linha de assunto que diz o que mudou para o utilizador, e um
  corpo que diz o que estava errado, como se soube, e o que se mediu.
- **Nunca escrever `[skip ci]` à letra numa mensagem de commit, nem a citá-lo.** O GitHub obedece
  à etiqueta esteja ela onde estiver na mensagem, assunto ou corpo, e o PR fica **sem corrida
  nenhuma** — não uma corrida vermelha, que se via, mas nenhuma. Medido a 18/10/2026: um PR cujo
  corpo explicava que os commits do robô levam a etiqueta esteve **dez minutos** sem CI, através
  de abrir, fechar, reabrir e um `synchronize`, enquanto um PR de controlo recebeu CI em **17
  segundos** — e continuou a recebê-lo mesmo depois de lhe acrescentar um workflow, o que
  arrumou a hipótese errada de que a culpa era de tocar em `.github/workflows/`. Para falar da
  etiqueta num commit, escreve-se sem os parênteses rectos.
