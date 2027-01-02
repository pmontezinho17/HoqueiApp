-- Esquema do `ok4sticks-dados` (D1), criado a 09/10/2026.
--
-- ## Este ficheiro é o comando que constrói uma base, e não só a sua descrição
--
--     npx wrangler d1 execute ok4sticks-dados --remote --file dados/esquema.sql
--
-- Tudo aqui é `CREATE TABLE IF NOT EXISTS`, logo correr isto numa base cheia não faz nada e
-- correr numa base vazia constrói-a inteira. É assim que se criou a base **de testes** igual à
-- de produção, trocando o nome:
--
--     npx wrangler d1 execute ok4sticks-dados-testes --remote --file dados/esquema.sql
--
-- ## São duas bases, e isso foi decisão do dono a 13/10/2026
--
-- *"eu quero garantir que os dois ambientes estão iguais. mas para isso temos de criar uma
-- nova BD D1 que seja só para testes"*. Criada nesse dia, em WEUR, com este ficheiro:
--
--   `ok4sticks-dados`          ligada como `DADOS` no ambiente **Production** do Pages;
--   `ok4sticks-dados-testes`   ligada como `DADOS` no ambiente **Preview**.
--
-- O site de testes passa a ter a app inteira a funcionar — consola, contadores, caixa de
-- sugestões — **com os seus próprios números**, que é o que faltava para ele diferir de
-- produção só no código. Antes não havia ligação nenhuma em Preview, e metade das Functions
-- respondia 503 lá.
--
-- Isto é configuração de painel: não há nada no repositório que a controle, e por isso não há
-- teste que a confirme. Quem quiser saber qual está ligada pergunta ao site —
-- `scripts/verificar_producao.py` dá 503 na caixa de sugestões quando não há base nenhuma.
--
-- **O que isto não faz é migrar.** Acrescentar uma coluna a uma tabela que já existe exige um
-- `ALTER TABLE`, e o `IF NOT EXISTS` passa por ela em silêncio — apanhado a 13/10/2026, no
-- `functions/sugerir.js`, onde custou um 503 e uma sugestão perdida no ensaio local. Quem
-- acrescentar uma coluna a uma tabela viva trata disso à parte.
--
-- ## Porque é que isto saiu do KV
--
-- Estava tudo em dois armazéns chave-valor, e a Cloudflare mandou um aviso de 50% do limite
-- diário: **1 000 escritas por dia** no plano gratuito. Medido a 08/10, uma noite com quatro
-- jogos: ~800 escritas do observador e ~150 dos contadores do site. Sábado tem 36 jogos das
-- 10:00 às 21:00 e precisaria de ~1 560 só do observador.
--
-- O D1 dá **100 000 linhas escritas por dia** — cem vezes a margem. Mas a razão a sério não
-- é o número: é que **isto são tabelas**. Um registo de observações tem hora, jogo, antes e
-- depois; um contador por ecrã e por dia é uma linha com um número. Pôr isso num chave-valor
-- obrigava a ler-somar-escrever, que **não é atómico e já nos custou uma contagem perdida**
-- — medida a 06/10, três pedidos deram dois. Aqui é um `ON CONFLICT ... DO UPDATE`, que o
-- SQLite resolve sem corrida.
--
-- O KV tem ainda um tecto que o plano pago **não** levanta: uma escrita por segundo na mesma
-- chave. Num sábado com trinta pessoas a abrir a app ao mesmo tempo, isso é perder contas
-- por desenho.

-- ─────────────────────────────────────────────────────────────────────────────────────────
-- O que o observador vê: uma linha por acontecimento.
--
-- Append-only de propósito. Nunca se actualiza uma linha destas — o que aconteceu às 20:03
-- aconteceu, e se o quisermos reinterpretar fazemo-lo na consulta.
CREATE TABLE IF NOT EXISTS observacao (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  dia        TEXT NOT NULL,              -- data de Lisboa, 'AAAA-MM-DD'
  hora       TEXT NOT NULL,              -- 'HH:MM:SS' de Lisboa
  tipo       TEXT NOT NULL,              -- publicacao | resultado | ao_vivo | situacao | jogo | saude | erro | aviso
  jogo       INTEGER,                    -- id do jogo, quando o evento é de um jogo
  de         TEXT,                       -- '0-0'
  para       TEXT,                       -- '0-1'
  situacao   TEXT,                       -- '1ª Parte (18:23)'
  a_decorrer INTEGER,                    -- jogos em campo no momento — distingue silêncio de paragem
  detalhe    TEXT                        -- o resto, em JSON, para não inventar colunas a cada evento novo
);
CREATE INDEX IF NOT EXISTS idx_observacao_dia ON observacao (dia, hora);

-- ─────────────────────────────────────────────────────────────────────────────────────────
-- Quem usa a app. Uma linha por dia e por ecrã, somada com `ON CONFLICT`.
--
-- `aberturas` é amostrado 1 em 10 — ver `web/functions/_middleware.js` — e por isso guarda-se
-- a amostra e multiplica-se na leitura. Dizer "12" quando se contaram 12 de ~120 seria mentir
-- por omissão.
CREATE TABLE IF NOT EXISTS visita (
  dia  TEXT NOT NULL,
  ecra TEXT NOT NULL,                    -- '/', '/clube', ..., 'outro', 'aberturas'
  n    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (dia, ecra)
);

-- Aparelhos distintos por dia, e quantos deles eram novos. Contagem **exacta**: é o próprio
-- aparelho que decide se já foi contado hoje, guardando uma data — ver `lib/presenca.ts`.
-- Não há identificador nenhum, logo não se sabe se o aparelho de hoje é o mesmo de ontem.
CREATE TABLE IF NOT EXISTS aparelho (
  dia   TEXT PRIMARY KEY,
  total INTEGER NOT NULL DEFAULT 0,
  novos INTEGER NOT NULL DEFAULT 0
);

-- ─────────────────────────────────────────────────────────────────────────────────────────
-- O que pedimos à APL, por hora e por tipo de página.
--
-- **Nada disto conta operações da Cloudflare** — são pedidos ao servidor da associação, feitos
-- pelo raspador numa máquina da GitHub. As duas contas confundem-se com facilidade e é por
-- isso que esta tabela diz `fonte` no nome.
CREATE TABLE IF NOT EXISTS pedido_fonte (
  dia  TEXT NOT NULL,
  hora INTEGER NOT NULL,                 -- 0–23, hora de Lisboa
  tipo TEXT NOT NULL,                    -- competiciones | calendario | clasificacion | ficha
  n    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (dia, hora, tipo)
);

-- Cada ida à APL, uma linha por processo que pediu, publicasse ou não. Desde 30/10/2026 (B9.31).
--
-- A `pedido_fonte` acima só via as rondas que publicavam, porque contava pela diferença entre
-- dois `meta.json`. Nessa madrugada a ronda das 00:30 pediu 39 páginas, não publicou, e a
-- consola deu zero. Esta conta quem pede: o raspador envia-a ao `POST /ronda` do observador
-- no fim de cada processo — ver `scraper/src/hoquei/registo.py`.
--
-- **Onde um dia tem linhas aqui, é esta a conta que vale**, e nunca as duas somadas: seria
-- contar duas vezes cada ronda que publicou. A `pedido_fonte` fica a ser escrita como antes —
-- é a conta dos dias anteriores, e a diferença entre as duas, num dia, é o que as rondas sem
-- novidade pediram.
--
-- **É criada pelo próprio Worker**, antes da primeira escrita, como a `sugestao` pela sua
-- Function — criar tabelas de fora exige um token com âmbito de D1. Está aqui para se saber
-- que existe.
--
-- Não se apaga: ~600 linhas num sábado de ciclo ao vivo, ~100 bytes cada, uns 20 MB por ano
-- contra os 5 GB do plano — e é o histórico de quanto pesamos na fonte.
CREATE TABLE IF NOT EXISTS ronda_fonte (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  dia      TEXT NOT NULL,                -- data de Lisboa do fim da ronda
  hora     TEXT NOT NULL,                -- 'HH:MM:SS' de Lisboa do fim da ronda
  origem   TEXT NOT NULL,                -- producao | aovivo | testes | sonda
  total    INTEGER NOT NULL,
  falhados INTEGER NOT NULL DEFAULT 0,
  por_tipo TEXT NOT NULL,                -- '{"calendario":37,"competiciones":2}'
  corrida  TEXT                          -- o id da corrida das Actions, para se poder ir ver
);
CREATE INDEX IF NOT EXISTS idx_ronda_fonte_dia ON ronda_fonte (dia);
-- a "última ida ao hp.fpp.pt" numa linha; sem isto percorria a tabela toda (22/11/2026)
CREATE INDEX IF NOT EXISTS idx_ronda_fonte_origem ON ronda_fonte (origem, id);

-- Os totais da `ronda_fonte`, somados quando cada ronda chega (22/11/2026). São o que a consola
-- lê em vez de percorrer as rondas: medido nesse dia num SQLite com 20 800 rondas, uma carga da
-- consola passava por ~28 000 linhas e passa por ~400. O D1 não tem vistas materializadas, e uma
-- `VIEW` lê as linhas de base de cada vez — por isso são tabelas, e a soma faz-se na mesma
-- transacção que guarda a ronda. A primeira ronda depois de publicar reconstrói-as a partir da
-- `ronda_fonte` e deixa a `marca`; até lá a consola lê como antes. Ver `SQL_TOTAIS` no
-- `worker/observador/src/index.js`. Também as cria o Worker.
CREATE TABLE IF NOT EXISTS ronda_hora (
  dia    TEXT NOT NULL,
  hora   INTEGER NOT NULL,               -- 0–23, de Lisboa
  origem TEXT NOT NULL,
  tipo   TEXT NOT NULL,
  n      INTEGER NOT NULL,
  PRIMARY KEY (dia, hora, origem, tipo)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS ronda_dia (
  dia     TEXT NOT NULL,
  origem  TEXT NOT NULL,
  rondas  INTEGER NOT NULL,
  pedidos INTEGER NOT NULL,
  PRIMARY KEY (dia, origem)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS marca (
  nome   TEXT PRIMARY KEY,               -- 'totais_ronda': os totais já foram reconstruídos
  quando TEXT NOT NULL
);

-- O estado mais recente do observador: um registo só, para a consola saber "agora" sem
-- varrer a tabela de observações.
CREATE TABLE IF NOT EXISTS estado (
  id          INTEGER PRIMARY KEY CHECK (id = 1),
  actualizado TEXT NOT NULL,
  json        TEXT NOT NULL
);

-- ─────────────────────────────────────────────────────────────────────────────────────────
-- ## Retenção
--
-- **O D1 não tem expiração.** O KV tinha um TTL — 120 dias nos ecrãs, 400 nos aparelhos — e
-- limpava-se sozinho; aqui as linhas ficam até alguém as apagar. Quem apaga é o observador,
-- na primeira leitura de cada dia novo: `DELETE FROM observacao WHERE dia < date(?, '-90
-- days')`, um comando por dia em vez de um a cada uma das ~1 400 invocações.
--
-- Só a `observacao` é apagada. Um dia de jogos dá ~2 000 linhas, logo 90 dias são ~180 000
-- linhas e uns 20 MB contra os 5 GB do plano. As outras três tabelas são uma linha por dia
-- (ou por dia e hora) e são precisamente o histórico que se quer ver crescer — apagá-las era
-- perder a resposta a "o uso está a crescer?".

-- ─────────────────────────────────────────────────────────────────────────────────────────
-- Entradas por hora, separando quem é novo de quem já cá tinha vindo. Pedido pelo dono a
-- 09/10/2026: *"um gráfico de quando as pessoas entravam na aplicação por hora... em cada
-- barra podia estar a distinção entre o que é novo e o que não é"*.
--
-- **É a mesma escrita da tabela `aparelho`, com a hora.** Não é uma segunda contagem nem um
-- segundo toque: o `/contar` escreve nas duas na mesma `batch`, e a soma das horas de um dia
-- é, por construção, o total desse dia. Se alguma vez divergirem, é sinal de que uma das
-- escritas falhou — e isso é informação, não ruído.
--
-- Porque é que não se acrescentou a hora à tabela `aparelho` em vez disto: porque a chave
-- dela é o dia, e é essa chave que faz o `ON CONFLICT` somar o total diário sem corrida.
-- Partir a chave para incluir a hora obrigava a somar 24 linhas para responder à pergunta
-- mais frequente, que é "quantos aparelhos hoje".
CREATE TABLE IF NOT EXISTS entrada_hora (
  dia   TEXT NOT NULL,
  hora  INTEGER NOT NULL,                 -- 0–23, hora de Lisboa
  novos INTEGER NOT NULL DEFAULT 0,       -- primeira vez que este aparelho abre a app
  volta INTEGER NOT NULL DEFAULT 0,       -- já cá tinha vindo noutro dia
  PRIMARY KEY (dia, hora)
);

-- ─────────────────────────────────────────────────────────────────────────────────────────
-- As sugestões da caixa "O que está mal". Pedido do dono a 13/10/2026: que a sugestão virasse
-- registo no GitHub sozinha, em vez de ficar num email à espera de alguém a copiar.
--
-- **É a primeira tabela deste projecto com texto de outras pessoas**, e isso tem três
-- consequências que não são opcionais:
--
--   1. a política de privacidade enumera-a, diz o que fica e por quanto tempo;
--   2. a caixa avisa **antes** de a pessoa escrever;
--   3. apaga-se a pedido, como já prometemos para os nomes de atletas.
--
-- O que **não** está aqui, de propósito: nem IP, nem identificador, nem cabeçalhos. É a mesma
-- promessa que a tabela `aparelho` cumpre. O preço é não haver limite por pessoa — há um tecto
-- diário global e um limite de tamanho, no `functions/sugerir.js`, e é mais grosseiro de
-- propósito, porque a alternativa era guardar quem é cada um.
--
-- A `ramo` não é um identificador de pessoa, é de **ambiente**: diz qual é o nosso site, não
-- quem escreveu. Existe para o dono poder experimentar a caixa no site de testes sem que os
-- ensaios virem registos a par das sugestões reais — o `sugestoes.yml` só arquiva onde ela é
-- `NULL`, e o tecto diário também só conta essas.
--
-- A `issue` é o que impede duplicados: o processo diário só olha para as linhas onde ela é
-- `NULL`, e escreve lá o número depois de criar o registo. Sem isso, uma corrida repetida
-- criava a mesma issue duas vezes.
--
-- **A tabela é criada pela própria Function** (`CREATE TABLE IF NOT EXISTS` antes da escrita),
-- e não aqui à mão: a ligação da D1 é o único caminho garantido, porque criar tabelas de fora
-- exige o token da Cloudflare com âmbito de D1, que pode não estar lá. Fica escrita neste
-- ficheiro porque é aqui que se vem ver o que existe.
--
-- Retenção: 180 dias, apagados pelo processo diário. Uma sugestão de há seis meses ou já virou
-- trabalho ou já não é verdade sobre a app que existe.
CREATE TABLE IF NOT EXISTS sugestao (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  dia    TEXT NOT NULL,              -- data de Lisboa, 'AAAA-MM-DD'
  hora   TEXT NOT NULL,              -- 'HH:MM:SS' de Lisboa
  texto  TEXT NOT NULL,              -- o que a pessoa escreveu, até 2000 caracteres
  ecra   TEXT,                       -- onde estava: '/jogo/9539?aba=equipas'
  versao TEXT,                       -- a versão da app que ela tinha
  ramo   TEXT,                       -- 'testes' se veio do site de testes; NULL = produção
  issue  INTEGER                     -- o número do registo criado; NULL = ainda por arquivar
);
CREATE INDEX IF NOT EXISTS idx_sugestao_por_arquivar ON sugestao (issue) WHERE issue IS NULL;

-- ─────────────────────────────────────────────────────────────────────────────────────────
-- Quem ainda bate à porta de um site de ramo. Pedido pelo dono a 10/10/2026, no dia em que
-- partilhou `testes.hoquei.pages.dev` em vez do endereço a sério: *"Sim quero saber"*.
--
-- A pergunta que isto responde é uma decisão, não curiosidade: se daqui a uns dias ainda
-- houver gente a bater, o link anda a circular — num grupo, num favorito partilhado — e o
-- dono tem de avisar as pessoas directamente em vez de esperar que a porta resolva sozinha.
--
-- `evento` separa duas coisas que não se podem somar:
--
--   aviso   alguém viu a porta — é o número que interessa, e são estranhos;
--   entrou  alguém escreveu a chave — é o dono, e serve para o descontar do outro.
--
-- **Isto é uma tabela à parte de propósito.** O `ramo.yml` promete que o tráfego de testes
-- não entra nas contagens reais, e essa promessa era garantida por não haver ligação à base
-- de dados no ambiente de Preview. Deixa de ser: a ligação passa a existir para isto. Quem a
-- garante agora é o `_middleware.js`, que trata os sites de ramo e **sai antes** de chegar ao
-- contador do `visita`. Há um teste só para isso, porque é o género de coisa que se perde
-- numa reorganização e que ninguém nota — os números reais é que ficavam inflados em
-- silêncio.
--
-- **E desde 13/10/2026 estas linhas nascem na base de testes, não nesta.** A porta só aparece
-- em sites de ramo, os sites de ramo são o ambiente de Preview, e o Preview está ligado ao
-- `ok4sticks-dados-testes`. Por isso o `scripts/quem-bate.sh` pergunta **lá**: a tabela existe
-- nas duas bases, e na de produção fica vazia para sempre. Não é desarrumação — a porta é uma
-- coisa de testes, e o número que ela dá é sobre testes.
--
-- Medido nesse dia, e não deduzido: uma navegação a `testes.hoquei.pages.dev` com `User-Agent`
-- de iPhone deixou `testes/aviso=1` na base de testes e **zero** na de produção. A linha foi
-- apagada a seguir, pela razão que o `quem-bate.sh` explica — uma visita minha a confirmar que
-- a porta está de pé não é uma pessoa perdida, e contá-la seria responder a outra pergunta.
CREATE TABLE IF NOT EXISTS porta (
  dia    TEXT NOT NULL,
  ramo   TEXT NOT NULL,                   -- 'testes', 'versoes', ou o id de uma publicação
  evento TEXT NOT NULL,                   -- 'aviso' | 'entrou'
  n      INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (dia, ramo, evento)
);


-- Que tipo de aparelho abriu a app, por dia. Pedido pelo dono a 21/10/2026, depois de
-- perguntar se dava para distinguir iPhone de Android e de se descobrir que o painel da
-- Cloudflare lho mostrava **porque havia um beacon de terceiros injectado em todas as
-- páginas** — coisa que a `/privacidade` diz pelo nome que não existe aqui. O beacon sai; a
-- pergunta fica, e responde-se sem terceiros.
--
-- **É a primeira vez que este projecto guarda alguma coisa sobre o aparelho de quem visita.**
-- Até aqui o `contar.js` não lia cabeçalho nenhum. Passa a ler **um** — o `User-Agent` — e a
-- guardar dele **um de quatro rótulos**. A cadeia em si não se guarda: junta a um IP é quase um
-- identificador, e sozinha ainda chega para distinguir um aparelho invulgar.
--
-- Tabela nova e não colunas no `aparelho`, de propósito: o `IF NOT EXISTS` passa em silêncio
-- por uma tabela que já existe, por isso acrescentar colunas obrigava a um `ALTER TABLE` em
-- duas bases vivas — ver o aviso no topo deste ficheiro. Uma tabela nova cria-se nas duas sem
-- tocar em nada.
--
--   tipo   'ios' | 'android' | 'computador' | 'outro'   — ver `web/src/lib/aparelho.ts`
--
-- O `outro` deixou de se escrever a 31/12/2026: o que não diz em que sistema corre passou a
-- contar como robô, na tabela `robo` abaixo. Medido nesse dia: dos 1 056 `outro` em 66 dias,
-- 1 054 eram o indexador de 28 e 29/12. As linhas antigas ficam como estão.
CREATE TABLE IF NOT EXISTS aparelho_tipo (
  dia  TEXT NOT NULL,
  tipo TEXT NOT NULL,
  n    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (dia, tipo)
);


-- Que robôs abriram páginas, por dia, com o nome que eles próprios anunciam: `bingbot`,
-- `googlebot`, `gptbot`. Pedido pelo dono a 31/12/2026, depois de um indexador ter feito de
-- ~70 aparelhos 995 a 29/12 sem se conseguir saber qual — o `User-Agent` não se guarda e os
-- registos das Pages Functions não ficam.
--
-- **Não é sobre pessoas.** Só entra aqui quem o `nomeDoRobo` (`web/src/lib/aparelho.js`) diz
-- que não é um browser de pessoa; para esses o que se guarda continua a ser o rótulo do
-- `aparelho_tipo`. O nome é cortado a 40 caracteres e limpo, porque vem de fora e entra numa
-- chave primária. Quem escreve é o `_middleware.js`, uma linha por página pedida.
--
-- Tabela nova, pela mesma razão do `aparelho_tipo`: cria-se nas duas bases sem tocar em nada.
CREATE TABLE IF NOT EXISTS robo (
  dia  TEXT NOT NULL,
  nome TEXT NOT NULL,
  n    INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (dia, nome)
);
