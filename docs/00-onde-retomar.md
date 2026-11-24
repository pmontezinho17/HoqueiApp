# Onde retomar

**Estado a 13/10/2026** · produção 🟢 [hoquei.pages.dev](https://hoquei.pages.dev) na versão
**1.1** · testes 🟢 [testes.hoquei.pages.dev](https://testes.hoquei.pages.dev) na **1.2**.

Este documento diz **em que pé está o projecto e por onde continuar**. O histórico vive nos
commits e no [03-backlog.md](03-backlog.md), que tem o estado item a item — e uma regra que se
aprendeu a pagar: *um backlog que mente é pior do que não ter nenhum*. Este ficheiro tinha nove
dias de atraso quando foi reescrito, e metade do que dizia já era falso.

## O que existe

| Ecrã | O que faz |
|---|---|
| `/` **Jogos** | fita de datas que se arrasta, equipas seguidas no topo, competições como secções colapsáveis, séries como sub-cabeçalho, minuto do jogo a decorrer |
| `/clube` **O Meu Clube** | favoritos por clube+escalão, próximo jogo, último resultado, posições |
| `/competicoes` | 20 grupos (de 37 competições), por escalão, só as que decorrem por omissão |
| `/competicoes/[grupo]` | Classificação · Calendário · Marcadores, séries empilhadas — e **Mérito** nos Encontros Distritais, onde o Artigo 92.º se aplica ([09-regulamento-apl.md](09-regulamento-apl.md)) |
| `/jogo/[id]` | cronologia, ficha, boletim, equipa técnica, barra compacta colada ao topo |
| `/equipa/[escalao]/[clube]` | a equipa: resumo, jogos, plantel |
| `/privacidade`, `/ajuda`, `/procurar`, `/mais` | o menu do ☰ e os ícones do cabeçalho |

Porque três separadores e não cinco: [04-benchmarking.md](04-benchmarking.md). Nem a FotMob nem
a Sofascore põem classificações no topo — vivem dentro da competição —, e esconder navegação
primária num menu corta a descoberta a metade.

Nos dados publicados: **37 competições, 803 jogos, 335 fichas, 213 feeds ICS**.

Testes: **315 no `scraper/`** (cinco deles marcados `fonte`, informativos no CI) e **297 no
`web/`**. Correr os dois antes de dar trabalho por feito:

```bash
cd scraper && uv run pytest
```

```bash
cd web && npm run check && npx vitest run
```

## Como isto chega ao ar

**Uma entrada no `main` publica, desde 15/10/2026.** Quem leva código novo ao site é sempre o
`dados.yml` — agora com três gatilhos: o agendamento, o botão (`publicar_sempre` ou
`so_publicar`) e um `push` no `main`. Um push num ramo qualquer continua a não publicar nada.

Isto nasceu de o dono ter ligado a integração Git do Cloudflare Pages a 14/10 para não depender
de ninguém para publicar — objectivo certo. O problema era quem construía: a Cloudflare constrói
com as definições dela, que não sabem que a app vive em `web/` nem que as Functions estão em
`web/functions`, e a 15/10 às 08:42 produção servia só ficheiros estáticos. **O alias daquela
mesma publicação dava 404 também**, e foi isso que separou este caso do de 13/10, onde o alias
servia tudo bem e a culpa era da configuração do anfitrião. Mantém-se o comportamento, troca-se
quem o faz: publica o workflow que constrói bem, corre os testes e verifica o site a seguir.

**O `main` é produção e o `dev` é onde o trabalho se acumula**, desde 17/10/2026 — o processo
inteiro está em [10-processo.md](10-processo.md). Ramos de funcionalidade saem do `dev` e voltam
ao `dev`; à segunda-feira um PR leva o pacote da semana ao `main`. Há **um** site de testes e só
um, e ele continua a chamar-se `testes.hoquei.pages.dev` embora o ramo se chame `dev`: o que
escolhe o ambiente é a flag `--branch` do comando, não o ramo. O site de testes lê os **dados de
produção** e difere só no código; desde 15/10 tem **base de dados própria**
(`ok4sticks-dados-testes`, ligada ao ambiente de *Preview*), para os dois ambientes serem iguais.

**As bandeiras deixaram de ser o mecanismo de entrega**, por decisão do dono a 17/10: código
inactivo em produção continua a ser código que foi para lá. O registo está em
`web/src/lib/bandeiras.ts`, cada entrada com o que esconde, o que apagar quando sair, e uma data
até à qual tem de estar resolvida — com um teste que falha quando a data passa.

**Publicar não é ter publicado.** O `scripts/verificar_producao.py` corre depois de cada
publicação nos dois publicadores e pergunta ao site se ele está a servir o que lhe mandámos.
Correr à mão contra qualquer dos dois:

```bash
python3 scripts/verificar_producao.py --base https://testes.hoquei.pages.dev
```

## As rondas de recolha

O problema nunca foi a cadência, foi **ninguém acordar o processo**: medido num sábado inteiro,
das 8 corridas agendadas do `dados.yml` saíram 2 e das 3 do `aovivo.yml` saíram **zero**.

**Desde 24/11/2026, quem acorda tudo é o relógio, e só ele.** Os `schedule` saíram do `dados.yml`,
do `aovivo.yml` e do `saude.yml`, porque a segunda camada não segurava nada: de 15 a 22/11 a rede
do ao vivo teve 11 de 104 disparos e nenhum apanhou um jogo, e o `dados.yml` teve 3 de 8 rondas
num sábado. As rondas do publicador estão nas `RONDAS` do `worker/relogio/src/index.js`, às mesmas
horas de antes. O que o ciclo tem de seu:

1. **ciclo longo** (5 h, rondas de 30 s), que sai quando não há nada a decorrer e o próximo jogo
   está a mais de 40 minutos;
2. **`concurrency` como revezamento**: uma corrida que dispare com outra a correr espera e
   arranca a seguir. É a única forma de auto-encadeamento sem um token pessoal. O relógio não
   dispara uma terceira com uma já à espera, porque cada disparo cancelava o anterior.

E por cima, o **relógio** (`worker/relogio/`): um Worker que de 10 em 10 minutos lê a nossa
própria agenda e lança a ronda ao vivo se houver jogo a decorrer ou a começar dentro de 45
minutos. Existe porque os `cron` da Cloudflare disparam e os da GitHub não — está medido. Traz
também um cão de guarda que corrige, em vez de avisar, quando há jogos que já deviam ter acabado
e continuam sem resultado.

**E está a trabalhar**, não é teoria: das últimas 60 corridas do `aovivo.yml`, **32 foram
lançadas por ele** (`workflow_dispatch`) e 28 pelo agendador da GitHub — contado a 13/10/2026.
Num dia sem jogos ele não lança nada, de propósito, e por isso um dia desses dá só agendadas.

**Desde 15/10/2026 é também ele que vigia produção.** A cada tique faz *uma* sonda — um `GET`
ao `/contar`, onde só um 204 é "está bom" — e, se ela não responder como deve, dispara o
`saude.yml`, que é quem corre as sete verificações a sério e abre o registo. As verificações
não foram reescritas no Worker de propósito: duas implementações da mesma pergunta divergem no
dia em que alguém corrige uma só.

Isto saiu da GitHub porque o agendador dela não serve para vigiar: medido a 15/10, a vigia de
quinze em quinze minutos teve a última corrida às 07:01 e às 08:46 ainda não tinha havido
outra — uma hora e três quartos, precisamente na manhã em que produção servia só ficheiros
estáticos, e quem deu por isso foi o dono ao abrir a app. O `saude.yml` ficou com o seu `cron`
até 24/11/2026, como segunda camada; saiu nesse dia com os outros, porque o relógio já sonda de 10
em 10 minutos e os dois publicadores correm as verificações depois de cada publicação.

**Fecho do dia às 00:30**: o dia que acabou fecha-se e a mesma corrida republica a agenda, que é
o que estabelece os jogos de hoje — é por aqui que entra um jogo antecipado ou adiado. Essa ronda
corre sempre, e é ela que permite a regra de **num dia sem jogos não se pedir nada** (medido:
eram 28% de tudo o que pediríamos à APL até dezembro).

## O que está em curso (13/10/2026)

Quatro PRs abertos contra o `main`, nenhum junto — o dono junta-os num pacote ao fim da semana.
Todos já estão no `dev`, e por isso no site de testes.

| PR | O quê |
|---|---|
| #26 | a caixa "O que está mal" grava na D1 e vira registo sozinha |
| #27 | os avisos passam a saber fechar-se |
| #28 | B1.13 fecha-se sem código — as grafias de clube já não estão erradas |
| #29 | o sinal de "app aberta" volta, pelo lado do cliente |

O `sugestoes.yml` **nunca correu** e não pode correr: a GitHub só conhece workflows do ramo por
omissão, e ele ainda está num ramo. Faltam-lhe também o repositório privado `ok4sticks-sugestoes`
e o segredo `TOKEN_SUGESTOES`.

## Ver o estado sem ler 3 700 linhas

```bash
python3 scripts/estado.py
```

Diz três coisas: os itens do backlog que ainda estão abertos, por prioridade; as sugestões já
arquivadas no repositório privado; e as que a D1 tem à espera do processo diário. Lê e não
escreve nada, e não toca na APL. Nasceu de uma pergunta do dono a 16/10/2026 — *"como é que eu
consigo ver o que temos em backlog para fazer?"* — porque as respostas existiam e nenhuma era
prática.

Quando não conseguir ler a D1 **diz isso**, em vez de dizer que não há sugestões: uma sessão do
`wrangler` expirada contada como zero é pior do que um erro, porque ninguém vai procurar. A cura
é `npx wrangler login`.

## O que falta, por valor

A lista a sério está no [03-backlog.md](03-backlog.md), secção *Próximo incremento*. Em resumo:

1. **pôr isto na mão de 5–10 pessoas** (L7.6/L7.7) — é o que muda o que vale a pena fazer a
   seguir; tudo o resto é adivinhar;
2. **movimento quando o resultado muda** — hoje um 2–1 passa a 3–1 e não se nota;
3. **Fase 9, a base de dados** — jogos antecipados, histórico, `events.json`;
4. **Fase 5, notificações** — o maior bloco que resta, e depende da 3.

## As coisas que mordem

Cinco, todas pagas com dinheiro real — tempo e dados errados no ar:

* **Durante uma janela de jogos há dois publicadores.** Nunca fazer `wrangler pages deploy` de
  uma cópia local: a árvore local é a do último commit e o CDN tem o que o ciclo ao vivo escreveu
  entretanto. Já apagou resultados reais duas vezes.
* **As Pages Functions têm quota.** No plano grátis cada invocação conta para os 100 000 pedidos
  diários da conta, e esgotá-los faz a Cloudflare **ignorar as Functions** e servir só os
  ficheiros estáticos — sem consola, sem contador, links directos a dar 404. Aconteceu duas vezes
  a 13/10, porque o `_routes.json` mandava lá **todos** os pedidos, incluindo cada sondagem de
  dados de cada telemóvel. Quem acrescentar um caminho muito pedido põe-no no `exclude`.
* **Produção degrada-se sozinha.** Com produção em baixo, o alias da **mesma** publicação servia
  tudo bem, do mesmo cliente e no mesmo minuto — logo é a configuração do anfitrião que se perde,
  e nada no repositório controla isso. Uma publicação nova repõe. É o que o `saude.yml` vigia de
  quinze em quinze minutos.
* **O contrato `/v1/...` é público e há builds antigos em cache nos telemóveis.** Renomear um
  campo ou um caminho deixa esses telefones com uma app vazia e sem explicação.
* **A faixa de dias tem três dias montados ao mesmo tempo**, por isso um `querySelector` apanha o
  vizinho fora do ecrã. Já enganou um teste e o tour guiado.

## Como ler um vídeo que o dono envia

Esta máquina não tem `ffmpeg` nem skill de vídeo. O caminho é Swift compilado na hora:
`AVAssetReader` para os fotogramas — **não** `AVAssetImageGenerator`, que encosta ao keyframe e
devolve o mesmo fotograma várias vezes — e `SpeechTranscriber` do macOS 26 para o áudio, em
`pt-PT`, tudo no aparelho. 65 s de vídeo = ~14 s. **O pedido real estava no áudio das duas
vezes**; pelos fotogramas sozinhos classifiquei mal a prioridade.

## Três coisas para quem chega agora

1. **A fonte é `{tenant}.assyssoftware.es/intranet/web/`** — HTML, sem API. Tenants confirmados:
   `fpp` (nacional), `aplisboa`, `apsetubal`; um parser serve todos. Cada jogo tem ~80 KB de
   detalhe em `partido.asp?id=N`.
2. **A app nunca faz scraping.** Raspador em Python → JSON estático no CDN → cliente fino que só
   lê. É a Decisão 1 em [02-arquitetura-e-stack.md](02-arquitetura-e-stack.md) e não está em
   discussão.
3. **Um `css("div.a, div.b")` no selectolax devolve os nós agrupados por selector**, não por
   ordem no documento. A primeira versão do parser de competições caminhava por irmãos e punha
   todas as provas na última categoria. A ligação certa é explícita: `onclick="verComp(N)"` →
   `div#cN`. Há um teste a guardar isto.
