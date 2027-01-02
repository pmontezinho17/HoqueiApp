# Backlog — hoqueiAPP (PWA)

> **Revisto a 20/09/2026.** O cliente passou de app Android nativa para PWA. Os itens `A*`
> (Android) foram substituídos por `W*` (web). **Todos os `B*` do backend ficam iguais** — é a
> prova de que a Decisão 1 (a app nunca faz scraping) valeu a pena.

## Como ler este backlog

- **IDs**: `B` = backend/dados, `W` = PWA, `Q` = qualidade, `L` = lançamento, `F` = futuro.
- **Estimativas**: `XS` < 1h · `S` 1–3h · `M` ~meio dia · `L` 1–2 dias · `XL` > 2 dias.
- **Cada item tem um critério de aceitação verificável.** Se não se consegue testar, não está pronto.
- `must` = não faz sentido sem isto · `should` = falta notar-se · `could` = extra.
- No fim de cada fase há algo que funciona e se pode ver. Não avançar com `must` da fase anterior aberto.

---

## Fase 0 — Preparação ✅ feito (a parte Android caiu)

| ID | Item | Prio | Est. | Estado |
|---|---|---|---|---|
| ~~B0.1–B0.3~~ | ~~Android Studio, SDK, emulador, telemóvel físico~~ | — | — | ❌ **Já não é preciso** |
| B0.4 | Estrutura do repositório | must | XS | ✅ `scraper/`, `docs/`, `scripts/`, `data-samples/` |
| B0.5 | Amostras de HTML para os testes | must | M | ✅ 6 amostras, incluindo ficha de seniores (2 partes), de escolares (4 partes, anonimizada) e jogo por disputar |
| B0.6 | Descobrir subdomínios das outras associações | could | S | aberto |
| W0.7 | Node LTS + SvelteKit a correr localmente | must | S | ✅ Node 24, `npm run dev` em `localhost:5173` |
| W0.8 | Conta Cloudflare + projeto Pages ligado ao repo GitHub | must | S | ✅ ligado; `dados.yml` publica sozinho — 2h aos fins-de-semana, 6h nos dias úteis, e sexta às 21h UTC |

> A Fase 0 encolheu de ~1 dia para ~2 horas. É o primeiro dividendo da PWA: não há SDK, emulador,
> keystore nem conta de programador a instalar antes de escrever a primeira linha.

---

## Fase 1 — Backend: scraper + JSON (a maior parte já feita)

**Sem qualquer alteração face ao plano anterior.**

| ID | Item | Prio | Est. | Estado |
|---|---|---|---|---|
| B1.1 | Projeto Python (`uv`, httpx, selectolax, pytest) | must | S | ✅ |
| B1.2 | Cliente HTTP com rate limit, retries, UA identificável | must | S | ✅ 1 req/s, 3 tentativas |
| B1.3 | Encoding por endpoint (UTF-8 vs cp1252) | must | S | ✅ |
| B1.4 | Parser de temporadas | must | S | ✅ lê do `<select>` |
| B1.5 | Parser de competições | must | M | ✅ 37 competições com categoria |
| B1.6 | Parser do calendário | must | L | ✅ 87 jogos com id, data, recinto |
| B1.7 | Parser de equipas | must | S | ✅ 16 equipas com logótipo |
| B1.8 | Parser da classificação (múltiplos grupos) | must | M | ✅ 4 grupos, com invariantes aritméticos testados |
| B1.9 | Parser da ficha de jogo: `#resultado` + `#jugadores` | must | L | ✅ cabeçalho, árbitros, faltas, jogadores e equipa técnica |
| B1.9a | Parser da cronologia `#desarrollo` | must | L | ✅ 11 tipos de evento, 0 por classificar em 9 jogos reais |
| B1.9b | Normalizar o relógio decrescente em minuto absoluto | must | M | ✅ nº e duração das partes lidos da fonte (2×25min, 2×15min, 4×8min confirmados). **O ecrã deixou de o mostrar a 07/11/2026**, a pedido do dono — *"seguir o que a APL já faz nas fichas de jogo"*: os eventos e os marcadores mostram o relógio de cada parte, a descer (`web/src/lib/cronologia.ts`). O `minuto` fica no contrato, para os builds antigos. Medido nesse dia nas 548 fichas: 16 de 13 802 relógios eram maiores do que a parte, quase todos descontos de tempo com minutos redondos, e não se mostram |
| B1.9c | Parser do boletim oficial `#acta` | could | L | ✅ `parsers/boletim.py` + 14 testes. Traz o que a ficha não dá: **resultado parte a parte**, faltas de equipa **por parte** (a ficha só as soma), equipa de arbitragem completa, horas de início e termo, e os capitães. **207 das 216 fichas têm boletim**, em todos os escalões |
| B1.9d | Flag `has_timeline` por jogo | should | XS | ✅ `FichaJogo.tem_cronologia` |
| B1.10 | Modelo normalizado + escrita dos JSON do contrato | must | M | ✅ `publicar` gera competitions, comp/, match/ e meta.json |
| B1.11 | Testes do parser contra amostras | must | M | ✅ 32 testes, sem rede, incluindo cruzamento entre parsers |
| B1.12 | Deteção de mudanças por hash | should | S | aberto |
| C1 | O cão de guarda não vê o jogo de ontem: à meia-noite o dia muda e o jogo preso desaparece-lhe da vista | must | S | aberto — apanhado a 17/10 com um jogo "a decorrer" às 00:45 |
| C2 | Um jogo deixa de se mostrar "a decorrer" quando passou tempo de mais desde o apito inicial | must | S | aberto — a fonte congelou o Tojal–Vilafranquense ao minuto 1 |
| C3 | `paths-ignore` do `dados.yml` ignorar também `worker/**` e `scraper/**` | could | XS | aberto — hoje um PR do Worker gasta uma construção do site por nada |
| C4 | Trava que adia a publicação enquanto houver jogo a decorrer | could | S | aberto — hoje o ciclo ao vivo repõe em ≤30 s, mas há uma janela |
| C5 | Confirmar com jogo a sério que o contador de faltas sobe enquanto se olha | must | XS | aberto — o mecanismo está provado, o comportamento em jogo não |
| C6 | Confirmar em produção que o aviso de actualização aparece | should | XS | aberto — provado em localhost a 17/10, não no ar |
| C7 | Decidir o que fazer aos totais de "entradas" inflacionados de 13 a 15/10 | could | XS | aberto — os `novos` estão limpos; os totais não se separam |
| C8 | Botão para arquivar sugestões sem esperar pelas 07:20 | could | XS | aberto — hoje é `gh workflow run sugestoes.yml` |
| C9 | O site de testes com dados seus, lidos pelo raspador do `dev`, sem depender do `main` — pedido do dono a 30/10 | must | M | 🟡 30/10 no `dev` — os dados do site de testes vivem no R2 e só mudam no botão do `ramo.yml`, com o raspador do `dev`: seis finalidades, cada uma com o custo à APL (ronda ~40, Mérito ~120, tudo do zero ~560). Só no botão e arranque por cópia de produção, uma vez, por escolha do dono. Critério: o dono testa um campo novo dos dados no site de testes sem nada ir ao `main` |
| R1 | Fechar o `workers.dev` do observador com ligação de serviço (fecha a B9.27) | must | S | aberto — ver "Um review externo" |
| R2 | `ruff check` no CI, e corrigir os 5 nomes indefinidos do `comando_despejar` | must | S | 🟡 **17/12** — os 5 nomes corrigidos e o `despejar` com um teste que o corre sobre as amostras (`test_despejar.py`); estava partido desde 30/09, e o `ruff --select F821` passa a 0. Falta o `ruff` no CI |
| R3 | `diaDeLisboa()` partilhado, em vez de `toISOString()` em 7 ficheiros da interface | should | S | ✅ **17/10** — e eu tinha-o despriorizado por "adormecido"; o dono apanhou-o às 00:48 |
| R3.1 | A **hora** de um jogo também é de Lisboa: `instanteDeLisboa()` no "a decorrer", no ritmo de refrescar e no link do Google Calendar | must | XS | **no `dev` desde 31/10, sai com a 1.10** — o #137 passou do `main` para o `dev` para o dono o testar no site de testes ainda em UTC−5. Com ele foi o #143: fora do fuso de Lisboa, a hora local em destaque e a de Portugal por baixo, com `PT`. Apanhado nesse dia: com o telemóvel 5 h atrás de Lisboa, a secção "A decorrer agora" não aparecia com seis jogos marcados ao vivo. O R3 corrigiu o dia e deixou a hora |
| R4 | Página de privacidade: tirar as duas frases que deixaram de ser verdade | must | XS | ✅ **16/10** — e a correcção ficou escrita na própria página, à vista, em vez de apagada |
| R5 | `README.md` a descrever o produto que existe | should | S | aberto |
| R6 | Tirar o DDL do `/sugerir` (a premissa caiu: o token já tem D1) | could | XS | aberto |
| R7 | Emblemas pedidos pela classe `Fonte`, com o limite de 1/s | should | XS | aberto |
| B1.13 | Normalização de nomes de clubes + slug estável | should | M | **fechado 13/10** — medido, não há o que normalizar |
| B1.14 | GitHub Action com cron | must | M | ✅ 2h aos fins-de-semana, 6h nos dias úteis — ver nota de cadência |
| B1.15 | Publicação dos JSON **no mesmo domínio da PWA** (Cloudflare Pages) | must | M | ✅ mesmo domínio da PWA, sem CORS |
| B1.16 | `meta.json` com `generated_at` e estado | must | XS | ✅ |
| B1.17 | Alerta de quebra do parser | should | S | ✅ feito pelo B9.6 — a ronda falha e o GitHub manda email, em vez de publicar menos em silêncio |
| B1.18 | Backfill de temporadas anteriores | could | M | aberto |
| B1.19 | Crawl incremental das fichas de jogo | must | M | ✅ 2ª execução: 0 buscadas, 80 já actuais |
| B1.20 | Agregação por jogador → `scorers/{comp}.json` | should | L | ✅ soma por (equipa, nome); 93 jogadores na Taça Jesus Correia |
| B1.21 | Filtro RGPD: sem estatística individual abaixo de sub-17 | must | S | ✅ `privacidade.py` — 36 de 80 fichas anonimizadas, escalão desconhecido é restrito por omissão |

> **B1.15 mudou de forma com a PWA.** Antes os JSON iam para um sítio qualquer com CORS aberto.
> Agora vão para o **mesmo projeto Cloudflare Pages que serve a PWA**, debaixo de `/v1/`. Sem CORS,
> cache trivial, e o service worker trata dados e código com o mesmo mecanismo.
>
> **Nota de volume (B1.19):** as fichas de jogo são o único sítio onde o crawl cresce — milhares de
> páginas de ~80 KB por temporada. Em regime normal só se buscam as dos jogos acabados de disputar
> (algumas dezenas por fim de semana). O backfill corre uma vez, de noite.

---

## Fase 2 — Primeira PWA a funcionar de ponta a ponta (~1–2 dias)

Objetivo: **um ecrã** com jogos reais, no telemóvel, instalável. É aqui que se aprende SvelteKit.

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| W2.1 | Projeto SvelteKit + `adapter-static` + TypeScript | must | S | ✅ build estático em `web/build` |
| W2.2 | Tipos TS espelhando o contrato de dados | must | S | ✅ `src/lib/tipos.ts` |
| W2.3 | Carregar `comp/{id}.json` num `load` e listar os jogos | must | M | ✅ com seletor de competição |
| W2.4 | Os 3 estados: a carregar / erro / conteúdo | must | M | ✅ barra de progresso + `+error.svelte` com botão de repetir |
| W2.5 | Componente `JogoLinha` (equipas, resultado, data/hora, recinto) | must | M | ✅ vencedor a negrito, por disputar com `–` |
| W2.6 | Agrupamento por jornada, com a jornada atual em foco ao abrir | must | M | ✅ badge "em curso" + scroll automático |
| W2.7 | **Mobile-first**: legível e utilizável a 360px sem scroll horizontal | must | M | ✅ verificado a 375×812, sem scroll horizontal |
| W2.8 | `manifest.webmanifest` + ícones + `vite-plugin-pwa` | must | M | ✅ manifest + ícones 192/512/maskable (provisórios, ver L7.3) |
| W2.9 | Service worker a pré-carregar o shell (offline básico) | must | M | ✅ 19 entradas (122 KiB) + stale-while-revalidate em `/v1/` |
| W2.10 | Publicado em Cloudflare Pages, acessível por URL público | must | S | ✅ https://hoquei.pages.dev |
| W2.11 | Tema claro/escuro seguindo o sistema | should | M | ✅ `prefers-color-scheme`, verificado nos dois temas |

> Ao contrário do plano Android, **no fim da Fase 2 já há um link para partilhar**. Não é preciso
> esperar pela Fase 7 para alguém ver aquilo.

---

## Fase 3 — Núcleo de consulta (~4 dias)

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| W3.1 | Navegação e rotas | must | M | ✅ `/`, `/classificacoes`, `/jogo/[id]` — cada ecrã com URL partilhável |
| W3.2 | Navegação entre secções | must | M | ✅ cabeçalho fixo com Jogos · Classificação e a competição partilhada |
| W3.3 | Seletor de competição | must | L | ✅ no `+layout`, aplica-se às duas secções via `?comp=` |
| W3.4 | Seletor de temporada | should | S | Mudar para 2025/26 mostra dados históricos |
| W3.5 | Ecrã Classificação | must | L | ✅ vários grupos, coluna de equipa fixa, só a tabela rola (destaque do favorito fica para a Fase 4) |
| W3.6 | Ecrã Detalhe de Jogo | must | XL | ✅ cabeçalho + tabs Cronologia e Ficha (Boletim depende de B1.9c) |
| W3.6a | Tab Cronologia | must | L | ✅ timeline com minuto absoluto, ícones, partes, resultado corrente, marcador e assistente |
| W3.6b | Tab Ficha | must | L | ✅ jogadores com G/A/D e equipa técnica |
| W3.6c | Tab Boletim: arbitragem, resultado por parte, prolongamento | could | M | ✅ tab Boletim no detalhe de jogo, só quando há boletim — oferecer uma tab que abre vazia é pior do que não a ter |
| W3.6d | Esconder tabs vazias | should | XS | ✅ sem cronologia ou sem ficha, a tab não aparece |
| W3.7 | Ecrã Equipa: próximos jogos, últimos resultados, posição, plantel | should | L | ✅ feito pelo W8.1 — `/equipa/[cat]/[nome]` com Resumo · Jogos · Classificação · Plantel |
| W3.8 | Ecrã Quadros | must | L | ✅ top 50 com clube, total e média por jogo |
| W3.9 | Quadros de marcadores, assistências e defesas | should | M | ✅ ecrã `/quadros`, com empates no mesmo lugar e média por jogo |
| W3.10 | Explicação em vez de lista vazia | must | XS | ✅ competição sem fichas publicadas explica-o; a tab Defesas só aparece se houver defesas registadas |
| W3.11 | Ecrã Sobre: atribuição da fonte, última atualização, versão | must | S | ✅ `/mais` — fonte, última actualização, contagens e o aviso de não oficial |
| W3.12 | Aviso de dados velhos | should | S | ✅ idade no cabeçalho, destacada acima de 24h |
| W3.13 | Pré-visualização em partilhas (Open Graph por jogo) | could | M | Colar o link de um jogo no WhatsApp mostra as equipas e o resultado |
| W3.6e | Tab Ficha: colunas **Pe** e **LD** | should | S | ✅ a cinzento quando `0/0`, destacadas quando houve remate |
| W3.14 | **Ícone de golo**: bola de hóquei em patins em vez do ⚽ | should | S | ✅ SVG próprio (`Bola.svelte`), com aro claro para não desaparecer no tema escuro |
| ~~W3.15~~ | ~~Seletor em folha inferior~~ | — | — | ❌ **Removido.** A reestruturação tornou-o desnecessário: as competições passaram a ser um destino de navegação, não um controlo de cabeçalho |

> W3.13 não existia no plano Android e é das coisas mais valiosas da web aqui: o link de um jogo
> partilhado num grupo de WhatsApp mostra logo o resultado, mesmo a quem não abrir.

---

## Fase 4 — Favoritos e calendário (~3 dias)

Local-first: funciona sem conta e sem rede depois da primeira visita.

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| W4.1 | Escolher equipas favoritas | must | M | ✅ folha de pesquisa sobre o índice de 216 pares equipa+escalão |
| W4.2 | Persistência em `localStorage` | must | S | ✅ com try/catch — armazenamento bloqueado não parte a app |
| W4.3 | Favoritos por clube + escalão | must | M | ✅ "Parede FC A" sub-13 não traz os seniores |
| W4.4 | Seguir várias equipas | must | M | ✅ |
| W4.5 | Ecrã "O Meu Clube" | must | L | ✅ próximo jogo, último resultado e posição em cada prova do escalão; é o `start_url` da app instalada |
| W4.6 | Gerir favoritos | must | S | ✅ seguir/deixar de seguir no próprio ecrã |
| ~~W4.7~~ | ~~Ecrã Calendário próprio~~ | — | — | ❌ **Substituído pelo W7.5**, que vive em O Meu Clube e é melhor: casa/fora codificado na célula |
| W4.8 | Calendário de qualquer clube, a partir do ecrã Equipa | must | M | ✅ feito pelo W8.6 — o calendário vive dentro da equipa, e chega-se a qualquer uma |
| W4.9 | Distinguir casa/fora visualmente | should | S | ✅ no calendário: fundo escuro e um `F` nos jogos fora |
| W4.10 | Partilhar jogo ou resultado (Web Share API) | should | S | Abre o menu de partilha nativo do telemóvel |
| W4.15 | Vista Agenda, transversal às competições | should | L | ✅ `/agenda` com Próximos e Resultados, agrupado por dia, filtro "só as minhas equipas" ligado por omissão |
| B4.16 | `agenda.json`: índice transversal de jogos para a vista Agenda | should | M | ✅ 791 jogos, 13,7 KB comprimido, num só pedido |
| B4.11 | **Feed ICS por equipa**: `/v1/{tenant}/{season}/team/{id}.ics` | must | M | ✅ `scraper/src/hoquei/ics.py` + 21 testes, 214 feeds e 1582 eventos. **UID e DTSTAMP deterministas** — sem isso o calendário duplicava eventos em vez de os corrigir, e a app republicava a cada corrida do cron. ⚠️ **Na prática a subscrição não chegou a funcionar**: 24h depois, zero eventos no Google Calendar do dono do projecto. O feed está irrepreensível (200, `text/calendar`, sem bloqueio no robots, verificado com o user-agent do importador), por isso o problema é do lado da Google. O caminho fiável é o de um toque por jogo, que já é a acção principal |
| W4.12 | Botão "Adicionar ao meu calendário" com o URL do feed + instruções | must | M | ✅ **validado em Android real a 03/10** — toque num jogo abre o Google Calendar preenchido e o Maps abre no sítio certo. Chegou lá à terceira: `webcal:` não existe no Android, o `.ics` ficava nas Transferências, e a subscrição só dá sinal horas depois. **A 31/10/2026 o botão "Subscrever no Google Calendar" saiu do Android**: o dono confirmou no telemóvel que não funciona — abre a aplicação, e a aplicação não subscreve por endereço. Fica no computador; no Android ficam os jogos um a um, o ficheiro e os passos à mão |
| W4.13 | Descarregar um jogo isolado como `.ics` | should | S | Ficheiro abre no calendário com data, hora e recinto |
| B4.15 | **Moradas dos recintos** (`scraper/src/hoquei/dados/recintos.json`) | must | M | ✅ **28 de 29 preenchidas pelo dono do projecto a 03/10**, a cobrir 787 de 791 jogos. Falta o `PAV. MUN. ANTONIO DOS ANJOS` (4 jogos) |
| W4.16 | **Um jogo de cada vez, com link de evento do Google** | must | M | ✅ **validado em Android real a 03/10**. Links `render?action=TEMPLATE`, um por jogo |
| B4.17 | **Feed só de hoje em diante** | must | XS | ✅ 1582 → 1204 eventos. Um calendário pessoal diz onde é preciso estar; o histórico vive na app |
| — | ~~Emblema do clube no título do evento~~ | — | — | ❌ **impossível**: o iCalendar não tem campo para imagem e nem o Google nem a Apple mostram imagens num evento. O 🏑 é o mais próximo que existe |
| W4.17 | Emblemas dos clubes | could | M | ✅ em jogos, agenda, classificação e O Meu Clube |
| B4.18 | Emblemas servidos da nossa origem, encolhidos e normalizados | should | S | ✅ 31 WebP de 64px, 2,3 KB em média (eram 22,8 KB PNG) — 89,8% menos |
| W4.19 | Recuo de iniciais | should | S | ✅ círculo com cor estável derivada do nome; também cobre um emblema que falhe a carregar |
| ~~A4.14~~ | ~~Escrever todos os jogos no calendário local da app~~ | — | — | ❌ **Impossível na web.** Substituído por B4.11 + W4.12 |

---

## Fase 5 — Notificações e conta (~4–5 dias)

> **É aqui que a arquitetura muda.** Até ao fim da Fase 4 é tudo estático: nada com estado, custo
> zero. As notificações obrigam a guardar subscrições de browsers, e isso traz base de dados, RGPD
> e manutenção permanente.
>
> ⚠️ **Correção ao plano anterior.** Com FCM nativo bastavam tópicos e não era preciso servidor.
> **O Web Push não tem tópicos** — cada browser dá um endpoint de subscrição que temos de guardar e
> a quem temos de enviar individualmente. Na web, notificar exige mesmo um componente com estado.

### Deteção de alterações (backend, sem mudanças)

> **Dependência, identificada a 02/10:** isto assume um `events.json` que ninguém construiu, e
> que não se pode construir sem guardar o estado da ronda anterior. Ver **Fase 9** — o B9.7 é
> esta deteção, e depende do B9.4.


| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| B5.1 | Diff entre execuções: jogo novo, resultado final, data/hora/recinto alterados, adiamento | must | L | Adiar um jogo na amostra produz `match_rescheduled` com antes e depois |
| B5.2 | Histórico de eventos com `event_id` idempotente | must | M | Reexecutar 3× produz o mesmo `event_id` |
| B5.3 | Não notificar em avalanche no 1º arranque nem em backfill | must | S | Backfill de uma época não dispara nada |

### Web Push

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| W5.4 | Subscrição Web Push (VAPID) no service worker + pedido de permissão em bom momento | must | L | Notificação de teste chega ao Android |
| B5.5 | Armazenamento das subscrições (Cloudflare D1 ou KV) com equipas seguidas | must | L | Remover favorito deixa de receber |
| B5.6 | Envio a partir do job do scraper, com limpeza de subscrições expiradas (410/404) | must | L | Evento novo → notificação em < 2 min; endpoints mortos são apagados |
| B5.7 | Notificação de resultado final de equipa seguida | must | S | Chega uma vez, com o resultado certo |
| B5.8 | Notificação de alteração de jogo (data, hora, recinto, adiamento) | must | M | "Jogo adiado: nova data 12/10 às 18h00" |
| W5.9 | Ecrã "Alterações recentes" com antes → depois | must | M | Duas alterações aparecem as duas |
| W5.10 | Marcar alteração como vista | should | S | Sai da lista de não vistas |
| W5.11 | Explicar na UI que o calendário subscrito já se corrigiu sozinho | must | XS | Texto claro junto da alteração |
| W5.12 | Definições de notificações por tipo | must | S | Desligar impede a receção |
| W5.13 | **Ecrã de instalação para iOS**: explicar Partilhar → Adicionar ao ecrã principal | must | M | Num iPhone, quem tenta ativar notificações vê as instruções |
| W5.14 | Detetar iOS não instalado e não oferecer push (evita erro sem explicação) | must | S | Safari sem instalar não mostra o botão, mostra o motivo |
| B5.15 | Notificação "o teu jogo começa em 1h" | should | M | Chega no timing certo e não para jogos terminados |

### Conta Google (opcional, nunca obrigatória)

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| W5.16 | Login com Google (Google Identity Services) | should | M | ❌ **retirado a 03/10.** Dava uma coisa só — favoritos noutro dispositivo — e custava o primeiro estado e o primeiro dado pessoal do projecto. Ver Decisão 3 |
| W5.17 | **Nunca bloquear nada atrás do login** | must | S | ✅ por construção: sem login, nada pode estar atrás dele |
| B5.18 | Sincronizar favoritos na conta | should | L | ❌ retirado com o W5.16. Substituído pelo W5.26, que resolve o mesmo sem conta |
| W5.19 | Conflito entre favoritos locais e da conta no 1º login → união | should | M | ❌ sem login não há conflito a resolver |
| L5.20 | Eliminação de conta e dados dentro da app | must | M | ❌ sem conta não há conta para eliminar. As subscrições de push apagam-se ao desligar as notificações |
| L5.21 | Política de privacidade a cobrir conta e subscrições push | must | M | 🟡 a política existe (L7.4) e já diz que as notificações ainda não existem. Actualizar **antes** de elas funcionarem, com o endpoint de subscrição |
| ~~W5.28~~ | ~~Levar os favoritos num link~~ | — | — | ❌ **retirado a 04/10**, e o número foi corrigido: eu reutilizei o W5.26, que já existia. O dono do projecto não lhe vê sentido, e é ele que conhece os utilizadores. O problema de perder favoritos ao mudar de telefone fica sem solução e sem item |

---

## Fase 6 — Qualidade e desempenho (~2–3 dias)

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| Q6.1 | Offline a sério: cache dos dados das equipas seguidas | should | L | Modo avião mostra os jogos do meu clube |
| Q6.2 | Estratégia de cache explícita (stale-while-revalidate nos dados) | must | M | Abre instantâneo e atualiza em segundo plano |
| Q6.3 | Aviso de "nova versão disponível" quando o service worker atualiza | must | S | ✅ `AvisoVersao.svelte`. **E era pior do que o item dizia:** o `registerType: 'prompt'` estava configurado sem ninguém para mostrar o aviso, e no SvelteKit o `registerSW.js` não é injectado sozinho — **o service worker nunca era registado em produção**. Sem offline, sem cache, e o browser não reconhecia a app como instalável |
| Q6.4 | Lighthouse ≥ 90 em Performance, Acessibilidade, Best Practices e PWA | should | M | Relatório no CI |
| Q6.5 | Orçamento de bundle (< 150 KB JS comprimido na 1ª carga) | should | M | Build falha se exceder |
| Q6.6 | Acessibilidade: contraste, focus visível, alvos ≥ 44px, leitor de ecrã | should | M | ✅ `<html lang="pt-PT">` (era `en` — o leitor de ecrã lia tudo com voz inglesa), `<h1>` nas 3 páginas que não tinham, link "saltar para o conteúdo", anel de foco visível (havia um `outline: none` a tirá-lo), alvos de toque a 44px em 9 sítios, e `prefers-reduced-motion`. Contraste e nomes acessíveis já estavam limpos: 0 problemas em 45 textos |
| Q6.7 | Testes unitários do mapeamento de dados e dos componentes (Vitest) | should | M | 🟡 metade: `vitest` instalado e a correr no CI com 15 testes de lógica pura (`formato`, `provas`). Faltam os testes de componente |
| Q6.8 | Teste end-to-end do percurso principal (Playwright) | could | M | Passa no CI |
| Q6.9 | Relatório de erros no cliente (Sentry ou equivalente) | should | S | Erro forçado aparece |
| Q6.10 | CI: build + testes em cada push | should | M | ✅ `.github/workflows/ci.yml` (Lighthouse por fazer) |
| Q6.11 | Testado em Safari iOS e Chrome Android reais, não só no emulador | must | M | 🟡 **primeiro iPhone a 03/10**, e encontrou logo um bug que nenhuma emulação mostrava (Q9.26). Falta instalar no ecrã principal e testar sem rede |

---

## Fase 7 — Lançamento (~1 dia)

Muito mais leve do que o plano Android: sem loja, sem revisão, sem conta de programador.

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| L7.1 | Contactar a APL | must | S | ✅ **enviado a 01/10/2026** para `info@aplisboa.pt`. **Fechado a 07/10/2026 por instrução do dono: o assunto não volta a ser levantado por um agente.** A relação com a associação é dele e a decisão de publicar já foi tomada — nada no backlog depende de uma resposta. Se ele quiser retomar, retoma |
| L7.2 | Domínio próprio apontado ao Cloudflare Pages | should | S | Abre em `hoquei.<algo>` com HTTPS |
| L7.3 | Ícones, nome e cor do tema no manifest | must | M | ✅ manifest com nome, cor e três ícones — **e agora ligado**: até 02/10 não havia `<link rel="manifest">` no HTML, logo a app não era instalável apesar de o manifest existir |
| L7.4 | Política de privacidade publicada | must | M | ✅ `/privacidade`, ligada do rodapé de todas as páginas e do /mais. **Escrita a partir de uma auditoria ao código**, não de memória: uma chave em `localStorage`, zero cookies, zero rastreio, zero tipos de letra externos. Diz o que a Cloudflare vê, o que acontece quando se toca nos botões que saem da app, e assume que "já é público" não é o mesmo que "pode ser republicado" — com remoção de um nome sem justificação nem discussão |
| L7.5 | Atribuição visível da fonte em todas as páginas | must | XS | ✅ rodapé em todas as páginas, com ligação à APL e o aviso de não oficial |
| L7.6 | Teste com 5–10 pessoas reais (pais, treinadores, adeptos) | must | M | Feedback recolhido e triado |
| L7.7 | Partilhar o link nos grupos dos clubes | must | XS | Primeiros utilizadores a usar |
| L7.8 | Email de suporte numa conta própria | should | S | ✅ **feito a 05/10/2026** — `info.ok4sticks@gmail.com`. Estava em três sítios no código; passou a uma constante só, em `web/src/lib/contacto.ts` |

### L7.8 — porque é que uma troca de endereço precisou de um ficheiro novo

O endereço estava em **três** sítios, e só um era uma constante partilhada: o
`feedback.ts`, mais duas cópias escritas à mão — uma delas usada em dois `mailto:`
diferentes na página de privacidade. Três cópias de um endereço é o desenho que garante que
uma fica atrás numa troca, por isso foram todas para uma constante antes de o valor mudar.

Não ficou no `feedback.ts` porque esse ficheiro é temporário por desenho: o botão de opinião
sai quando a fase de testes acabar, e está escrito lá em cima que o ficheiro vai com ele. O
endereço a que a política de privacidade promete responder não pode viver dentro de uma
coisa marcada para apagar. Fica em `contacto.ts`, sozinho.

**Onde está agora:** `web/src/lib/contacto.ts` — e é o único sítio. O `Feedback.svelte`, o
`/privacidade` (dois `mailto:`) e o `/mais` importam-no de lá.

**Eu tinha escrito aqui que o endereço antigo precisava de reencaminhamento** por causa das
versões da app em cache nos telemóveis. O Pedro contestou e tinha razão: o antigo é o Gmail
pessoal dele, não vai a lado nenhum, e continua a receber sozinho. Aquele cuidado aplica-se
a *desactivar* um endereço, não a mudar o que a app mostra — e eu escrevi-o sem distinguir
os dois casos.

**O que fica a valer:** o email que saiu à APL a 01/10 ia assinado com o endereço pessoal, e
é para lá que eles respondem se responderem. O rascunho em [06](06-email-apl.md) já traz o
novo, para uma eventual insistência.

> ~~Conta Play Console, keystore, ficha de loja, releases faseadas~~ — **tudo isto desapareceu.**
> A Fase 7 passou de ~2 dias para ~1, e sem custo monetário.

---

## Fase 8 — Futuro

| ID | Item | Nota |
|---|---|---|
| F8.1 | Live scores (refresh ~1 min) | ✅ **validado a 02/10** — a fonte actualiza durante o jogo, latência < 3 min (a nossa resolução). Ver [08](08-sonda-resultado.md) |
| F8.2 | Perfil de jogador: golos por jornada, evolução | Só sub-17 para cima |
| F8.3 | Histórico e head-to-head entre clubes | O histórico dos JSON em git já dá a base |
| F8.4 | Suporte às restantes associações regionais e outras modalidades (`id_modal`) | O parser já é multi-tenant |
| F8.5 | **Play Store via TWA** | Invólucro fino sobre a PWA. Dias, não semanas |
| F8.6 | **App Store via Capacitor** | A Apple rejeita invólucros vazios — precisa de integração nativa a sério |
| F8.7 | App nativa a sério (Kotlin / Swift) | Só se forem precisos widgets, background ou push sem fricção no iOS |
| F8.8 | Competições internacionais (World Skate) | Fonte diferente, nova investigação |

---

## Rastreabilidade — funcionalidades pedidas → backlog

| Funcionalidade pedida | Onde está | Fase |
|---|---|---|
| Entrar com conta Google | ❌ **retirado a 03/10** — a pedido de quem o pediu, e com razão: a informação é pública e o login só dava sincronizar favoritos. Substituído pelo W5.26 | — |
| Escolher equipas favoritas | W4.1, W4.3 (clube **e** escalão), W4.4, W4.6 | 4 |
| Quadro com golos gerais | B1.19–B1.21, W3.8–W3.10 | 1 + 3 |
| Informação das fichas de jogo | B1.9–B1.9d, W3.6–W3.6d | 1 + 3 |
| Calendário de cada clube e do meu clube | W4.7, W4.8, W4.5 | 4 |
| Notificações de alterações, com confirmação | B5.1–B5.3, B5.8, W5.9–W5.11 — **muda de forma**, ver Decisão 4 | 5 |
| Adicionar ao calendário jogos de um clube/escalão | ✅ **feito a 02/10** — B4.11 + W4.12 (feed ICS) | 4 |
| Catálogo de componentes para entregar a um designer | 🟡 **terceira entrega a 12/11/2026**, posta em dia com produção (1.11): 51 componentes com identificador, 68 estados, 136 recortes. Por componente desde 19/10, depois de o designer recusar a primeira volta. `scripts/catalogo/` gera tudo a partir do código. O que falta é o trabalho dele voltar. [issue #4](https://github.com/pmontezinho17/ok4sticks-sugestoes/issues/4) | — |

---

## Séries de um campeonato regional — vista agregada (W5.22)

Pedido a 30/09/2026, com um pedido explícito de avaliação crítica. Aqui vai.

### O problema não é de vista, é de modelo de dados

A fonte **não tem o conceito** de "o campeonato regional de sub-17". Tem seis competições
irmãs — `CAMP. REG. SUB-17 - 1ª FASE - SERIE A` até `- SERIE F` — sem nenhum campo que as
ligue. O único sinal de que pertencem ao mesmo campeonato é o **prefixo do nome**.

Logo, agrupar exige inferir a partir do nome. E aqui aplico a lição do bug dos dois layouts:
**inventariar os padrões antes de escrever o regex**, não adivinhar pelo primeiro que aparece.
Os que já vi na APL e na FPP: `- SERIE X`, `- NIVEL I/II` (escolares), `- ZONA NORTE/SUL`
(nacional) e `- 1ª FASE` / `- FASE FINAL`. Um nome que não encaixe fica **sem grupo**, nunca
agrupado por palpite.

### Onde eu discordo do desenho proposto

**Agregar classificações numa tabela única é impossível, e acho que já o sabes** — disseste
"ver todas as tabelas das respetivas séries", que é a leitura correcta. Fica registado porque é
o ponto onde isto se estraga facilmente: as equipas de séries diferentes **não jogam entre si**,
e podem ter feito números diferentes de jogos. Somá-las numa tabela produziria uma ordenação
sem significado. "Ver todas" em classificação = **todas as tabelas empilhadas**, nunca fundidas.

**Agregar os quadros de marcadores é possível mas enganador.** Um melhor marcador da SERIE F
com 12 golos não é comparável a um da SERIE A com 10: adversários diferentes, níveis
possivelmente muito diferentes. O quadro agregado parece autoritativo e não é. Se se fizer:
mostrar a série ao lado de cada jogador, e chamar-lhe "todas as séries" e não "campeonato".

**O switch é o controlo errado se o padrão vier errado.** Proponho o inverso do que sugeriste:
o **agrupado como vista primária**, porque é esse o modelo mental de quem usa ("o regional de
sub-17"), com as séries como secções. E para quem quer só a sua série, o atalho não é um switch
— são os **favoritos**: quem segue uma equipa quer a série dela, e isso já se sabe.

### O argumento mais forte a favor, que não está no pedido

Agrupar séries **encolhe o seletor de competições de 37 para cerca de 15**. Ou seja, isto não é
só uma vista nova: é a correcção de raiz do problema que o W3.15 tapou com um seletor melhor.
Por isso subo-lhe a prioridade acima de outras coisas da Fase 5.

### Complexidade real

Achas que talvez seja complexo; acho que é **moderado** e o risco está todo no inventário dos
padrões de nome, não no código. O agrupamento é um regex mais um campo novo no JSON; a UI são
secções. Estimo `M` no backend e `L` na app.

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| B5.22 | Inventário dos padrões de série | must | S | ✅ na APL só existe `- SERIE X` (25 de 37); `NIVEL I/II` **não** é série, é nome base — verificado e documentado em `grupos.py` |
| B5.23 | `grupo_id`, `grupo_nome` e `serie` no JSON | should | M | ✅ 37 competições → 20 grupos; 638 de 791 jogos com série |
| W5.24 | `/competicoes` lista grupos | should | M | ✅ 20 entradas em vez de 37, agrupadas por escalão |
| W5.25 | Classificação com séries empilhadas | should | L | ✅ as 6 séries de sub-17 numa vista, nunca fundidas |
| W5.26 | Marcadores agregados com a série indicada | should | M | ✅ com aviso de que as séries não se enfrentam |
| W5.27 | Calendário do grupo | could | M | ✅ por série e por jornada, com a jornada em curso marcada |

## Página de equipa (01/10/2026)

Observação do dono: na Sofascore os favoritos são um **lançador**, não um painel — escolhe-se
uma equipa e vê-se a página dela. Nós empilhávamos resumos de todas as equipas no mesmo ecrã.

A observação apontava para uma lacuna real: **nunca tínhamos construído a página de equipa**,
pedida há duas sessões. O `/clube` era um resumo fino, não uma página.

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| W8.1 | **Página de equipa** `/equipa/[escalao]/[clube]` com Resumo · Jogos · Classificação · Plantel | must | L | ✅ feita |
| W8.2 | `/clube` passa a **lançador**: cartão por equipa seguida com o próximo jogo, que liga à página | must | M | ✅ escala com várias equipas, ao contrário do painel empilhado |
| W8.3 | Nomes de equipa **clicáveis** na classificação da competição | should | S | ✅ |
| W8.4 | Nomes de equipa clicáveis também na agenda, no calendário e no detalhe de jogo | should | M | 🟡 **feito no detalhe de jogo; impossível nos outros dois**. Na agenda e no calendário a linha inteira já é um link para o jogo, e um `<a>` dentro de outro `<a>` é HTML inválido — além de tornar o toque ambíguo num telemóvel. A hierarquia fica: linha → jogo → equipa |
| W8.5 | Agrupar o plantel por posição (GR/JC) | could | M | ❌ **impossível, verificado a 03/10** — a posição (GR/JC) **não existe no boletim**: zero ocorrências de GR, JC ou "guarda-redes" no bloco. A coluna `5I` é o cinco inicial (`X` titular, `J` suplente), que já temos. O backlog assumia que o B1.9c desbloqueava isto; não desbloqueia, porque a fonte não publica a posição em lado nenhum |
| W8.6 | **Calendário dentro da equipa**, não no lançador | must | M | ✅ `Lista · Calendário` na aba Jogos da equipa. Agregado, dois jogos no mesmo dia ficavam escondidos atrás de um `+1` que não se podia abrir |
| W8.7 | Data nas listas corridas de jogos | should | S | ✅ uma lista de 15 jogos só com horas não diz de que dia é cada um |
| B8.8 | **Parsear as colunas de cartões** da ficha (amarelo, azul, vermelho) | should | S | ✅ colunas 9–11, identificadas na fonte só pelos ícones `tamarilla`/`tazul`/`troja`; teste cruza o total com os eventos da cronologia |
| W8.9 | Plantel como **tabela com cabeçalho**, com cartões e sem o número da camisola | should | S | ✅ o número saía de uma ficha qualquer e os atletas mudam de camisola entre jogos |

## Capturas da Sofascore nativa → itens (01/10/2026)

Ver [05-sofascore-ecras.md](05-sofascore-ecras.md) para a leitura ecrã a ecrã. Ordenados por
retorno: os três primeiros não precisam de backend nenhum.

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| W7.1 | Cronologia a dois lados | should | M | ✅ casa à esquerda, visitante à direita, golo com faixa destacada e pastilha de resultado ao centro |
| W7.2 | Marcadores no cabeçalho | should | S | ✅ com minuto, por equipa, mais emblemas no placar |
| W7.3 | Migalhas clicáveis | should | S | ✅ escalão › prova › série › jornada, com ligação à competição |
| W7.4 | Forma recente | should | M | ✅ 5 últimos com emblema do adversário, data e resultado em pastilha verde/vermelha/cinzenta |
| W7.5 | Calendário mensal | should | L | ✅ emblema e hora na célula, casa/fora por cor **e marca `F`** — a cor sozinha inverte-se entre temas e exclui quem não a distingue |
| W7.6 | Classificação: chips `Tudo · Em casa · Fora` | should | M | Os mesmos dados recalculados a partir do calendário |
| W7.7 | Classificação: reduzir de 5 para **3 colunas** (J, DG, P) | could | XS | ❌ **anulado a 02/10** — o pedido foi o contrário: mais colunas, não menos (GM, GS, A, e a vista Completa com V/E/D e rácio). Ver W6.2 |
| W8.10 | Cartões no detalhe de jogo (tab Ficha) | could | XS | ✅ mais nome e número fixos ao rolar — com dez colunas, perdia-se de vista de quem era a linha |
| W8.11 | **Classificação da equipa: tabela completa + selector de competição sem "todas"** | must | M | ✅ mostrava só a linha da própria equipa. Tabelas de séries diferentes não se fundem — equipas que nunca se defrontaram não se comparam — por isso o selector obriga a escolher uma |
| W8.12 | **Selector de competição na lista de jogos, com "todas as competições"** | should | S | ✅ ao contrário da classificação, jogos de provas diferentes somam-se bem numa lista cronológica. O **calendário fica sem filtro**: o mês é do clube, não da prova |
| W8.13 | Copiar `grupo_id/grupo_nome/serie` do índice para as provas da página de equipa | should | XS | ✅ `comp/{id}.json` traz estes campos a `null`; sem isto os rótulos mostravam `- SERIE C` em cru e o link ia à série solta em vez do grupo |
| W8.14 | **A prova a decorrer é o defeito** da classificação e do plantel | must | S | ✅ `$lib/provas.ts` + 7 testes. A primeira da lista costuma ser um torneio de abertura já fechado. O plantel tem defeito próprio — a prova mais actual **com fichas** — senão abria vazio num campeonato ainda sem jogos |
| W8.15 | Colunas GM, GS e A na classificação da equipa | should | S | ✅ oito colunas não cabem em 375px: rola na horizontal com o lugar e o nome fixos. **As assistências não são oficiais** — somadas das fichas, e `–` quando a equipa não tem fichas, para a ausência não se ler como zero |
| W8.16 | **Selector de competição no plantel**, com "todas" | must | M | ✅ 103 atletas da APL jogaram por duas equipas do mesmo clube e escalão (ex.: AD OEIRAS A no torneio, B no campeonato). Somar as provas dava um plantel que nunca existiu |
| W8.17 | Nomes de atletas em caixa de título, por ordem alfabética | should | S | ✅ `nomeProprio()` + 8 testes, aplicado nos cinco ecrãs onde há nomes. A fonte publica tudo em maiúsculas; partículas em minúscula (`Vasco de Sousa`), maiúscula depois de hífen e apóstrofo (`D'Ávila`) |
| Q4.6 | **vitest no lado web** | should | S | ✅ 15 testes. O scraper tinha pytest desde o início e a web não tinha nada; estas duas funções são lógica pura com casos de fronteira a sério |
| W7.8 | Visão geral da equipa | should | M | ✅ jogos, GM, GS, assistências e recinto onde joga em casa |
| W7.9 | Plantel na página de equipa | should | M | ✅ ordenado por golos, com nº, G/A/D e jogos. Agrupar por posição fica pendente — a posição só vem do boletim (B1.9c) |
| W7.10 | Quadros: **top-3 por categoria com "Ver tudo"** em vez de lista corrida de 50 | could | S | Dá a provar sem obrigar a percorrer |
| W7.11 | **Barra de progresso da época** no cabeçalho da competição | could | XS | Primeira e última data de jogo da prova |
| W7.12 | Cartão **"＋ Adicionar"** em vez de botão de texto, nas listas de favoritos | could | XS | Afordância mais clara |
| W7.13 | Seguir uma **competição** (já era o W6.4) e, mais tarde, um **atleta** | could | M | Quatro tipos de favorito, como a referência |

**Não fazemos, e fica dito porquê:** odds de apostas, pontuação proprietária por jogador, xG,
match momentum, insights de IA, chat, valor de mercado, contagem de seguidores e **fotos de
jogadores** — ver a tabela no fim de [05-sofascore-ecras.md](05-sofascore-ecras.md).

**⚠️ Uma coisa que parece copiável e não é:** as **zonas de classificação nomeadas** ("Liga dos
Campeões", "Descida") com parêntesis coloridos. A fonte da APL não diz quem sobe, desce ou se
apura. Pintar um parêntesis verde ao lado dos dois primeiros seria afirmar o que não sabemos.
Liga-se ao W6.9: marcador de cor só com legenda, e legenda só quando se sabe o que diz.

## Achados do benchmarking a converter em itens (30/09/2026)

Ver [04-benchmarking.md](04-benchmarking.md). Os três primeiros vêm das apps nativas e não
apareciam no site móvel.

| ID | Item | Prio | Est. | Critério de aceitação |
|---|---|---|---|---|
| W6.1 | Fita de datas deslizável | should | M | ✅ janela de −10 a +35 dias, centrada no dia escolhido |
| W6.2 | Classificação sem scroll horizontal | should | M | ✅ **fechado a 02/10** com `Simples · Completa`. Simples = #, equipa, J, GM, GS, DG, A, P (cabe a 375px); Completa acrescenta V/E/D e o rácio, e rola com o lugar e o nome fixos |
| W6.2b | `TabelaClassificacao.svelte` — uma tabela só para as duas páginas | should | S | ✅ a de equipa e a de competição tinham-se separado e já divergiam em colunas, em links e no encosto |
| W6.2c | **Regressão corrigida**: nomes de equipa outra vez clicáveis na classificação da competição | must | XS | ✅ o W8.3 estava marcado feito mas perdeu-se num refactor — o `caminhoEquipa` ficou importado e por usar, sem erro nenhum |
| W6.2d | **Defeito corrigido**: coluna fixa do nome assentava por cima da dos jogos | must | XS | ✅ eram duas medidas independentes (`1.4rem` de largura, `1.7rem` de encosto) e a coluna media 17px: 11px de sobreposição. Agora saem da mesma variável |
| W6.3 | Secções colapsáveis com contador | should | M | ✅ sábado 3/10 com 41 jogos abre em 6 secções fechadas, tudo num ecrã |
| W6.4 | Seguir uma **competição** inteira, com notificações próprias | could | M | Seguir o regional de sub-15 traz todos os jogos do escalão |
| W6.5 | Seguir um **jogo** individual | could | S | Estrela em cada linha de jogo |
| W6.6 | Selector de temporada no cabeçalho da competição | could | S | Passar para 2025/26 na própria página |
| W6.7 | Destino Mais | should | M | ✅ `/mais` com dados, fonte, aviso de não-oficial e contacto para remoção de nome |
| W6.8 | Interruptor `Todas as séries · Só a minha` | should | M | ✅ aparece quando se segue uma equipa do grupo; nunca funde tabelas |
| W6.9 | **Legenda** das cores e marcadores da classificação | should | XS | ✅ legenda das colunas em `<details>`, nas duas páginas de classificação. O `title` de um `<abbr>` **não serve de nada num telemóvel**: só aparece ao passar o rato, e num telefone não há rato. Dez abreviaturas com a explicação escondida atrás de um gesto que não existe. **Reportado pelo utilizador**: "tem colunas que eu não entendo" |
| W6.10 | Declaração de frescura mais explícita que o indicador actual de idade | could | XS | "Actualizado após cada jogo; dados de 1 out, 00:00" em vez de só "há 3 dias" |
| W6.11 | Linha de jogo plana | should | S | ✅ separador de 1px, sem raio nem margem |
| W6.12 | Competição no cabeçalho da secção | should | M | ✅ deixou de ser repetida em cada linha |
| W6.13 | Tipo a ~12px, hierarquia por peso e cor | should | M | ✅ |
| W6.14 | Cromado reduzido | should | M | ✅ cabeçalho compacto, seletor de competição removido (passou a navegação) |
| W6.15 | Sub-cabeçalho de série | should | M | ✅ `Série D` dentro da secção da competição, na lista de jogos |
| W6.16 | Cabeçalho de secção discreto | could | XS | ✅ |

## Nota sobre os logótipos dos clubes (W4.17)

Registada a 30/09/2026. A ideia é boa e os dados já lá estão — o `logo` de cada equipa vem
no JSON desde o início. Mas há três coisas a resolver antes, e a última não é técnica.

**Onde carregá-los de.** Apontar diretamente para `aplisboa.assyssoftware.es` põe o servidor
da associação a servir tráfego de imagens por cada visita da app, o que é exactamente o que a
Decisão 1 evita para os dados. Copiá-los para o nosso lado resolve isso, mas passa a ser
redistribuição.

**Consistência.** O calendário devolve URLs absolutos e a classificação relativos — B4.18.

**Propriedade.** Os emblemas são marcas dos clubes, não da federação. O site da APL mostrá-los
é uma coisa; uma app de terceiros usá-los é outra. Isto não impede nada, mas emparelha com o
**L7.1**: se o email à APL/FPP for feito, pergunta-se as duas coisas de uma vez. Enquanto não
houver resposta, o recuo de iniciais (W4.19) dá 90% do efeito visual com 0% do risco — e é
preciso de qualquer forma, porque nem todas as equipas têm emblema na fonte.

## Nota de desenho — a navegação está organizada no eixo errado

Registado a 30/09/2026, a propósito do seletor de competição ser difícil de usar.

Hoje a app pede **primeiro a competição** e só depois mostra jogos. Mas as três coisas que
alguém vem cá fazer não começam por aí:

| O que a pessoa quer | Por onde ela começa |
|---|---|
| "Como é que o meu clube correu?" | pelo **clube** |
| "O que há este fim-de-semana?" | pela **data** |
| "Em que lugar está o meu clube?" | pelo **clube**, e a competição é consequência |

Nos três casos a competição é o *resultado* da escolha, não o ponto de partida. Um `<select>`
com 37 entradas é mau, mas trocá-lo por um melhor seletor resolve o sintoma e não a causa.

**Ordem recomendada:**

1. **W3.15** — folha inferior com escalões e pesquisa. Barato, resolve a dor imediata.
2. **W4.1–W4.5 (favoritos)** — o verdadeiro remédio. Quem segue "Paço de Arcos sub-15" abre a
   app já lá e quase nunca volta a abrir o seletor.
3. **W4.15 — "Este fim-de-semana"** — a vista que a fonte não tem e que provavelmente se torna
   o ecrã inicial de facto: todos os jogos das próximas 72h, de todas as competições. Para um
   pai ou um adepto, é isto que responde à pergunta real.

Depois disto o seletor de competição passa a ser o caminho de *exploração*, usado raramente,
e não a porta de entrada obrigatória.

## Fase 9 — Base de dados com histórico (proposta de 02/10/2026)

> **Pedido:** *"ao invés de estar sempre a ler informação no formato JSON diretamente do site
> da APL, montarmos um processo de ingestão de dados, tratamento com limpeza, e storage numa
> BD, para que a nossa aplicação ficar mais robusta."*

### Primeiro, uma correção de premissa

**A app já não lê nada do site da APL.** É a Decisão 1 da arquitetura, de 18/09, e a cadeia
actual é esta:

```
aplisboa.assyssoftware.es (HTML)
   │   1 pedido por ronda, GitHub Action a cada 2h — nunca o telemóvel do utilizador
   ▼
scraper/ (Python)        ← a ingestão e a limpeza que o pedido descreve: já existem,
   │                       com 61 testes contra HTML gravado
   ▼
web/static/v1/... (JSON) ← servido do NOSSO domínio em Cloudflare, não do da APL
   ▼
PWA
```

O `BASE` que a app consulta é `/v1/aplisboa/2026-27` — o nosso próprio origin. O que falta
nesta cadeia não é a ingestão nem a limpeza: é **memória**.

### E onde eu discordo: a BD não torna isto mais robusto. Torna-o menos.

Para uma carga só de leitura, um ficheiro estático em CDN é a coisa mais robusta que existe:
não tem processo a correr, não tem ligações a esgotar, não tem query a expirar, não tem
factura, e o service worker guarda-o para funcionar no pavilhão sem rede. Uma BD **acrescenta**
um modo de falha onde hoje não há nenhum. Se o argumento for robustez, a resposta honesta é
que já estamos no ponto bom.

Dimensão actual, medida a 02/10: **4,6 MB**, 801 jogos, 188 fichas, 5170 eventos de cronologia,
4563 linhas de jogador — um inquilino, uma época. Não há aqui problema de escala a resolver.

### Mas o item é para fazer, por outra razão: não temos passado

Cada ronda **escreve por cima**. Daí resulta que não sabemos responder a nada disto:

| Pergunta | Hoje |
|---|---|
| Qual era a classificação a 15 de outubro? | perdida |
| Como evoluiu a forma deste atleta ao longo da época? | perdida |
| O que mudou entre a ronda das 8h e a das 10h? | perdida |
| Este jogo foi adiado ou mudou de recinto? | perdida |
| A ronda de hoje trouxe menos linhas do que a de ontem? | **perdida — e é exactamente o bug de 89% de perda de dados que só apanhámos por o utilizador reparar** |

Os 14 commits do Action de dados preservam alguma coisa por acidente, mas um histórico em
git não se consulta: não se faz `SELECT` a um diff.

### O desenho: a BD entra **atrás** da publicação, não em vez dela

Isto é o ponto que decide se o trabalho vale ou se estraga o que está bom:

```
scraper → BD (sistema de registo, com histórico) → gera o JSON estático → CDN → PWA
```

A PWA **continua a não falar com a BD**. Ganha-se o histórico, a deteção de alterações e as
perguntas novas; não se perde o offline, o custo zero, o contrato `/v1/` nem a ausência de
servidor no caminho do utilizador. Trocar o JSON por chamadas a uma BD em tempo real seria
pagar robustez para comprar conveniência — é o erro a evitar.

### Tecnologia: SQLite num ficheiro, não um serviço

A 10 mil linhas, um serviço gerido é overhead a sério. Um `hoquei.db` SQLite é um artefacto
único que o Action lê, escreve e volta a guardar, com `datasette` para olhar para ele quando
apetecer. **Cloudflare D1** (que é SQLite com API) só quando a app precisar mesmo de consultar
ao vivo — pesquisa entre épocas, ou as subscrições de push.

### A razão a sério para fazer isto agora: é o pré-requisito da Fase 5

As notificações precisam de saber **o que mudou desde a última vez**, e isso é precisamente o
estado que não guardamos. A Fase 5 está hoje a assumir um `events.json` que ninguém construiu.
Esta fase não é um refactor — é a peça que falta antes das notificações.

| # | Item | Prioridade | Esforço | Notas |
|---|---|---|---|---|
| B9.1 | Esquema SQLite: `competicao`, `equipa`, `jogo`, `ficha`, `evento`, `jogador_jogo`, `classificacao_linha` | must | M | chaves naturais da fonte (`id_comp`, `id` do jogo), como já fazemos no JSON |
| B9.2 | **`ronda`** — uma linha por execução do scraper, com contagens por tabela | must | S | ✅ `scraper/src/hoquei/rondas.py` — 10 contagens por ronda em `data-samples/rondas/<tenant>.jsonl`, **fora** de `web/static/v1`: lá dentro, uma linha nova por ronda fazia a Action publicar de 2 em 2 horas para sempre. Só grava quando os números mudam |
| B9.3 | Carregar a BD a partir do que o scraper já produz, sem tocar nos parsers | must | M | os parsers estão testados e não se mexem; isto é uma camada de persistência |
| B9.4 | **Escrita versionada**: cada ronda insere, não substitui, com `visto_em`/`valido_ate` | must | M | é a decisão que cria o histórico. Sem ela, uma BD é um JSON mais caro |
| B9.5 | Gerar o JSON de `/v1/` **a partir da BD** | must | M | mantém o contrato e a PWA inalterados |
| B9.6 | **Guarda de qualidade**: a ronda falha se as contagens caírem acima de um limiar | must | S | ✅ a ronda sai com **código 2** se uma contagem cair >5%, e os passos de comitar e publicar não correm. Verificado a simular a avaria de Setembro: `jogos: 4800 → 801 (83% a menos)` e saída 2. Válvula `--sem-guarda` para quando a queda é real |
| B9.7 | `events.json` gerado por diff entre rondas (adiamentos, mudanças de recinto, golos) | should | M | **desbloqueia a Fase 5**; substitui o `events.json` que o plano assumia |
| B9.8 | Guardar a BD entre execuções do Action (artefacto ou R2) | must | S | um Action é efémero; sem isto o histórico morre a cada ronda |
| B9.9 | Histórico de classificação na app — "era 3º, subiu a 1º" | could | M | o primeiro ganho visível para o utilizador, e só possível com B9.4 |
| B9.10 | Várias épocas e vários inquilinos na mesma BD | could | M | o nacional (FPP) arranca a 07/11; hoje cada inquilino é uma árvore de ficheiros à parte |
| B9.11 | `datasette` sobre a BD, para inspeção manual | could | XS | vale mais do que parece quando a fonte faz algo estranho |

**Esforço total: ~3–4 dias.** Não entra antes do lançamento: o que está publicado funciona, e
a Fase 9 não acrescenta uma única coisa que o utilizador veja (menos o B9.9). Entra **antes da
Fase 5**, que depende dela.

### Reforço de 02/10: os escalões sem tabela são o argumento mais forte

> *"se tiveres em consideração todos os escalões abaixo dos Sub-13, como os Escolares,
> Benjamins e Bambis, estes não têm tabelas de classificação nem tabelas de golos. Um pai que
> não tenha acesso a esta aplicação tem de andar sempre a fazer contas."*

Confirmado na fonte, e é mais extremo do que o pedido sugere:

| Escalão | Provas | Com tabela | **Sem tabela** | Jogos |
|---|---|---|---|---|
| ESCOLARES | 5 | 0 | **5** | 92 |
| BENJAMINS | 3 | 0 | **3** | 106 |
| TORNEIOS PARTICULARES | 2 | 0 | **2** | 20 |

**198 jogos sem uma única tabela de classificação.** Isto muda a natureza do projecto: até aqui
a app é uma vista melhor de informação que a fonte já publica. Isto seria a primeira coisa que
**produzimos** e que não existe em lado nenhum. É o argumento mais forte que já apareceu para
a Fase 9, e melhor do que o da robustez.

**Duas correções de facto, para o âmbito ficar certo:**

1. **A tabela de golos já existe** — e para estes escalões também. O `scorers/{comp}.json` não
   vem da fonte: é agregado por nós a partir das fichas de jogo (`quadros.py`). Os Escolares já
   têm 129 linhas de jogador, os Benjamins 72. Metade do pedido já está feita e publicada; o
   que falta mesmo é **a classificação**.
2. **Não existe escalão BAMBIS na APL.** Os escalões na fonte são BENJAMINS, ESCOLARES,
   SUB-13/15/17/19, SENIORES M/F e TORNEIOS PARTICULARES. Se os Bambis jogam, não é em prova
   publicada aqui — vale a pena perguntar à APL, já que o contacto está aberto.

### Já validei que conseguimos calcular — e com que regras

Não vale a pena propor isto sem provar que o cálculo bate certo. Corri o nosso cálculo contra
**todas** as tabelas que a fonte publica:

```
linhas: 176 iguais, 0 diferentes
ordem:   42 tabelas certas, 0 por explicar
```

As regras que saíram daí, medidas e não assumidas:

| Regra | Como foi apurada |
|---|---|
| **3 pontos por vitória, 1 por empate** | ajuste contra 151 linhas publicadas: `3V+1E` acerta 151/151, `2V+1E` só 65/151 |
| **Ordem: pontos → diferença de golos → golos marcados** | reproduz a ordem exacta das 42 tabelas |
| **A tabela conta só a fase de grupos** | os jogos a eliminar (quartos, meias, final) vêm com a coluna de grupo vazia e **não** entram. Era a causa de 25 das 29 divergências iniciais |
| **Prova de série única deixa a coluna de grupo vazia** | aí contam todos os jogos **da fase de grupos**. Eram as 4 divergências restantes |
| **Numa prova de série única, quem separa a eliminatória é a jornada** | corrigido a 18/10/2026: a coluna de grupo não distingue nada quando está vazia em todos os jogos, e a TAÇA PROF. JOAO CAMPELO entrava com as duas meias-finais de 11/10 dentro da tabela — 23 campos errados. Ver `_ELIMINATORIA` no `tabela.py` |

Isto quer dizer que podemos gerar as tabelas em falta **com o mesmo motor que reproduz as
existentes** — e manter essa reprodução como teste permanente. Se a APL mudar a regra de
pontos, o teste parte no dia a seguir, em vez de publicarmos silenciosamente tabelas erradas.

### O travão que te quero pôr à frente, e é diferente do dos nomes

Quando decidiste publicar nomes de atletas de formação, o argumento foi *"se já está visível no
site onde vamos consultar os jogos, não há problema"*. **Esse argumento não se aplica aqui**,
porque uma classificação de Benjamins não está visível em lado nenhum: seria informação nova,
criada por nós.

E a ausência é quase de certeza deliberada. Não publicar classificações nos escalões mais novos
é prática corrente nas federações — é uma escolha pedagógica, não um esquecimento: não se faz
um ranking competitivo de miúdos de 8 anos. A tabela de **golos por atleta** que já publicamos
está no mesmo terreno.

Não é razão para não fazer. É razão para:
- **perguntar à APL** antes de publicar — o email já está aberto e isto cabe numa frase;
- rotular como **"classificação calculada por nós, não oficial"**, que é verdade e evita que
  alguém a cite como oficial;
- considerar mostrá-la **por defeito só a quem a procura** nos escalões mais novos.

A decisão é tua. O que não quero é que vá para o ar sem teres isto à frente.

### Os dois momentos de extração — com duas correções

| Momento | Proposta | O que eu corrigiria |
|---|---|---|
| **Diária, à meia-noite** | recolher os jogos do dia | À meia-noite os jogos **desse** dia ainda não se jogaram. Uma ronda às 00:30 fecha **o dia que acabou** — que é o que se quer. Fica a ronda canónica que sela o dia na BD |
| **Near-real-time** | só os jogos de equipas favoritas | **Não precisamos de saber quais são as favoritas** — e ainda bem, porque elas vivem no `localStorage` de cada telemóvel e o backend não lhes chega sem a Fase 5. Medido: no pico há **15 jogos à mesma hora** (21/11, 16:30) e 41 num dia inteiro. Sondar *todos* os que estão a decorrer custa ~15 pedidos por ronda, 15 s ao nosso ritmo de 1/s. Mais simples **e** serve toda a gente |

Daí saem três cadências, e não duas:

| Cadência | Quando | Para quê |
|---|---|---|
| **ao vivo** | de N em N minutos, só com jogos a decorrer | resultado ao minuto; **depende da sonda de hoje** (F8.1) |
| **regular** | de 2 em 2 horas (já existe) | frescura geral |
| **fecho do dia** | 00:30 | sela o dia na BD: é esta que cria o histórico e dispara o recálculo das tabelas |

| # | Item | Prioridade | Esforço | Notas |
|---|---|---|---|---|
| B9.12 | **Motor de classificação**: 3V+1E, ordem pontos → DG → GM → nome, só fase de grupos | must | M | ✅ `scraper/src/hoquei/tabela.py`. Regras apuradas dos dados, não assumidas |
| B9.13 | **Teste de reprodução**: recalcular as 42 tabelas publicadas e exigir igualdade | must | S | ✅ `tests/test_tabela.py`, 17 testes. Compara 10 campos por linha, baralha a entrada antes de ordenar, e falha se a amostra encolher |
| B9.14 | Publicar classificação calculada para ESCOLARES e BENJAMINS | should | S | ✅ **feito a 07/10/2026.** 8 séries, 43 equipas, **43 linhas** de tabela. Decisão do dono, com o travão acima à frente e **sem** resposta da APL ao email de 01/10. Os **Torneios Particulares** e as Supertaças ficaram de fora, contra a formulação original deste item: são jogos-treino e eliminatórias, e ali uma tabela punha o vencedor de uma meia-final à frente do vencedor da final — ver `vale_calcular` |
| B9.15 | Rótulo "calculada por nós, não oficial" nessas tabelas | must | XS | ✅ **feito a 07/10/2026**, num componente só (`RotuloCalculada.svelte`) usado nos três ecrãs que mostram tabelas: competição, equipa e ficha de jogo. Três cópias do texto divergiam na primeira vez que uma mudasse |
| B9.14b | **Medição de 18/10/2026: a tabela calculada não serve hoje nenhuma prova** | — | — | ✅ medido, e **fica como está** — ver a secção "A tabela calculada está inactiva, e é de propósito" a seguir a esta tabela |
| B9.16 | Ronda de **fecho do dia** às 00:30, que sela o dia e recalcula | must | S | o `cron` actual de 2h fica para frescura |
| B9.17 | Ronda **ao vivo** sobre os jogos a decorrer, sem saber favoritos | could | M | ✅ **feito e validado em jogo real a 03/10** — `cli aovivo`. Parte da agenda publicada, escolhe só os jogos a decorrer e vai buscar esses: 12 jogos = 12 pedidos, ronda completa em ~15 s. Mede-se com o utilizador na bancada: ~20 s da mesa + ~15 s nossos, **menos de um minuto de ponta a ponta** |
| B9.18 | **Normalizar grafias de clube** | should | S | a fonte tem `A STRUART HCM` vs `A STUART HCM` e `HC LOURINHA` vs `HC LOURINHÃ`. É literalmente a "limpeza" do pedido, e hoje parte emblemas e junções por nome |
| W3.6e | **Correcção**: marcadores com chave duplicada deixavam a página em branco | must | XS | ✅ dois golos do mesmo jogador no mesmo minuto davam a mesma chave no `{#each}`, o Svelte lançava e o ecrã do jogo **não renderizava de todo**. Apareceu ao republicar com dados novos |
| W9.20 | **Secção "A decorrer agora"** no topo, com marca pulsante e o escalão | must | S | ✅ todos os escalões de uma vez, ignorando o dia da fita. A marca `ao_vivo` só vale dentro de 3h da hora do jogo, para expirar sozinha se a ronda parar |
| W9.21 | Escalão nas listas que misturam escalões | should | XS | ✅ "a decorrer" e "as minhas equipas" misturam escalões e sem isto não se sabe se o 11-5 é de benjamins ou de seniores. **Reportado pelo utilizador no jogo** |
| Q9.27 | **Ficha: a coluna do número tapava a dos golos** | must | S | ✅ reportado em iPhone **e** Android. Numa tabela, `width` é uma sugestão: a coluna do número renderizava 38px numa equipa e 29px noutra, consoante as camisolas tivessem um ou dois dígitos, e o nome continuava pregado a 2,4rem — tapava 9px. **Terceira vez que esta classe de bug aparece**, por isso levou um teste ao código: um encosto de coluna fixa é `0` ou vem de variável, nunca um número solto |
| Q9.26 | **iPhone: a app aparecia cortada à direita** | must | S | ✅ não era overflow — o Safari do iPhone **amplia a página inteira** quando se foca um campo com letra abaixo de 16px. Medi larguras durante dez minutos antes de perceber que o conteúdo cabia. Todos os campos a 16px, mais um teste ao código que falha se algum descer. **Reportado com o primeiro screenshot de iPhone do projecto** |
| Q9.22 | **Cache: duas camadas desenhadas para um mundo sem live scores** | must | S | ✅ o CDN tinha 5 min de `max-age` e o service worker servia `StaleWhileRevalidate` — o utilizador ficava **sempre um recarregamento atrasado**. Agora 20 s no CDN, e `NetworkFirst` com 3 s de espera no que muda durante um jogo |
| B9.23 | A ronda ao vivo refresca também a **classificação** das provas que tocou | must | XS | ✅ sem isto o ficheiro da competição dizia duas coisas: jogos com resultado e uma tabela que não os contava. **Apanhado pelo B9.13** |
| B9.24 | A ronda ao vivo como **GitHub Action** | must | M | ✅ **validada em jogo real a 04/10**: a Action construiu a app, sondou e publicou `CRIAR-T GD 1-0` sem ninguém tocar nos dados. Mas o cron **não disparou à hora** — às 09:03 UTC a corrida das 09:00 ainda não existia, e tive de a lançar à mão. As janelas passaram a começar **meia hora antes** do primeiro jogo, porque o agendador da GitHub atrasa-se (18 min medidos na sonda) |
| W9.25 | A app refrescar-se sozinha enquanto há jogos a decorrer | should | M | ✅ `AutoRefrescar.svelte`. 30 s com jogo a decorrer, 5 min em dia de jogos, e **nada com o ecrã apagado** — um telemóvel no bolso a pedir dados de 30 em 30 s gasta bateria para nada, e numa bancada a bateria é o recurso escasso. Actualiza logo ao voltar à app |
| B9.25 | **Convocados antes do jogo** | should | M | ❌ **a fonte não os publica antes.** Medido a 04/10: das 6 fichas de jogos "sem começar" que fui ver, **todas** tinham zero jogadores — e a única com plantel era a do jogo a decorrer. A mesa só lança a convocatória à hora do jogo. Ir buscar 16 fichas por corrida para publicar ficheiros vazios era desperdício |
| B9.26 | A ronda ao vivo começa a seguir um jogo **25 min antes** da hora marcada | should | XS | ✅ é a única janela em que a convocatória pode existir, e usa a máquina que já está a correr em vez de pedidos novos. A app já sabe mostrar "Convocados" em vez de "Ficha" e esconder as colunas a zero |
| B9.36 | **O botão "DEV · Seguir jogos no contentor"** | should | S | ✅ no `dev` a 09/12/2026, pedido do dono nesse dia. A 08/12 ele estava fora do Mac e o plano do contentor só se entregava com um `curl`, as horas em UTC escritas à mão e a `CHAVE_CONTENTOR` num terminal. O botão recebe os números dos jogos, tira a hora da agenda do site de testes e entrega o plano com a chave que a GitHub já guarda; também vê o estado, cancela o plano e liga ou desliga o modo automático. **Zero pedidos à APL** do botão; o que custa é o que o contentor segue (303 pedidos por três jogos a 08/12). Recusa o plano inteiro se um só número estiver mal, porque dois jogos de três a seguir, sem ninguém dar pelo terceiro, é pior do que nenhum. **Só aparece em "Run workflow" quando o ficheiro estiver no `main`** — é assim que a GitHub mostra os `workflow_dispatch`. |
| B9.34 | **O pré-jogo de 5 em 5 minutos** | should | S | ✅ no `dev` a 06/12/2026, decisão do dono nesse dia (*"não me faz sentido estar a pedir de 30 em 30 segundos a ficha de jogo quando o mesmo ainda não começou"*). Antes da hora marcada a ficha pede-se de 5 em 5 min e só até a convocatória estar completa (cinco jogadores por equipa, sem a equipa técnica); da hora até 15 min depois, em todas as voltas; depois, de 5 em 5 min até a janela ao vivo fechar. **~47 fichas por jogo antes do apito passam a 1 a 5**, e um adiado de ~360 a ~65 — medido no piloto de 05 e 06/12 (uma volta de ~32 s) e na agenda de 01/10 a 06/12 (6 adiados em 692 jogos). A regra é o `cli._vale_a_ficha`, partilhada pelo ciclo de produção e pelo contentor. **A revisão de 06/12 apanhou dois defeitos na primeira versão**: um jogo que a volta saltava deixava de contar como aberto, e o ciclo desligava às 19:20 com o jogo das 19:00 por começar; e um corte "adiado às 2 h" confiava numa ficha em disco que podia ser de antes de o ciclo cair. Os dois têm teste, e os testes falham no código antigo. |
| B9.35 | **A consola diz quando uma tabela da fonte não tem uma equipa que já jogou** | should | S | ✅ no `dev` a 09/12/2026, pedido do dono nesse dia. De 01/12 a 08/12/2026 a APL publicou as séries H e L da 2.ª fase de sub-17 sem o SC TOMAR e o CD BOLIQUEIME — na tabela e na lista de equipas da prova —, com os jogos deles no calendário. Publicámos o que a fonte publicava, e soube-se por uma sugestão na app a 01/12 e por um email ao dono a 08/12; a APL corrigiu nessa tarde e o ciclo ao vivo trouxe a tabela certa às 17:51. O `test_reproduz_as_tabelas_publicadas` falhava em todas as rondas desde pelo menos 07/12, mas não trava a ronda e foi lido como ruído. Agora as duas escritas do `meta.json` levam `tabelas_incompletas` (`[{id, nome, faltam}]`, de `tabelas_incompletas.py`), o observador passa-o à consola, e a consola mostra-o por baixo do farol **sem lhe mudar a cor** — a cadeia está bem, e um email por cada erro de inscrição da APL aprendia-se a ignorar. **Não substitui a tabela da fonte pela nossa**: uma desistência que a APL tire de propósito voltava a aparecer. Medido contra as 64 provas da APL e as 13 da FPP publicadas a 09/12: a primeira versão deu quatro avisos falsos nos Torneios de Abertura (equipas que entram nos quartos, sem série); contando só os jogos das séries quando a prova as tem, zero falsos, e os dois casos de 08/12 reconstruídos são apanhados. |
| B9.19 | **Impressão estrutural por ronda**: nº de colunas por tipo de tabela, com aviso quando muda | should | S | ideia emprestada do Scrapling (ver [07](07-avaliacao-scrapling.md)), sem a dependência nem a relocalização silenciosa |
| Q4.7 | **A sonda pára quando já não há nada a observar** | must | XS | ✅ corria as 4 horas inteiras depois do apito final — ~57 pedidos inúteis a um servidor pequeno de uma federação, contra a nossa própria postura, e o diário só era comitado no fim. Agora sai `--apos-fim` rondas (5) depois de todos os jogos terminarem, e essas rondas medem quanto tempo o boletim ainda mexe |

### A tabela calculada está inactiva, e é de propósito — medido a 18/10/2026

Quem abrir o `tabela.py` encontra um motor de classificação completo, um guarda
(`vale_calcular`), uma chave `classificacao_calculada` no contrato e um rótulo de "não
oficial" em três ecrãs — e **nada disso produz uma única linha hoje**. Fui ver se era código
esquecido. Não é, e fica registado aqui para o próximo não ter de redescobrir.

**O que se mediu**, nas 37 competições publicadas em `web/static/v1/aplisboa/2026-27/comp/`:

| | |
|---|---|
| competições | 37 |
| com tabela publicada pela fonte | 23 (42 tabelas, 176 linhas) |
| sem tabela nenhuma | 14 |
| **com tabela calculada por nós** | **0** |

As 14 sem tabela dividem-se exactamente como o `vale_calcular` as descreve, e nenhuma está de
fora por engano: **8** Encontros Distritais (5 Escolares + 3 Benjamins), que levam o Mérito do
Artigo 92.º e não uma tabela de vitórias; **4** Supertaças, que são eliminatórias puras; e
**2** Torneios Particulares, que são jogos-treino de pré-época.

**Porque é que o guarda nunca dispara.** A expressão `_POR_PONTOS` só aceita nomes começados
por `CAMP. REG.`, e isso casa com **17** competições — os campeonatos regionais de sub-13 a
sub-19. As 17 têm tabela publicada pela fonte, e onde a fonte publica a dela é que manda. O
guarda é, portanto, uma rede para o dia em que a APL deixe de publicar a tabela de um
campeonato regional.

**Esse dia nunca aconteceu**, e também se mediu: o `data-samples/rondas/aplisboa.jsonl` tem
36 rondas entre 03/10 e 17/10/2026, e o `linhas_classificacao` esteve nas **176** em todas —
mínimo 176, máximo 176, zero descidas.

**Fica como está**, por três razões que não são inércia:

1. **O motor não é código morto.** O teste de reprodução corre-o contra as 42 tabelas
   publicadas a cada execução. É a parte mais exercitada do `scraper`, e foi ele que apanhou
   o arredondamento bancário, o jogo ao vivo a entrar como empate e as meias-finais de 18/10.
   Remover o guarda não removia o motor.
2. **O rótulo tem de estar no ar *antes* dos dados.** É a mesma razão por que a tabela
   calculada foi para uma chave nova e não para a `classificacao` — ver `_com_tabela_calculada`.
   Tirar o `RotuloCalculada.svelte` agora e repô-lo no dia em que a rede fosse precisa abria
   uma janela em que a nossa tabela chegava a telemóveis cujo *build* não sabe rotulá-la.
3. **O custo é uma expressão regular e uma verificação de verdade**, por prova, por ronda.

**O que não se confirmou.** Fui procurar o caminho em que o guarda dispara *errado* — uma
prova `CAMP. REG.` cuja tabela não foi pedida nessa ronda, ficando com `classificacao` vazia e
levando a nossa no lugar da dela. Está fechado em duas camadas: o `comando_publicar` reutiliza
a classificação da última publicação quando salta a tabela, e o `pedir_tabela` devolve sempre
"pedir" quando não há cópia publicada para reutilizar (`sem cópia publicada para reutilizar`).
Uma prova nova nunca é saltada. Não encontrei forma de lá chegar.

### Firebase e GCP — avaliado a 06/10/2026, a pedido do dono

Um colega recomendou-lhe o Firebase, com o argumento de que "tem serviços capazes de ser mais
fidedignos". Avaliado com números, porque é com eles que a resposta muda.

**O alojamento não é o elo fraco, e trocá-lo não corrige nada do que nos falhou.** O que falha
neste projecto está registado: o agendador da GitHub — medido a 04/10/2026, das 8 corridas
previstas saíram 2, e é por isso que existe o `worker/relogio/` —, uma avaria declarada da
Actions, e defeitos nossos (o ciclo ao vivo a escrever dados de arranque por cima de
resultados, o `stale-while-revalidate` a servir uma lista de dez minutos, a corrida de
`git push` do P11.12). O Cloudflare Pages não tem um incidente registado.

**Os números da transferência, medidos a 06/10/2026:**

| | |
|---|---|
| `agenda.json` | 290 KB, **15,9 KB** com gzip |
| uma carga fria da app | **5,3 MB** (113 entradas no precache) |
| uma ronda ao vivo, por cliente aberto | agenda + meta a cada 30 s ≈ **1,9 MB/hora** |

O Firebase Hosting no plano Spark dá 10 GB de armazenamento e **360 MB/dia** de transferência:
~68 cargas frias por dia, ou ~22 horas-cliente de ciclo ao vivo. Uma jornada de sábado com 20
telemóveis abertos duas horas gasta 76 MB só no *polling*, mais quem entra pela primeira vez.
O plano gratuito estoura numa tarde de muitos jogos — exactamente à hora que interessa — e a
saída é o Blaze, com cartão e preço por GB. O Pages gratuito não tem tecto de tráfego nem de
pedidos, e o custo desta app é largura de banda em picos curtos.

**Onde o Google ganha de verdade, e não é o alojamento:**

1. **O raspador num agendador com compromisso de serviço.** O Cloud Run corre o contentor
   Python como ele está — sem porte — e dá 240 000 vCPU-s/mês grátis; a raspagem leva ~90–120 s
   e corre 12 vezes/dia no pior caso, ~43 000 vCPU-s/mês. O Cloud Scheduler dá 3 tarefas
   grátis por conta de facturação e precisávamos de 2. Isto troca o cron que mede 2 em 8 por um
   com SLA, e é o único ganho de fiabilidade real da proposta.
2. **A base de dados desta fase.** O Firestore é candidato ao lado do SQLite em ficheiro e do
   D1 — a decidir com os números daqui, não por afinidade.

**O que não precisa do Firebase:** as notificações da Fase 5. O Web Push com chaves VAPID
funciona no Chrome/Android e no iOS 16.4+ para apps instaladas no ecrã principal, e um Worker
envia-as. O FCM é *uma* forma de o fazer, não a única.

**Dois travões antes de decidir:**

- **O SDK do Firebase no cliente quebra a `/privacidade`.** A página promete zero cookies, zero
  rastreio e zero código de terceiros, e foi escrita a partir de uma auditoria ao código. Pôr o
  Firestore ou o Analytics a falar do telemóvel de quem usa para a Google deixa-a falsa no
  mesmo instante. Se formos por aí, o Firebase fica do lado do servidor, no nosso código.
- **Mudar de origem apaga os favoritos de todos.** O `localStorage` e o *service worker* são por
  origem. De `hoquei.pages.dev` para um `*.web.app`, quem já instalou fica preso à origem
  antiga e quem migrar à mão encontra o ecrã de escolha vazio.

**Daí sai a recomendação, e ela não é sobre o Firebase: pôr um domínio próprio à frente disto,
agora**, enquanto a app tem cinco utilizadores e não quinhentos. Custa 10 a 15 € por ano e
transforma a escolha de alojamento numa mudança de DNS em vez de uma porta de sentido único.
Sem ele, cada mudança custa os favoritos de todas as pessoas.

| ID | Item | Prio | Est. | Nota |
|---|---|---|---|---|
| B9.27 | Domínio próprio apontado ao Pages, antes de haver utilizadores a perder | **must** | XS | **Adiado por decisão do dono a 06/10/2026.** A preparação que não depende do nome está feita (`aac29bd`): o endereço vive em `web/src/lib/sitio.ts` e o `DOMINIO_UID` dos calendários foi separado e preso por um teste. Falta comprar o domínio e apontá-lo, e isso é dele. **O custo de esperar cresce**: o `localStorage` é por origem, logo cada pessoa que instale a app até lá perde as equipas que escolheu no dia em que a origem mudar — hoje são um ou dois telemóveis |
| B9.28 | Decidir a BD desta fase com números: SQLite em ficheiro vs D1 vs Firestore | should | S | |
| B9.29 | Avaliar Cloud Run + Cloud Scheduler para o raspador, contra o cron da GitHub | should | M | |
| B9.30 | Ponte dos favoritos entre origens, pelo fragmento do endereço | could | S | **Recusado a 06/10/2026**, e com razão: com dois telemóveis instalados, escolher as equipas outra vez leva 20 segundos e isto era código a manter para sempre. Fica escrito porque a ideia tem uma propriedade que não é óbvia — o fragmento (`#…`) nunca é enviado ao servidor, logo os favoritos passariam de origem para origem sem passar por lado nenhum, e a `/privacidade` continuava verdade |

Nota sobre credenciais: a "API key" do Firebase para web é **pública por desenho** — vai dentro
do pacote que o browser descarrega e não protege nada; quem protege são as regras de segurança.
O que faria falta era uma conta de serviço para a CI, e essa fica como segredo do dono, ao lado
do token da GitHub: não passa pelo repositório nem por um agente.

### O que eu faria primeiro, se quisesses só uma coisa desta lista

Com o argumento dos Escolares em cima da mesa, mudo de resposta: o **B9.12 + B9.13** — o motor
de classificação e o teste que o obriga a reproduzir as 42 tabelas existentes. Não precisa da
BD para nada, cabe num dia, e é a única coisa desta lista que produz valor que não existe em
lado nenhum. A BD entra a seguir, para lhe dar memória.

(A resposta anterior era o **B9.2 + B9.6**, registo de rondas com contagens. Continua a ser o
que melhor protege o que já temos, e são meio dia de trabalho.)

---

## Riscos

| Risco | Impacto | Mitigação |
|---|---|---|
| HTML da fonte muda e o parser quebra | Alto | Parser no backend, testes com amostras, alerta automático (B1.11, B1.17). **Avaliado e rejeitado o Scrapling para isto** — as duas avarias que tivemos de facto não seriam evitadas pelo *adaptive tracking*; ver [07](07-avaliacao-scrapling.md) |
| Federação pede para parar | Alto | Contacto antecipado (L7.1), atribuição visível, scraping educado |
| Logótipos de clubes | Médio | Não usar sem autorização; iniciais na v1 |
| Dados de menores nas fichas de formação | **Alto** | Sem estatística individual abaixo de sub-17 (B1.21) |
| **Push no iPhone exige instalação manual** | **Médio** | W5.13/W5.14: explicar, e não oferecer o que não funciona |
| **Web Push obriga a guardar subscrições** | Médio | Isolado na Fase 5; tudo antes disso é estático |
| Utilizadores não perceberem que se instala | Médio | Convite a instalar em bom momento, e instruções próprias para iOS |
| **Desenhar para a plataforma errada** | Médio | O W4.12 saiu com um botão que não funciona no Android — o sistema mais usado pelos utilizadores-alvo — porque foi pensado a partir do que o `webcal:` faz no Mac. Antes de dar por feito algo que depende do sistema operativo, verificar em qual deles corre quem vai usar |
| Âmbito a crescer antes da v1 | Alto | Fase 8 existe para isso |
| Crawl das fichas a crescer | Médio | Crawl incremental obrigatório (B1.19) |
| ~~Mudança silenciosa na fonte: o parser não falha, só devolve menos~~ | ~~Alto~~ | ✅ **mitigado a 03/10** pelo B9.2 + B9.6: a ronda compara-se com a anterior e falha se uma contagem cair >5%. Era o risco mais provável do projecto e o único que já se tinha concretizado |
| **Escrever por cima a cada ronda: não há passado** | Médio | Fase 9 (B9.4). Sem histórico não há notificações nem auditoria |

---

## Adopção do padrão Agentic Project — e o que dela ficou (05/10/2026)

A skill `create-agentic-project` foi aplicada a 05/10 e **o vault foi abandonado no mesmo
dia**, por decisão do dono. Ficou só o que pagava: um `AGENTS.md` canónico no topo do
repositório e um `CLAUDE.md` que aponta para ele.

Era o que faltava mesmo. Até aqui cada sessão começava com o agente a redescobrir as
convenções deste projecto a partir do código e dos dez documentos — e algumas delas não são
adivinháveis: que a app não faz *scraping* nunca, que um `git push` não publica, que há dois
publicadores durante uma janela de jogos.

### Porque é que o vault foi abandonado

O andaime criou um `hoqueiapp-vault/` com `00 - Meta` a `06 - Archive` — vazio — ao lado de
um `docs/` com dez documentos e um backlog de 723 linhas. E uma pasta `hoqueiapp-source-code/`
vazia ao lado do `scraper/`, do `web/`, do `scripts/` e do `worker/`, que é onde o código
está de facto.

Migrar o `docs/` para dentro do vault parte todas as referências `docs/NN-...` que vivem
**dentro dos comentários do código**, e essas referências são metade do valor delas: é assim
que se chega ao raciocínio a partir do sítio onde ele importa. Manter os dois era pior: um
vault vazio ao lado de um `docs/` cheio faz o próximo agente concluir que este projecto não
tem conhecimento registado.

Ficou o bloco gerido no `.gitignore` (`.secrets/`, `.scratch/`, `.tmp/`, ficheiros de
ambiente, *virtualenvs*), que é útil independentemente do padrão.

| ID | Item | Estado |
|---|---|---|
| P10.1 | Decidir entre migrar o `docs/` ou abandonar o vault | ✅ **abandonar**, 05/10/2026 |
| P10.2 | Apagar `hoqueiapp-vault/` e `hoqueiapp-source-code/` | ✅ feito. Nunca foram commitados |
| P10.3 | Os ponteiros do `AGENTS.md` para a suite central em `../../AgenticSuite/` só resolvem na máquina do dono, e este repositório é **público** | aberto, XS |

### Cinco regras do andaime que foram substituídas, e porquê

O `AGENTS.md` gerado trazia cinco regras que contradizem este projecto. Ficam aqui, porque é
o único registo que sobrevive ao vault:

| Regra gerada | Porque foi substituída |
|---|---|
| "be extremely concise and sacrifice grammar for the sake of concision" | O dono pede raciocínio e evidência, e várias vezes esteve certo contra a primeira conclusão do agente. Cortar o porquê destrói o valor. **Em reavaliação a 05/10** — ver nota abaixo |
| "Use EN-GB for project knowledge" | O projecto é todo em português de propósito: código, comentários, dez documentos, mensagens de commit |
| "Engineered source lives under `hoqueiapp-source-code/`" | Falso. O código está em `scraper/`, `web/`, `scripts/`, `worker/` |
| "Never use the em dash or en dash" | Incompatível, e verificado: 113 travessões só neste ficheiro, e o traço de meia risca é o traço dos resultados na interface (`1 – 0`), em quatro componentes |
| "Workspace global rules in `../../AGENTS.md`" | Não existe. Esta máquina não tem workspace Agentic OS: sem `projects.yml`, sem `WORKSPACE.md` |

**Uma delas a ferramenta desfaz sozinha.** Correr o andaime outra vez repõe a regra de
reporte — está verificado, não suposto: o `--dry-run` de confirmação diz
`AGENTS.md [append reporting rule]`. Quem voltar a correr a skill tem de a tirar outra vez,
ou de decidir que a quer.

---

## Pedidos de 08/10/2026 — à noite

| ID | Item | Prio | Est. | Nota |
|---|---|---|---|---|
| P12.1 | Filtro "só o que está a decorrer" em Competições | **must** | S | Medido a 08/10: das **20 entradas do menu, 9 já acabaram** — quase metade é lixo para quem procura o escalão do filho. Ver abaixo |
| P12.2 | Os crachás de escalão no menu Competições | should | S | ✅ **feito a 09/10/2026**, no mesmo commit do P12.1: os cabeçalhos de escalão levam o crachá a 14 px. Os 11 SVG estavam em `web/static/escaloes/` desde 05/10 sem uso fora da ficha de jogo |
| P12.3 | Transmissões dos clubes no YouTube, dentro da app | could | M | **Esbarra na política de privacidade.** Ver abaixo |

### P12.1 — metade do menu é passado · ✅ feito a 09/10/2026

**Como ficou:** por omissão só as provas a decorrer, com um interruptor que diz quantas estão
escondidas — "mostrar também as 9 que já acabaram" — e cada linha terminada com a palavra
`TERMINADA` ao lado. A lógica vive em `web/src/lib/provas.ts`, ao lado do `provaActual`, com
oito testes; o componente só desenha.

Três coisas que valeram a pena pensar:

* **um grupo está vivo se qualquer série sua estiver viva.** Uma prova a três séries em que
  duas acabaram ainda está a decorrer, e marcá-la como terminada escondia a série que joga;
* **o filtro desliga-se sozinho se nada estiver a decorrer** — fim de época, ou uma agenda que
  não se leu. Um menu filtrado ficaria vazio, e um ecrã vazio não é uma resposta;
* **o `agruparProvas` nunca devolve menos do que recebeu.** Devolve tudo, marcado, e diz
  quantas acabaram. É quem desenha que esconde, e com o número na mão para escrever no
  interruptor. O teste que fixa isto tem o erro de 06/10 escrito por dentro.

Verificado a 375×812 nos dois temas, com os dados reais: 11 entradas com o filtro, 20 sem ele,
e as 9 terminadas são exactamente as que estavam medidas em baixo.

Medido a 08/10/2026: o menu tem 20 entradas e **9 não têm um único jogo por disputar**.

```
SUB-13   SUPERTAÇA APL SUB-13        SUB-17   SUPERTAÇA APL SUB-17
SUB-13   TORNEIO ABERTURA APL        SUB-17   TORNEIO ABERTURA APL
SUB-15   SUPERTAÇA APL SUB-15        SUB-19   SUPERTAÇA APL SUB-19
SUB-15   TORNEIO ABERTURA APL        SUB-19   TORNEIO ABERTURA APL
TORNEIOS PARTICULARES  ZECA PINTO
```

São as Supertaças e os torneios de abertura de setembro. Quem entra à procura do escalão do
filho tem de os saltar todos.

**A função já existe:** `competicoesVivas()` em `web/src/lib/clubes.ts` decide isto sem pedido
nenhum — uma prova está viva enquanto tiver jogos por disputar.

**E há uma lição de 06/10 a respeitar aqui.** No ecrã de escolha de equipas eu escondi os
escalões sem prova a decorrer e o dono apanhou-me: o HC SINTRA só joga Taças já terminadas, e
as duas equipas seniores desapareciam. **Esconder não é filtrar.** Aqui o mesmo risco existe
ao contrário — quem queira ver a classificação final da Supertaça tem direito a chegar lá. O
desenho certo é o que já fizemos no painel do clube: **por omissão mostra o que está a
decorrer, com um interruptor para ver tudo**, e cada linha diz se a prova acabou.

### P12.3 — transmissões dos clubes, e o travão que elas trazem

Há clubes com câmaras a transmitir para o YouTube. A ideia é perguntar-lhes se aceitam que o
jogo apareça na app — e é boa: é a diferença entre "o resultado vai em 3-1" e ver o jogo.

**Mas um `iframe` do YouTube é código de terceiros a correr no telemóvel de quem usa.** A
`/privacidade` promete hoje que não carregamos código de fora, e o `youtube-nocookie` reduz
mas não elimina — continua a ser uma ligação à Google feita pelo nosso ecrã. Três caminhos,
por ordem do que custam à promessa:

1. **Link para fora.** Um botão "ver em direto no YouTube" que abre o browser. Custo à
   promessa: zero — é o mesmo que já fazemos com a plataforma da associação. Perde-se o jogo
   dentro da app.
2. **Embeber só depois de um toque.** Nada da Google carrega até a pessoa carregar em "ver".
   A página de privacidade passa a dizê-lo, e quem não carregar não é exposto a nada.
3. **Embeber sempre.** Mais confortável, e torna falsa a frase que está escrita na página.

A recomendação é a 2, que é o padrão do "facade" — uma imagem nossa com um botão, e o
`iframe` só nasce ao toque.

**O que isto precisa, além da decisão:** um campo por jogo no contrato `/v1` com o endereço da
transmissão — acrescentar um campo é seguro —, e os clubes a dar os endereços. Essa parte é
humana e é do dono.

## O email do aviso não chegava: três causas seguidas (09/10/2026)

O token entrou, e o `GET /verificar-aviso` provou o que tinha de provar: **HTTP 201** a abrir
a issue e **HTTP 200** a fechá-la. O token escreve nas issues.

**O que eu disse a seguir estava errado:** disse ao dono que devia ter o email na caixa. Fui
confirmar quem é o autor da issue:

```
GET /repos/pmontezinho17/HoqueiApp/issues/1  →  autor: pmontezinho17
```

O token é pessoal, logo a issue é aberta **pelo próprio dono**. E a GitHub não notifica
ninguém das suas próprias acções. Ou seja: toda a cadeia funciona excepto a última perna, que
é a única que ele vê. Um aviso que chega a um sítio onde ninguém olha não é um aviso.

Isto não se apanha a ler o código — o código faz um `POST /issues` e recebe 201, que é
sucesso. Apanha-se a perguntar quem é o autor.

### As saídas, e qual recomendo

| | como | custo |
|---|---|---|
| **1. a issue é aberta pelo robô das Actions** | o observador dispara um workflow — máquina que o relógio já usa — e o workflow abre a issue com o `GITHUB_TOKEN` embutido, cujo actor é o `github-actions[bot]`. Outro actor, logo há notificação | um workflow novo, ~20 s de atraso no aviso |
| **2. email directo de um serviço de envio** | uma chave de API num segredo, e o Worker manda o email ele próprio | um terceiro no caminho, e o aviso deixa de passar por um canal que já é lido |
| **3. Cloudflare Email Routing** | — | não serve: exige um domínio na conta, e o domínio próprio está adiado (B9.27) |

**Feita a 1**, a pedido do dono, no mesmo dia. O `.github/workflows/aviso.yml` abre, comenta e
fecha; o observador compõe o texto e despacha. A divisão é deliberada: o texto fica onde está o
diagnóstico, a entrega fica onde há um actor que notifica.

### E mesmo assim não chegou. A segunda causa.

Com o `github-actions[bot]` por autor, o email continuou a não aparecer. Medido antes de
afirmar seja o que for, desta vez:

```
GET /repos/pmontezinho17/HoqueiApp/subscription  →  404
GET /repos/pmontezinho17/HoqueiApp               →  subscribers_count: 0
```

**O dono não segue o próprio repositório.** Sem subscrição não se gera notificação nenhuma —
nem email nem sininho. A primeira correcção era necessária e não era suficiente: tirou o
obstáculo de "são as tuas próprias acções" e deixou intacto o de "não segues isto".

A saída **não** foi pedir-lhe que carregasse em *Watch*. Uma definição dessas ninguém a relê, e
desaparece um dia sem avisar — que é precisamente o modo de falha que se está a fechar. A issue
passou a ser-lhe **atribuída**, e uma atribuição notifica sempre, siga-se ou não o repositório.
Fica no código, que é um sítio onde se vê.

**Confirmado por ele a 09/10/2026:** o email da issue #4 chegou. A cadeia está fechada de ponta
a ponta e é repetível com `curl .../verificar-aviso` — nomeadamente a cada rotação do token.

### O que isto ensina, e é maior do que o aviso

Foram **três** modos de falha seguidos, todos silenciosos, todos a devolverem sucesso: faltava
o segredo; a issue nascia com o autor errado; o repositório não era seguido. Nenhum deles se
apanha a ler o código — o `POST` devolve 201 e o despacho devolve 204 em todos os três.

É por isso que o `/verificar-aviso` ficou como rota permanente e percorre o caminho real em vez
de o imitar. **Um aviso que não se consegue experimentar não é um aviso, é uma intenção.**

O aviso dentro da app — que o dono também pediu — é outro item e é maior: precisa de
subscrições guardadas, o que é o B5.5.

## As medições saíram do KV para o D1 (09/10/2026)

A Cloudflare mandou um aviso de **50% do limite diário de escritas** do KV. O dono perguntou
se o D1 resolvia, e se o problema eram as leituras da ficha de jogo no site da APL.

**Não eram, e as duas contas confundem-se com facilidade.** São números de coisas diferentes:

| | 08/10/2026 | o que é |
|---|---|---|
| pedidos ao servidor da APL | 468 | feitos pelo raspador, numa máquina da GitHub |
| escritas no KV da Cloudflare | ~950 | feitas pelo observador e pelos contadores do site |

O aviso era sobre a segunda linha. O limite é **1 000 escritas por dia** no plano gratuito, e
uma noite de quatro jogos gastou ~800 só no observador — que escrevia o registo do dia e o
estado **a cada minuto**, cada escrita a reescrever o objecto inteiro. Sábado tem 36 jogos das
10:00 às 21:00 e pedia ~1 560. Rebentava a meio da tarde.

### Porque é que D1 e não um plano pago

O D1 dá **100 000 linhas escritas por dia** — cem vezes a margem —, mas o número não é a razão
principal. São duas outras:

1. **Isto são tabelas.** Um registo de observações tem hora, jogo, antes e depois; um contador
   por dia e por ecrã é uma linha com um número. Num chave-valor, somar um obrigava a
   **ler-somar-escrever, que não é atómico**, e já nos custou uma contagem — medido a 06/10,
   três pedidos deram dois. Em SQL é `ON CONFLICT (dia, ecra) DO UPDATE SET n = n + 1`, e o
   SQLite resolve a corrida sozinho.
2. **O KV tem um tecto que o plano pago não levanta:** uma escrita por segundo na mesma chave.
   Num sábado com trinta pessoas a abrir a app ao mesmo tempo, perder contas era o desenho.

### O que ficou

`dados/esquema.sql`, com o raciocínio todo dentro, e cinco tabelas: `observacao` (append-only,
uma linha por acontecimento), `visita` (dia + ecrã), `aparelho` (dia), `pedido_fonte` (dia +
hora + tipo) e `estado` (um registo só, para a consola saber "agora" sem varrer nada).

Do lado do código, três mudanças que valem mais do que a troca de armazém:

* **o estado deixou de ser reescrito a cada minuto.** Os pedidos por hora eram um objecto de
  baldes acumulado dentro do estado; agora são uma linha por hora e por tipo, somada com
  `ON CONFLICT`. A função pura que restava — `deltas` — só calcula o que cresceu, e tem 5
  asserções;
* **a consola faz duas consultas onde fazia 30 leituras.** O `entradas` pedia 3 chaves × 7
  dias + 9 ecrãs; agora é `WHERE dia IN (…)`, duas idas, independentemente de quantos dias se
  peçam. Isto mata de raiz o `Error 1102` que apanhámos a 08/10 — ver a secção seguinte;
* **os pedidos à fonte caem na hora da ronda e não na hora em que reparámos neles.** O balde
  vinha da hora da observação, e por isso numa sexta-feira os 80 pedidos da ronda das 00:30
  apareciam às 17h, que é quando o `cron` acorda nos dias úteis. Agora o balde vem do
  `generated_at` do `meta.json`, que diz quando a ronda publicou.

**Retenção:** o D1 não tem expiração e o KV tinha. Quem limpa é o observador, na primeira
leitura de cada dia novo — `DELETE FROM observacao WHERE dia < date(?, '-90 days')`, um comando
por dia em vez de um a cada uma das ~1 400 invocações. As outras tabelas não se apagam: são uma
linha por dia e são o histórico que se quer ver crescer.

**O que foi migrado à mão:** as 20 chaves de contagens dos dias 07, 08 e 09/10, os 415 eventos
da noite de 08/10, os baldes de pedidos dessa noite e o último estado. Conferido depois:
`/api?dia=2026-10-08` devolve os mesmos 415 eventos, 141 publicações, mediana de 60 s, zero
buracos e 5 intervalos longos sem jogos — os mesmos números que o KV dava.

### O `GITHUB_TOKEN` que falta custa mais do que se pensava

Que o observador não tem o segredo já estava escrito no `README` dele, e a consequência
conhecida era uma: **o aviso nunca disparou**. O registo de 08/10 tem, literalmente, `aviso
não enviado` — `sem token`. A cadeia que o dono pediu (issue na GitHub → email) está
construída e testada e nunca correu.

**O que é novo é a segunda consequência, medida a 09/10:** o painel "a cadeia" da consola
responde `HTTP 403`. O comentário do código dizia "o repositório é público, logo não precisa
de token", e da minha máquina é verdade — a partir do Worker não é. A GitHub dá 60 pedidos por
hora e **por IP** sem autenticação, e os IPs de saída da Cloudflare são partilhados por muita
gente, logo o balde já vem gasto. Com token são 5 000 por hora e a conta é nossa.

Ou seja: num sábado de 36 jogos, nem o aviso chega nem o painel das corridas se lê. Um só
comando resolve os dois, e é do dono, que é quem tem o token:

```
cd worker/observador && npx wrangler secret put GITHUB_TOKEN
```

Enquanto não existir, a consola di-lo em vez de dizer só "não foi possível".

## O aviso de actualização aparecia por nada: o build não era determinista (10/10/2026)

O dono: *"cada vez que é feito um deploy em produção, aparece sempre a tal notificação a dizer
que há uma atualização. Até eu mesmo sinto-me saturado"*. E uma hipótese dele: que fosse por a
consola viver no mesmo endereço da app.

**A hipótese estava errada e o problema era maior.** Medido:

```
duas construções do MESMO código, sem uma linha de diferença
  → 17 revisões diferentes no manifesto do service worker
```

Uma revisão diferente é exactamente o que faz aparecer o aviso. Logo **cada publicação
avisava toda a gente, qualquer que fosse a alteração** — incluindo as que só tocavam no
raspador ou num workflow.

**A causa:** o SvelteKit injecta uma `version` no pacote do cliente e, por omissão, essa versão
é `Date.now()`. Com ela fixa, duas construções do mesmo código são **iguais byte a byte** —
verificado.

**E a hipótese dele, medida com a interferência removida:** uma alteração só na consola muda
**zero** entradas do manifesto. A consola nunca entrou no pacote do cliente — ela é compilada
para dentro da Pages Function e mais nada. Não é preciso mudá-la de endereço.

### O que se construiu em cima disso

* **`web/src/lib/versao.ts`** — a versão em maior.menor, a lista do que mudou, e a regra
  escrita: maior quando muda a forma de usar a app, menor para correcções, **e nada quando a
  publicação não toca no que o utilizador vê**. É essa última que impede o aviso de voltar a
  aparecer por nada;
* a versão **visível no menu do ⋮**, em letra pequena e sem rótulo — quem a procura sabe o que
  é, quem não a procura não precisa de saber que existe;
* a **nota do "o que mudou"**, uma vez por versão. Nunca a quem abre a app pela primeira vez:
  uma lista de alterações a quem nunca a usou é uma interrupção sem conteúdo, e é a forma mais
  rápida de ensinar alguém a fechar caixas sem ler. Em baixo e não ao centro, porque é uma nota
  e não um pedido de decisão. Seis testes, e a versão guarda-se **ao mostrar** e não ao fechar,
  senão quem fechasse a app a meio voltava a ver a mesma lista.

### Os ramos como ambiente de testes — já existia

A pergunta era se era preciso configurar CI/CD. Não é: o Cloudflare Pages dá um
*preview deployment* por ramo, e o `testes.yml` já o usava — só estava amarrado a um ramo
chamado `testes`.

Passou a `ramo.yml` e publica **qualquer ramo menos o `main`**, cada um em
`https://<ramo>.hoquei.pages.dev`. Um ramo novo ganha endereço sem ninguém configurar nada;
verificado com o `versoes`.

A regra entrou no `AGENTS.md` com o erro que a motivou escrito por extenso: **o `main` é
produção**, e enquanto algo não aprovado lá estiver, qualquer publicação o leva.

## Quem vigia o vigia, e a terceira falha da cadeia de aviso (10/10/2026)

O dono fez a pergunta que fecha isto: *"há alguma forma de colocar uma acção nesta consola
para tentar ultrapassar e corrigir este tipo de situações? Não quero estar sempre dependente de
ti para tirar screenshots e enviar-te"*.

Tem razão, e a resposta tem duas metades. A segunda são botões; a primeira é mais importante.

### Porque é que o relógio não chegava: um Worker não chama outro por `workers.dev`

O relógio **disparou** às 07:20 — vê-se no `wrangler tail`, com o `cron */10 6-22` e
`outcome ok`. O que falhou foi o ping: **HTTP 404**.

Medido para excluir as hipóteses fáceis: o mesmo endereço responde **200** a um `curl` de
fora, a variável estava no Worker, e o próprio `/observar` do relógio responde 200 — logo não
era um ciclo nem um endereço errado. É a Cloudflare a não encaminhar pedidos de um Worker para
outro por essa via.

Passou a **ligação de serviço**, que é o caminho suportado e o que a boa prática manda. Mais
barato, além de funcionar: o pedido não sai para a internet e não depende de o subdomínio
público existir — o que importa, porque está em aberto desligá-lo (B9.27). Verificado: o pulso
mexeu de `07:21:20` para `07:30:43` sozinho.

### A vigia: corrige primeiro, avisa depois

`.github/workflows/vigia.yml`, de quinze em quinze minutos nas horas de jogos. Lê o
`actualizado` do `/api`; se tiver mais de 20 minutos, **toca no `/observar` para corrigir** e
só depois de isso não chegar é que abre a issue.

**Vive fora da Cloudflare de propósito.** Os `cron` dos Workers foram precisamente o que
falhou, e o agendador da GitHub é o que se vê a disparar neste repositório há dias. Se os dois
caírem ao mesmo tempo não há nada a fazer — mas deixam de ser a mesma falha.

O limiar de 20 minutos são duas firadas perdidas do relógio, e dá folga ao atraso de cinco
minutos do agendador da GitHub.

### A terceira falha da cadeia de aviso, e é a mais instrutiva

Ao ensaiar a vigia: **`could not add label: 'vigia' not found`**. O `gh issue create --label`
não cria a etiqueta — recusa, e a corrida falha por inteiro.

E o mesmo defeito estava escondido no `aviso.yml` **desde ontem**. O ensaio que eu dei por
provado usou a etiqueta `teste`, que já existia de uma chamada anterior à API; o aviso a sério
usa `cadeia`, e essa **não existia no repositório**. O primeiro vermelho a sério teria falhado
— e eu tinha escrito aqui, com números, que a cadeia estava fechada de ponta a ponta.

São **três pontos diferentes em dois dias**, todos invisíveis até alguém percorrer o caminho
até ao fim:

| | o que faltava | como se descobriu |
|---|---|---|
| 1 | o `GITHUB_TOKEN` no Worker | a ler o registo e encontrar `sem token` |
| 2 | o autor não podia ser o dono | a perguntar quem era o autor da issue |
| 3 | a etiqueta `cadeia` não existia | a ensaiar **outra** coisa |

**A lição não é a etiqueta.** É que um ensaio que não é idêntico ao caminho real não prova o
caminho real — o meu usou outra etiqueta e por isso passou por cima do defeito. A vigia ganhou
um modo de ensaio que percorre tudo e só muda o título, e os dois workflows criam agora as
etiquetas de que precisam antes de as usarem.

### E os botões

Dois, na barra da consola, atrás da mesma chave:

* **ler agora** — resolve a avaria que já aconteceu duas vezes. Depois de ler, a página
  recarrega-se para mostrar os números novos;
* **ensaiar o aviso** — percorre a cadeia inteira até ao email.

A Function serve de ponte para o Worker, para o endereço dele não aparecer no browser. E o que
se mostra é a frase do próprio observador e não uma inventada na página: se ele disser que
falta uma permissão, é isso que se lê.

### O que fica em aberto

A causa dos `cron` do observador continua desconhecida. O candidato é o limite de **5 cron
triggers por conta** no plano gratuito; o `wrangler` não lista os Workers da conta e isso
vê-se no painel. Com a vigia e os três relógios — relógio, ciclo ao vivo e a própria vigia —
deixou de ser urgente, mas continua a ser uma coisa que não se entende.

## À meia-noite, o contador somava o dia de ontem ao de hoje (10/10/2026)

O dono abriu a consola às 06:50 e perguntou porque é que o gráfico dizia **310 pedidos hoje**,
um número muito acima do que ele contava. Tinha razão em desconfiar: o `meta.json` publicado
dizia **77**.

### A aritmética fecha exactamente

| | ontem (09/10) | hoje (10/10) | soma | a consola |
|---|---|---|---|---|
| calendário de uma prova | 111 | 37 | 148 | 148 |
| classificação de uma prova | 111 | 37 | 148 | 148 |
| lista de competições | 6 | 2 | 8 | 8 |
| ficha de um jogo | 5 | 1 | 6 | 6 |
| | **233** | **77** | **310** | **310** |

Não era um factor de quatro nem um erro de arredondamento: era **o acumulado de ontem inteiro,
contado outra vez como se fosse de hoje**.

### A causa: a pergunta errada sobre o dia

O `deltas()` decide se subtrai o total anterior ou se conta o novo por inteiro, e essa decisão
vinha de `(estado.pedidos_dia?.dia ?? estado.dia) === dia`, com o `dia` do **relógio do
observador**.

À meia-noite de Lisboa isso mente. O `meta.json` publicado ainda traz o contador de ontem — a
última ronda a publicar foi às 22:13 —, o relógio do observador já diz hoje, os dois não
coincidem, e o código conclui "dia novo, logo este total é todo novo". Os 233 de ontem entraram
como novos em hoje.

**A pergunta certa não é "é hoje?" — é "é o mesmo dia do contador de antes?".** O
`pedidos_dia.dia` do raspador é a verdade sobre a que dia os pedidos pertencem, e é com ele que
se compara. É também nele que a linha se grava: uma ronda das 23:50 observada às 00:02 é de
ontem e tem de ir para ontem.

Duas asserções novas no observador, uma para cada lado da meia-noite.

### Os números gravados foram corrigidos à mão

Para os autênticos, que o `meta.json` de cada ronda conhece: **08/10 → 468, 09/10 → 233,
10/10 → 77**. A distribuição por hora de 09/10 é aproximada — reconstruí-a das horas a que as
rondas publicaram, e as rondas que não publicam não deixam rasto (é o B9.31).

### E a resposta à outra pergunta dele, que é mais incómoda

*"Como é que temos tantos pedidos para apenas um jogo?"* — porque **não foram do jogo**. Um
jogo ao vivo custa uma ficha por ronda; as cinco fichas de ontem são o jogo todo. Os 228
restantes são **rondas completas**: 37 calendários mais 37 classificações mais a lista, ~75 por
ronda, três rondas.

E a maior parte dessas rondas fui eu. Ontem disparei o `dados.yml` com `publicar_sempre` cinco
vezes para levar código ao site, antes de existir o `so_publicar` — e cada uma dessas raspou a
fonte inteira sem precisar. **O `so_publicar` nasceu dessa lição às 18:15Z**, e a partir daí as
publicações passaram a custar zero pedidos.

É a mesma regra do projecto outra vez, e a mesma de que falhei duas vezes no mesmo dia: contar
o custo **antes** de acrescentar pedidos.

## O observador esteve morto catorze horas e a consola disse "tudo em ordem" (09–10/10/2026)

A pior falha que este projecto teve, e não é a do cron: é a de um sistema de vigilância que
**dá confiança sem a merecer**.

### O que aconteceu

Durante o jogo das 22:00 de 09/10 — o ensaio geral para o fim de semana — o Worker observador
não correu uma única vez. A última escrita dele foi às **09:58** desse dia, catorze horas
antes, e foi um `/observar` que eu disparei à mão. Entretanto a consola mostrava **"tudo em
ordem"**, porque o último estado conhecido era verde e ninguém perguntava de quando era.

O que se perdeu: a cadência do jogo, os golos à hora a que apareceram, e o aviso. O que **não**
se perdeu: nada do que as pessoas vêem. A app serve ficheiros estáticos e o ciclo ao vivo
publicou a noite toda — isso mediu-se por fora, com o `scripts/observar.py`.

### O cron é aceite e não é executado

Medido nessa noite:

* a expressão era `* 17-22 * * 1-5` e `* 8-22 * * SAT,SUN`, e o `wrangler` confirma os dois
  `schedule` no fim de **cada** deploy;
* **dez minutos de `wrangler tail`: zero invocações agendadas**, só os pedidos que eu próprio
  fiz;
* mudar para `*/2`, que é a forma que o relógio usa e que funciona, não mudou nada;
* um disparo temporário na hora corrente — `*/2 23 * * *`, publicado e confirmado — também não
  disparou em cinco minutos.

O `*/1` é recusado à cara, com `invalid cron string`. O `*` é pior do que recusado: **é aceite
e ignorado**, que é a falha que não dá sinal nenhum.

**A causa não está encontrada.** O candidato mais forte é o limite de **5 cron triggers por
conta** no plano gratuito — confirmado nos limites da Cloudflare — e esta conta tem outra
aplicação do dono, o `torneiopa`, que pode ter os seus. Não se confirmou: o `wrangler` não
lista os Workers da conta, e isso vê-se no painel.

### O que ficou a funcionar

**O relógio passou a ser também o relógio do observador.** O cron dele dispara — vê-se nas
corridas da GitHub, de dez em dez minutos — e passa a pedir `/observar` a cada firada, num
`waitUntil` separado e à frente do resto: se o `decidir` falhar, o observador tem de ser
avisado à mesma, porque é precisamente aí que há alguma coisa para observar.

O observador ficou **sem `cron` nenhum**, o que também liberta três lugares na conta.

**A resolução passa de um minuto para dez.** Chega para dar pelo silêncio, que é o que o aviso
precisa; não chega para medir a cadência de um ciclo que publica de 60 em 60 segundos. É o
preço de um relógio emprestado, e fica em aberto.

### A correcção que vale mais do que o cron: o pulso

O observador passou a escrever **sempre** que corre, mesmo quando nada mudou. Antes saía sem
escrever quando não havia novidade — uma poupança bem intencionada que tornou a morte dele
indistinguível do sossego.

E a consola passou a julgar esse pulso: acima de **15 minutos** sem leitura, o farol fica
vermelho e o texto passa a **"o observador está calado — última leitura há N min"**. Três
testes, incluindo o das catorze horas.

**A regra que fica:** um medidor tem de publicar que está vivo, e quem o lê tem de recusar
chamar saudável a um silêncio. "Tudo em ordem" com uma leitura de catorze horas é a frase mais
perigosa que aquela página podia escrever.

## O contador estava a contar-se a si mesmo (09/10/2026)

Encontrado ao preparar a vigia do jogo das 22:00, e é um erro de medição com a forma mais
traiçoeira que há: **o instrumento a medir-se a si mesmo**.

O Worker observador lê o `meta.json` **de minuto a minuto** durante as janelas de jogos, e o
`scripts/observar.py` lê-o de 20 em 20 segundos quando corre. Ambos atravessam o
`_middleware.js` e caíam na amostragem como se fossem telemóveis.

Medido às 18:50, com o cron do observador a correr desde as 18:00 — ~50 invocações, uma
leitura do `meta.json` cada: **das 150 aberturas estimadas do dia, cerca de 50 eram nossas.**
Um terço. E o número crescia quanto mais olhássemos para ele, que é o contrário do que um
contador serve para fazer.

**A correcção:** o `oQueContar` ignora qualquer pedido cujo `User-Agent` comece por
`hoqueiAPP`. O prefixo é comum a todos os nossos agentes — `hoqueiAPP/0.1` no raspador,
`hoqueiAPP-ci` no `vale_pedir`, `hoqueiAPP-observador/1.0` no observador e no script,
`hoqueiAPP-research/0.1` na sonda — e isso não é coincidência: o `User-Agent` identificável
existe desde o início para a fonte saber quem a visita. Serve agora para o contador saber quem
**não** contar. Cinco testes novos, incluindo os dois casos que fixam o desenho: um agente novo
com o mesmo prefixo já fica de fora, e um agente de fora que mencione o nome no fim continua a
contar.

**O número de 09/10 fica inflacionado e não se corrige.** Subtrair uma estimativa de um
contador amostrado é trocar um erro conhecido por um erro invisível. O que fica escrito é isto:
nesse dia, ~150 aberturas incluem ~50 nossas; a partir de 10/10 o número é só de gente.

**E isto põe uma questão para o B9.31**, que é o item sobre o que o gráfico não vê: há dois
tipos de distorção a medir, e não um. Pedidos nossos a contar como utilização era um; rondas que
não publicam e por isso não aparecem no gráfico é o outro. O segundo continua aberto.

## A ronda de fecho pede 80 e precisa de 37 — decidido a 09/10/2026, a construir depois do fim de semana

O dono olhou para o gráfico da consola e perguntou a pergunta certa: *"à meia-noite fomos ao
site da APL quase 80 vezes?? eu imagino isto a ir UMA vez, mas diz-me se estou completamente
errado"*.

Não está errado na intuição — está a assumir que a fonte publica tudo num sítio, e ela não
publica. Não há API: cada prova tem a sua página de calendário e a sua de classificação. Os 80
são 80 páginas diferentes, e a conta bate exactamente:

| o que | pedidos |
|---|---|
| lista de temporadas e lista de provas | 2 |
| calendário, um por prova | 37 |
| classificação, uma por prova | 37 |
| ficha, uma por jogo com resultado novo | 4 |
| | **80** |

### Dois filtros, e o segundo é dele

**O meu:** pedir a classificação só das provas onde se jogou desde a última ronda. Se ninguém
jogou numa prova, a tabela dela não pode ter mudado. Medido a 09/10: jogaram-se 4 jogos em 3
provas, logo **34 das 37 classificações eram de tabelas intactas**.

**O dele, e é mais forte:** *"apenas ir ler de provas que ainda estão a decorrer, pois essas os
números já não vão mudar e nós já os temos"*. Isto congela também os **calendários**, que eu
tinha dado como irredutíveis — e não são, para uma prova acabada.

Medido, com os dois:

| | hoje | com os filtros |
|---|---|---|
| listas | 2 | 2 |
| calendários | 37 | **28** (as 9 terminadas ficam de fora) |
| classificações | 37 | **3** (só as vivas onde se jogou) |
| fichas | 4 | 4 |
| | **80** | **37** |

**Menos 54%.** E as 9 terminadas são exactamente as mesmas 9 que o P12.1 esconde no menu de
Competições — o número bate dos dois lados, que é a mesma verdade vista do raspador e da
interface.

### O risco, e a rede de segurança que o fecha

Os dois filtros decidem com base nos **nossos** dados. Uma prova que nós achamos terminada e à
qual a fonte acrescente um jogo depois — uma eliminatória com mais uma ronda, um adiado
remarcado para fora da janela — deixa de ser olhada **para sempre**. O filtro que poupa pedidos
é o mesmo que nos pode cegar, e um erro destes não dá sinal nenhum: a prova simplesmente para
de actualizar e ninguém repara.

**Por isso a varredura completa semanal não é um detalhe, é a condição.** Uma vez por semana
pedem-se as 37, terminadas incluídas. Custa uma ronda de 80 em sete, e a média semanal da ronda
de fecho passa de 560 para ~302.

### Como construir, quando chegar a hora

* a decisão numa função pura no raspador, com testes, ao lado do `vale_pedir` — **não** dentro
  do `cli.py` a meio do ciclo, pela mesma razão de sempre;
* "terminada" é *todos os jogos da prova têm resultado*, lido da nossa própria agenda, que não
  custa um pedido. A função irmã no cliente já existe e chama-se `competicoesVivas`;
* a varredura semanal escolhe-se por um dia fixo — o domingo da ronda de fecho, que é quando a
  jornada acabou — e não por um contador de dias, que se perde quando uma corrida falha;
* o `meta.json` tem de registar **quantas provas foram saltadas e porquê**, senão o gráfico da
  consola passa a mostrar menos pedidos sem ninguém saber se foi poupança ou avaria. É o mesmo
  defeito do B9.31 e não vale a pena criar outro igual.

**Combinado para depois do fim de semana de 10–11/10**, a pedido meu: não se mexe no raspador a
dezasseis horas de 36 jogos.

### Feito a 12/10/2026 — metade, e a outra metade com a sua condição escrita

O dono mandou avançar. **Entregue: saltar a classificação.** Está num ramo com PR, atrás do
interruptor `FILTRAR_TABELAS`, desligado.

Medido na agenda de 12/10, com 37 provas, 802 jogos e **9 provas já terminadas**:

| dia | provas com jogo | pedidos | em vez de | poupa |
|---|---|---|---|---|
| 06 e 07/10 (sem jogos) | 0 | 38 | 75 | 37 |
| 09/10 | 1 | 39 | 75 | 36 |
| 10/10 (sábado) | 15 | 53 | 75 | 22 |
| 11/10 (domingo) | 23 | 61 | 75 | 14 |

**A outra metade — saltar o calendário — não se fez, e a razão não é esforço.** Dava 1 a 47
pedidos em vez de 75, o dobro da poupança. Mas o calendário é a fonte da agenda, dos emblemas,
das equipas por escalão, das fichas e dos quadros: saltá-lo obriga a ronda a reconstruir tudo
isso a partir do `comp/<id>.json` guardado, o que é um refactor do ciclo que escreve **todos**
os ficheiros publicados. E ao ir ver o que havia de rede debaixo dele descobri que **não havia
nada**: não existia um `test_cli.py`, e todos os testes do raspador eram de parsers e de funções
puras. O ciclo nunca tinha sido corrido num teste.

Refactorizar sem rede o código que produz tudo o que a app lê, para poupar a segunda metade dos
pedidos, era trocar um custo medido por um risco que não sei medir. **A condição da outra metade
é o `test_ronda.py` crescer** até cobrir a agenda, as fichas e os quadros reconstruídos — e a
primeira pedra já está lá.

### O que ficou em teste, e as três travões

O `provas_a_pedir.py` é uma função pura, ao lado do `vale_pedir` e pela mesma razão. Pede-se a
tabela quando: a prova tem jogo hoje; tem jogo de ontem sem resultado; **os resultados mudaram
desde a última publicação** (o travão preciso — a tabela da fonte só muda por causa de um jogo,
e o calendário continua a ser lido em todas as rondas, logo sabemos que mudou sem gastar um
pedido); é o **dia da varredura** semanal, à segunda-feira, dia fixo e não um contador, porque
um contador perde-se quando uma corrida falha; ou não há cópia publicada para reutilizar.

Uma armadilha que tem teste com nome: **`all([])` é `True` em Python**. Sem uma guarda, uma
prova que a fonte acabou de criar — já na lista de competições, ainda sem calendário — passava
por "terminada" e nunca mais era olhada. É o modo de falha exacto que esta secção descreve.

E a propriedade que torna isto publicável: **saltar o pedido não muda um byte do que a app
lê.** O `test_ronda.py` corre a ronda duas vezes com o filtro e duas sem, e compara os
`comp/*.json` e a `agenda.json` ficheiro a ficheiro. Verifiquei que esse teste falha se o salto
publicar uma tabela vazia — que era o defeito óbvio, porque um `[]` fazia o `vale_calcular`
concluir que a fonte não publica tabela e punha a nossa calculada no lugar dela.

O `meta.json` passa a dizer `tabelas_saltadas` e `tabelas_saltadas_porque`, senão o gráfico da
consola mostrava menos pedidos sem ninguém saber se foi poupança ou avaria — o defeito do B9.31
outra vez.

### Ligado a 13/10/2026

O dono leu o PR e mandou juntar e ligar. O interruptor **fica**, como travão de emergência: a
`False` o comportamento antigo volta na ronda seguinte, sem reverter código nem publicar. A data
no registo é 09/11 — quatro fins de semana de jogos são prova bastante para o travão deixar de
valer o que custa.

**Tirado a 10/11/2026.** O teste dos interruptores falhou nesse dia, como devia. Nas quatro
semanas não houve registo de nenhuma tabela velha por causa do filtro, e o dono escolheu
tirá-lo a adiar a data. O filtro fica, com os testes. A ronda que pede tudo continua a ser a
referência do `test_ronda.py`, agora por substituição da decisão e não pelo interruptor.

**Uma assimetria que vale a pena ter escrita.** A regra do projecto é que um `git push` não
publica, e isso é verdade para a **app**: quem leva código ao site é o `dados.yml`. Para o
**raspador** não é: as rondas agendadas fazem `checkout` do ramo por omissão, logo uma alteração
no `main` entra na ronda seguinte sozinha. Ligar este interruptor não precisou de publicação
nenhuma — precisou de um merge.

E **não se disparou nenhuma ronda à mão para ver se funciona**: 13/10 foi uma terça sem jogos, e
a regra é que num dia sem jogos não se pede nada. Forçar uma ronda para confirmar o filtro
custaria ~40 pedidos à APL num dia em que o custo devido é zero — exactamente o erro que o
`vale_pedir` existe para impedir, e que eu já cometi uma vez a 09/10 com o R2.

A primeira ronda a exercitá-lo é a do fecho, às 00:30 de 14/10. Nessa hora "hoje" é o dia 14,
que tem 2 jogos em 2 provas, e "ontem" é o 13, que não teve nenhum — logo a previsão é **~40
pedidos em vez de 75**, e `tabelas_saltadas` perto de 35. O que confirma é o `meta.json`
publicado, que não precisa de chave nenhuma para ser lido.

## Todos os 76 jogos do fim de semana davam erro antes de começar (09/10/2026)

Encontrado a verificar a publicação, horas antes do fim de semana que o dono não quer que
falhe. **Era o defeito mais grave que este projecto teve até hoje**, e não era visível em
sítio nenhum onde se costuma olhar.

### O que acontecia

A fonte só publica a ficha de um jogo **quando ele começa**. Medido:

```
2026-10-09:  1 jogo,  0 com ficha
2026-10-10: 36 jogos, 0 com ficha
2026-10-11: 39 jogos, 0 com ficha
```

Tocar em qualquer um deles dava, no telemóvel, **"Não foi possível carregar os jogos —
verifica a ligação à internet e tenta de novo"**. Numa manhã de sábado com 36 jogos, isso é a
app a dizer a quem a abre que o problema é dele.

### Porque é que nada o apanhou

A cadeia tem quatro passos e cada um deles parecia correcto:

1. o `adapter-static` serve o `index.html` como *fallback* para qualquer caminho sem rota, e
   **com estado 200**;
2. o `json()` via `r.ok` verdadeiro e tentava interpretar HTML como JSON;
3. o `+page.ts` apanhava o erro de sintaxe e atirava um 404;
4. a página de erro dizia sempre "verifica a ligação à internet".

Não é erro de compilação. Não falha teste nenhum. E **no `curl` funciona** — `curl -o /dev/null
-w %{http_code}` devolvia 200 e eu dei isso por bom. Só se vê a abrir a página no browser e a
olhar para ela, que é a regra que este projecto tem escrita e que eu não cumpri ao publicar.

### A correcção

**A app já sabia tudo o que precisava.** A agenda traz as equipas, a hora, o recinto, a prova,
o escalão e o `comp` — logo a classificação também. Não faltava informação: faltava usá-la.

* `lib/fichaDaAgenda.ts` monta uma ficha a partir da entrada da agenda, com seis testes. Não
  inventa período nem relógio: um jogo marcado fica "Por começar" e um jogo com resultado mas
  sem ficha fica "Jogo Terminado" com o resultado da lista;
* o `json()` deixa de aceitar o *fallback* como dados: um corpo que começa por `<` é a página
  da app, não um ficheiro nosso. Lança `NaoPublicado`, que é uma coisa diferente de "sem rede";
* o `+page.ts` só dá 404 quando o jogo **não existe na agenda**. Qualquer outra falha a buscar
  a ficha cai na da agenda — inclusive estar sem rede com a agenda em cache, onde mais vale a
  página com o que se sabe do que um erro;
* a página diz numa linha porque é que não há onze nem cronologia. Nota e não aviso, sem
  amarelo nem ícone de alerta: é a lição da caixa das classificações calculadas, que o dono
  apanhou a 07/10 — o aviso afastava a atenção do que ele tinha ido ver;
* o `+error.svelte` deixa de culpar a internet num 404. Um 404 diz que não encontrou e dá o
  caminho de volta; os outros estados continuam com a dica da rede e o botão de tentar de novo.

**O `tem_ficha` da agenda não serve para decidir isto** e foi verificado: está ausente mesmo
em jogos que têm ficha (o 9657 tem ficha e `tem_ficha` vem `None`). A regra que ficou não
depende de sinalizador nenhum — tenta-se buscar, e se não estiver publicada monta-se a da
agenda.

Verificado a 375×812 nos dois temas, com os três casos: o jogo de hoje às 22:00 (sem ficha,
mostra escalão, equipas, "Por começar", a classificação da Série C e o recinto), um jogo de
ontem com ficha (quatro separadores, sem nota) e um id inventado (404 com o caminho de volta).

## A consola passou para `hoquei.pages.dev/consola` — feito a 09/10/2026

Estava combinado para "depois dos jogos" e o dono antecipou: *"temos tempo suficiente para
construir, testar e ainda testar no próprio jogo"*. Os sete passos ficaram feitos, com duas
diferenças em relação ao plano.

**O motivo, recordado:** o endereço da consola era `hoquei-observador.torneiopa.workers.dev`, e
o `torneiopa` é o subdomínio de uma aplicação anterior do dono. A Cloudflare dá **um**
subdomínio `workers.dev` por conta, não um por projecto. As saídas eram uma segunda conta — que
partia as ligações, porque elas são por conta — ou um domínio próprio, adiado (B9.27).

### Como ficou dividido, e porquê

| onde | o que |
|---|---|
| `worker/observador` | tudo o que é **medir**: o cron, as escritas, e um `/api` que devolve a consola inteira em JSON |
| `web/src/lib/consola.js` | só o **desenho**. Recebe os dados prontos e não sabe de onde vieram |
| `web/functions/consola.js` | serve a página: valida a chave, busca o `/api`, desenha |

A Function **não** fala com a base de dados nem com a GitHub, e isso foi uma escolha. A
alternativa era ela ler o D1 por si — o `DADOS` está ligado ao projecto de Pages — e aí
passavam a existir dois sítios a saber como se lêem as medições, mais um segredo da GitHub
guardado no projecto do site. Um salto a mais dentro da Cloudflare é mais barato do que duas
verdades sobre os mesmos números.

### Duas diferenças em relação ao plano

**1. O `workers_dev = false` não foi feito.** O plano dizia para fechar o endereço do Worker.
Fechá-lo mataria o `/observar` e o `/verificar-aviso`, que são a porta de manutenção e a única
forma de provar a cadeia de aviso. O incómodo do dono era o endereço **que ele abre**, e esse
passou a ser o do site. O do Worker fica, sem página para humanos.

**2. A consola passou a ter chave.** No Worker era pública: o endereço não se adivinhava e o
que ela mostra são resultados de jogos, que são públicos. Em `hoquei.pages.dev/consola`
adivinha-se à primeira — e ali já se vê quantas pessoas usam a app, que é outra coisa. Fica
atrás da mesma `CHAVE_CONTAGENS` que fecha o `/contagens`.

### E a chave cola-se uma vez, não a cada visita

A primeira versão exigia `?chave=…` sempre. O dono perguntou se tinha de a pôr no endereço
todas as vezes, eu respondi que um favorito resolvia, e ele **perguntou outra vez**. Tinha
razão e eu estava a defender o desenho em vez de o ouvir: um favorito resolve *reescrever*, não
resolve **abrir a consola de cabeça**, que é o que se faz com o telemóvel na mão num pavilhão.

Agora `/consola` sem chave devolve uma caixa; cola-se uma vez, fica no `localStorage` desse
browser, e a partir daí o endereço simples basta. Verificado: escrever `/consola` sem nada abre
a consola com os seis painéis.

**O que isto custou, e foi dito antes de se fazer:** sem chave, isto respondia 404 e escondia
que existia; agora quem adivinhar o caminho sabe que há aqui uma consola. Entrar continua a
exigir a chave — a diferença é entre uma porta sem campainha e uma porta com fechadura, e a
fechadura é a mesma.

**Sem cookie**, de propósito: a `/privacidade` promete zero cookies e essa promessa não se
gasta nisto. A chave nova ficou enumerada nessa página no mesmo commit, com a nota de que só
existe em quem abra a consola.

**Uma chave mudada no painel não deixa o browser preso.** A caixa apaga a guardada antes de
voltar a pedir — testado a simular exactamente isso: diz "essa chave não serve", limpa, e
pede. Sem ciclo.

### E a página de privacidade deixou de poder derivar sozinha

Era a segunda vez que ia acontecer. A primeira foi minha, a 06/10: a página dizia uma chave em
`localStorage` e havia duas, porque o `guia-visto` nasceu sem passar por lá. Hoje ia ser a
chave da consola.

O `AGENTS.md` diz "código e documento no mesmo commit quando o documento afirma algo sobre o
código", e dá **esta página** como exemplo. Passou a teste: varre o código da app e das
Functions à procura de chaves `hoquei:` e `ok4sticks:` e exige que cada uma esteja escrita na
página; e confirma que nada no código faz `document.cookie =`. Varre o código e não uma lista
escrita no teste, pela razão de sempre — uma lista copiada para um teste tem o problema que o
teste tenta resolver. Verificado a tirar a chave da página e a vê-lo falhar.

Pelo mesmo motivo, o FAQ deixou de dizer **"são cinco coisas"**: um número escrito à mão sobre
uma lista que cresce é a definição de resposta que apodrece, e eu já tinha posto um teste a
recusar isso na resposta da cadência.

O link que o aviso põe na issue é `/consola` **sem a chave**, de propósito: as issues deste
repositório são públicas, e uma chave numa issue pública é uma chave queimada.

## Cinco melhorias na consola, pedidas a 09/10/2026 com ela ainda em construção

O dono abriu-a a meio e trouxe cinco coisas. Todas feitas no mesmo dia.

**1. "Os gráficos e indicadores estão todos à esquerda e não adaptados à janela."** A grelha
estava travada em 1280 px, e num monitor de 1900 ficava meio ecrã vazio. Agora vai até 1760 px
e centra-se. O tecto existe à mesma: uma tabela de 2500 px obriga a varrer a cabeça de um lado
ao outro para ler uma linha.

**2. "Outro KPI com o total de entradas de utilizadores distintos desde sempre."** Feito, e com
o nome mudado — porque o número que ele pediu **não é calculável com este desenho, de
propósito**. O que há é `SUM(total)` da tabela `aparelho`: a soma de aparelhos distintos *por
dia*. Quem abre a app em cinco dias conta cinco. Saber que é a mesma pessoa exigiria um
identificador que não existe, e não existir foi uma decisão (ver `lib/presenca.ts` e a
`/privacidade`). O painel chama-se **"entradas desde sempre"** e traz ao lado as "primeiras
vezes", que é o mais próximo de uma resposta honesta à pergunta dele.

**3. O "pela primeira vez" maior e à direita.** Era nota de pé em letra miúda, e ele tem razão
no desenho: são duas medidas da mesma coisa, não uma medida e um rodapé. Painel novo com dois
números, alinhados pela **base** — é isso que os faz ler como uma linha só apesar de um ter
1,9 rem e o outro 1,25.

**4. "O gráfico de barras não tem eixo vertical."** A frase dele que resolve a questão:
*"tenho sempre de passar o rato por cima para perceber qual o número"*. Um gráfico que só se lê
com o rato não se lê num telefone nem numa impressão. Tem agora eixo com quatro marcas e guias
horizontais **atrás** das barras — à frente, uma linha a cortar uma coluna lê-se como uma
divisão dela.

E uma mudança que o eixo obrigou e que vale por si: as barras passaram a ser medidas contra um
**tecto redondo** (80 → 100) e não contra o máximo do dia. Com a escala no máximo, uma hora de
3 pedidos num dia de 3 enchia o gráfico e lia-se como um pico.

**5. "Consigo ver no mesmo gráfico os dias anteriores?"** No mesmo não, e a razão é que um
gráfico de 24 horas e um de 7 dias são duas perguntas. Ficaram **lado a lado**: "por hora" à
esquerda, "e nos dias anteriores" à direita, e **cada dia é um link** que troca o gráfico das
horas. São os mesmos dados vistos de duas distâncias, e nenhuma custa um pedido à fonte.

### Um defeito que só apareceu por causa do ponto 5

Com os links a funcionar, abri o dia 08/10 e os painéis diziam **"aparelhos hoje: 14"** — com
os 14 a serem de ontem. Uma mentira pequena que faz tirar a conclusão errada depressa.

Os rótulos passam a dizer "nesse dia", o cabeçalho diz o que está a ver e dá a volta, e os dois
números que são genuinamente de agora — o farol e os pedidos da última ronda — passaram a
dizê-lo: **"pedidos à APL, agora"**. Isto não se vê a ler o código: vê-se a abrir a página num
dia que não é hoje.

## A consola em baixo: 50 sub-pedidos por invocação (08/10/2026)

O dono abriu a consola e levou um `Error 1102 — Worker exceeded resource limits`. A causa era
minha e é instrutiva: a página pedia **11 chaves do KV para cada um dos 7 dias**, 77 leituras,
e o plano gratuito dos Workers corta aos **50 sub-pedidos por invocação** — cada leitura do KV
conta como um. Não era CPU nem memória: era o número de idas ao armazém.

Passou a ler o mínimo: três chaves por dia para o gráfico de sete dias — aparelhos, novos,
aberturas — e o detalhe por ecrã só do dia que se está a ver. São 30 leituras no pior caso,
mais três para o resto da página, e vão em `Promise.all` porque em série a página demorava a
aparecer.

Verificado: dez carregamentos seguidos, dez 200, e o `/api` e o `/observar` também. A página
continua com as 24 colunas, as 7 barras, as 4 cores da legenda e os ecrãs do dia.

**A lição a guardar:** num Worker, o KV não é uma variável — é uma ida à rede, e há um tecto
por invocação. Um laço de leituras aninhado passa de 50 sem ninguém reparar.

## Pedidos à APL por hora e por tipo — e o que o gráfico não vê (08/10/2026)

O dono pediu um gráfico de 24 colunas com os pedidos do dia, cores por tipo de chamada. Está
feito, e a parte difícil não foi o desenho.

**Por tipo** conta-se no `_obter` do `fonte.py`, por onde passam todos: são quatro páginas —
`competiciones`, `calendario`, `clasificacion` e a ficha (`partido.asp`). **Por hora** é mais
subtil: o total do dia acumula-se dentro do próprio `meta.json`, porque cada ronda ao vivo é
um processo novo e um contador em memória morria com ele; o observador lê esse total de minuto
a minuto e atribui a diferença à hora em que a viu. Uma descida do total trata-se como
recomeço — uma corrida nova parte do ficheiro commitado, que pode ser de horas antes.

### O que o gráfico não vê, e porquê

**As rondas que não publicam não aparecem.** Quando uma ronda não encontra dados novos, o
passo "Comitar se houver novidade" faz `git checkout -- web/static/v1` e descarta tudo o que
foi regenerado — incluindo o `meta.json` com a contagem. Nos dias úteis são até quatro rondas
de ~75 pedidos cada que ficam invisíveis no gráfico.

Está dito na própria página, por baixo do gráfico, e não escondido. As saídas, para quando
valer a pena:

| | custo |
|---|---|
| **B9.31** — uma linha por ronda em `data-samples/rondas/pedidos.jsonl`, sempre comitada, lida pelo observador do `raw.githubusercontent` como já lê o diário | S, mas mexe no publicador |
| manter assim | 0, e o gráfico conta só o que publicou |

**Não mexi no publicador hoje**, de propósito: é a peça que leva dados ao site, parti-a duas
vezes esta semana, e amanhã é véspera de um fim de semana com 75 jogos. Uma contagem
incompleta e honesta vale mais do que um publicador arriscado.

### Feito a 30/10/2026 — pela fonte, e não pelo publicador (🟡 no `dev`)

O dono olhou para a consola nessa tarde: *"parece-me que hoje não foi executado a ronda da
meia noite"*. Tinha sido, às 02:44, com 39 pedidos — 37 calendários e 2 listas — e nada de
novo, porque na véspera não houve jogos e a APL não mexeu em calendário nenhum. Não publicou,
e a consola deu **zero pedidos no dia**. Pior: o cartão "40 na última ronda" era de uma ronda
de **véspera**. Medido nos commits desde 06/10: a ronda das 00:30 não publicou a 06/10, 08/10,
12/10 e 30/10; nas outras noites a APL tinha mudado sempre alguma coisa, e por isso o defeito
parecia não existir.

O dono pediu dois gráficos: *"um para todas as chamadas [...] à APL (independentemente de ter
atualizações), e outro para informar o número de atualizações"*.

**A saída escolhida não é a da tabela acima.** Uma linha sempre comitada mexia no publicador e
punha um commit por ronda no `main` — ~600 num sábado de ciclo ao vivo. Em vez disso conta
quem pede: o `Fonte.__exit__` envia ao observador, no fim de cada processo, os pedidos por
tipo (`scraper/src/hoquei/registo.py`), e o observador guarda-os na tabela `ronda_fonte` com
um `POST /ronda` protegido pelo segredo `CHAVE_RONDAS`. Conta também o que nunca tinha sido
contado: as rondas ao vivo sem golos, que nem escreviam o `meta.json`, a sonda, e o botão do
site de testes — à parte, porque é outro ambiente a pedir ao mesmo servidor.

| | antes | depois |
|---|---|---|
| ronda sem novidade | invisível | conta, à hora a que correu |
| ronda ao vivo sem golos | invisível | conta |
| sonda (~3 fichas de 3 em 3 min ao fim de semana) | nunca contada | conta, como "sonda dos jogos" |
| botão do site de testes | nunca contado | conta, como "botão do site de testes" |
| "pedidos à APL, agora" | a última ronda **que publicou** | a última ida, com a hora e quem a fez |
| actualizações | um número solto | um gráfico por hora, à hora da ronda que as fez |

Custa **zero** pedidos à APL e uma linha na D1 por ronda. Os dias anteriores ao registo
continuam desenhados com a conta antiga, e a página diz qual das duas está a mostrar.

**Rondas e publicações ficam lado a lado, sem se subtraírem**: uma publicação de código (o
`so_publicar`) muda os dados sem ronda nenhuma, e "N rondas não trouxeram nada" seria uma conta
que só parece exacta.

**Entra com a entrega de segunda**, e é aí que se verifica: o `observador.yml`, novo, publica o
Worker a partir do `main` e confirma que o `/ronda` responde 401 sem chave. Até lá o raspador do
`dev` envia para um observador que ainda não tem o `/ronda`, recebe 404 e segue — uma medição
perdida nunca pára uma ronda.

## Aparelhos distintos por dia, sem identificador (08/10/2026)

O dono perguntou se dá para medir utilizadores distintos. **Pessoas, não** — isso exige um
identificador e não existe nenhum, de propósito. E os números que tínhamos não respondem nem
por aproximação: uma app aberta pede o `meta.json` de 5 em 5 minutos, e de 30 em 30 segundos
durante um jogo, por isso as ~120 aberturas de 08/10 tanto podiam ser **duas pessoas numa
bancada** como **sessenta a espreitar dez segundos**. Trinta vezes de diferença.

**O que dá, e foi o que se construiu: aparelhos distintos por dia.** É o próprio aparelho que
decide se já foi contado hoje, guardando uma data — `2026-10-08` — e só na primeira abertura
do dia avisa o `/contar`. O servidor recebe um toque e **não tem como o ligar ao de ontem**:
não vai número nenhum, não há cookie, e o que fica guardado é uma data, que não identifica
ninguém. Um segundo sinalizador, um bit, diz se o aparelho já conhecia a app — daí o "quantos
são novos hoje".

| | |
|---|---|
| chaves no KV | `d:<dia>` aparelhos, `n:<dia>` dos quais novos |
| escritas | uma ou duas **por aparelho e por dia** — quem abre a app vinte vezes escreve uma |
| onde se vê | consola, `/contagens?chave=…` e `/api` |

O que **não** é, e está escrito na `/privacidade` e na consola: são aparelhos e não pessoas —
telemóvel e PC da mesma pessoa contam dois —, quem limpar os dados do site conta outra vez, e
não há coortes nem "quantos voltaram na semana seguinte", porque isso é precisamente o que se
evitou poder fazer.

Caminhos recusados, por ordem do que custavam à promessa: um id por aparelho (dá pessoas e
coortes, e torna falsa a frase "sem rastreio"), hash do IP com sal diário (é o que o Plausible
faz, mas o IP é dado pessoal e passaríamos a tratá-lo), e a Web Analytics da Cloudflare
(script de terceiros no telemóvel de quem usa).

Verificado com `wrangler pages dev` e um KV local: nove chamadas, três delas com `novo=1`,
deram `aparelhos: 9, novos: 3`. E um teste apanhou-me uma garantia que eu tinha escrito e não
cumprido — "nada disto pode partir a app" — num `fetch` que atira antes de devolver promessa:
o `.catch` não existia para apanhar nada.

## Observar uma janela de jogos, com números (08/10/2026)

**Isto corre na nuvem, em `worker/observador/`.** Começou como `scripts/observar.py`, no
portátil, e o dono cortou-o pela raiz: *"não quero isto a correr localmente, quero fazer um
teste a sério"*. E tinha razão — se o Mac adormece, a medição morre e nós nem ficamos a saber.

    https://hoquei-observador.torneiopa.workers.dev/              → o relatório de hoje
    https://hoquei-observador.torneiopa.workers.dev/?dia=2026-10-11
    https://hoquei-observador.torneiopa.workers.dev/observar      → força uma leitura agora

**Worker à parte do `relogio`, e de propósito.** O relógio é a peça que mantém a app viva ao
fim de semana; um defeito no observador não pode parar aquele.

De minuto a minuto, e só nas horas de jogos: `* 17-22 * * 1-5` e `* 8-22 * * SAT,SUN`. De
minuto e não de dez em dez como o relógio porque o que se mede é a cadência de um ciclo que
publica de 30 em 30 segundos — com dez minutos de intervalo, um buraco de nove passava
invisível.

Duas coisas aprendidas ao publicar:

* a Cloudflare recusa `* 8-22 * * 6,0` **e** `0,6` com `invalid cron string`, e recusa `*/1`
  no campo dos minutos. `SAT,SUN` passa;
* o KV gratuito dá 1 000 escritas/dia, partilhadas com o contador de utilização, por isso só
  se escreve quando **algo mudou**. Verificado: primeira leitura 5 eventos, segunda leitura
  5 segundos depois **0 eventos e 0 escritas**.

O `scripts/observar.py` fica, para quem quiser medir à mão de um portátil:

`scripts/observar.py`, feito para a janela de sub-17 de 08/10 — quatro jogos das 20:00 às
21:15, uma noite em que quase ninguém está a olhar, que é a noite certa para medir.

    uv run --with httpx python scripts/observar.py --ate 22:30
    uv run --with httpx python scripts/observar.py --analisar <registo>.jsonl

**Lê só o nosso CDN, de 20 em 20 segundos, e não toca na fonte.** Uma segunda coisa a raspar
seria exactamente o que a Decisão 1 proíbe. A consequência honesta: **não** mede quanto tempo
um golo demora a chegar desde que foi marcado — isso exige alguém no pavilhão com um
cronómetro, como se fez a 03/10 (~20 s da mesa + ~15 s nossos).

Mede o que apanha as falhas que já nos morderam:

| | a falha que apanha |
|---|---|
| cadência de publicação | o ciclo ao vivo parado a meio de um jogo |
| lista contra ficha do mesmo jogo | o bug de 05/10: lista a 0-0 e ficha a 1-0 |
| marcas de "ao vivo" | a marca presa horas depois do apito |
| cada mudança de resultado, com hora | se os golos aparecem, e de quanto em quanto tempo |
| jogos com resultado e sem ficha | a ficha que não chega |

Nota para quem o usar ao fim de semana: a noite de 08/10 é toda de sub-17, que **tem** tabela
publicada pela fonte. O caminho da tabela calculada — Escolares e Benjamins — só é exercido a
10 e 11/10.

## Auditoria antes do fim de semana de 10–11/10 (08/10/2026)

O dono disse o que importa, e é a régua certa: *"se começam a ver que está a falhar, voltam
para o site da APL — está horrível, mas não falha"*. O layout pode esperar; os golos, as
classificações e os jogos passados não.

**O fim de semana que vem é o maior até agora:** 36 jogos no sábado das 10:00 às 21:00, em
cinco escalões, e 39 no domingo das 10:00 às 20:00, em sete.

**Medido nos dados que estão no ar, a 08/10/2026:**

| o que se mediu | resultado |
|---|---|
| jogos já disputados sem resultado | **0** de 799 |
| marcas de "ao vivo" presas | **0** |
| agenda contra ficheiro da competição (o bug de 05/10) | **0** desacordos em 799 jogos |
| linhas de classificação nossas contra as da fonte | **176 de 176 iguais**, em 23 provas |

**E encontrei um defeito que ia morder exactamente neste fim de semana.** Na ronda ao vivo, se
o pedido da tabela à fonte falhasse, um `continue` saltava a competição inteira — e nos
Escolares e Benjamins a tabela calculada é a **única** que existe. Os jogos mostrariam 7-1 e a
tabela ficaria na jornada anterior, que é precisamente o género de falha que manda uma pessoa
de volta ao site da associação.

Duas correcções, com teste cada uma:

1. **A tabela da fonte falhar já não salta a competição.** A nossa não depende dela, e a
   tabela publicada que já tínhamos também não se perde — ficar sem tabela é pior do que
   ficar com a da ronda anterior.
2. **Onde a fonte não publica tabela, não se lhe pede uma.** Era um pedido inútil ao servidor
   da federação por cada jogo que fecha. Medido para este fim de semana: **9 pedidos poupados
   no sábado (25% dos jogos) e 12 no domingo (30%)**. Se a fonte começar a publicar a meio da
   época, é a ronda completa do `dados.yml` que o nota e a condição passa a ser falsa sozinha.

**A cobertura ao vivo do fim de semana, verificada no agendamento:** o `aovivo.yml` tenta de
30 em 30 minutos das 08:00 às 22:30 WEST, cada ciclo dura até 5 h e a `concurrency` transforma
os disparos seguintes em revezamento; o `worker/relogio` dispara de 10 em 10 minutos das 07:00
às 23:50 WEST; e o `dados.yml` faz a ronda completa de 2 em 2 horas ao fim de semana, que é a
rede que apanha o que o ciclo ao vivo deixe passar.

## Os emails de falha das 00:39 — e não era o agendador (08/10/2026)

O dono recebeu emails de falha três noites seguidas, sempre minutos depois da ronda das
00:30, e levantou outra vez — com razão para perguntar — se não devíamos sair da GitHub
Actions. **Medido antes de responder, e a resposta é outra: o agendador disparou tudo. O que
falhou foi um teste nosso.**

```
Mon 05/10   5 agendadas   5 arrancaram   4 passaram   falhou a das 23:30
Tue 06/10   5 agendadas   5 arrancaram   3 passaram   falharam a das 00:00 e a das 23:30
Wed 07/10   5 agendadas   5 arrancaram   3 passaram   falharam a das 00:00 e a das 23:30
```

As que falham são **exactamente** as que correm entre as 23:00 e as 01:00 UTC. O
`test_aovivo` constrói "um jogo de há quatro horas" com a **data de hoje** e a hora de
`agora - 4h`: depois da meia-noite em Lisboa isso dá um jogo marcado para hoje às 20:38, que
está vinte horas no futuro e não quatro no passado. O `em_atraso` ignorava-o — com razão — e
era a expectativa do teste que estava errada.

**A consequência não era cosmética.** O passo dos testes corre **antes** de regenerar o
`/v1`, logo a ronda que sela o dia não fez nada em três noites seguidas: os resultados dos
jogos da noite só apareciam na ronda das 06:00, seis horas depois.

Corrigido com o relógio injectável — `cli._agora()` — e com a hora fixa nos testes. Mais um
teste que fixa 00:38 em Lisboa e guarda as duas metades da verdade: um jogo de **ontem** sem
resultado não é perseguido por este ciclo (quem fecha o dia é a ronda das 00:30 do
`dados.yml`), e um jogo de **hoje** que já começou continua a ser apanhado. É a terceira vez
que a família "data local contra data UTC" custa tempo aqui, e a primeira em que o relógio
deixa de ser lido directamente.

### Duas correcções ao que eu próprio disse

1. **O agendador da GitHub falhou a sério, mas foi no fim de semana de 3–4/10**: desse fim de
   semana perdeu 14 das 18 rondas. Foi isso que motivou o `worker/relogio` (commit de
   04/10). Desde que ele existe, **15 de 15** rondas agendadas arrancaram. A impressão de
   "falha sempre" vinha dos emails, e os emails eram do nosso teste.
2. **As noites de 30/09 a 03/10 aparecem sem ronda nocturna, e não é falha de ninguém**: o
   `cron` das 23:30 só nasceu a 04/10, no commit 406ef65. Contá-las como perdidas, que foi o
   que a minha primeira medição fez, inflacionava a taxa de falha.

### Então vale a pena sair da GitHub Actions?

O que a Cloudflare dá e nós já usamos é **o disparo**: o `worker/relogio` tem `crons` da
Cloudflare e dispara o `aovivo.yml` e, como cão de guarda, o `dados.yml`. Dos últimos 56
arranques do `dados.yml`, 21 vieram por `workflow_dispatch` — isto é, do relógio ou de mim.

O que a Cloudflare **não** dá hoje é correr o raspador: é Python com `httpx` e `selectolax`,
e os Workers são JavaScript ou Python sobre Pyodide. As saídas reais são três, e estão em
B9.29:

| | o que muda | custo |
|---|---|---|
| ficar assim | nada; o relógio já cobre o agendador | 0 |
| Cloudflare Containers | tudo num fornecedor | exige o plano pago dos Workers |
| Cloud Run Jobs + Cloud Scheduler | corre o contentor como está, com SLA | dentro do nível gratuito — medido: ~43 000 vCPU-s/mês contra 240 000 |

**Recomendação: ficar assim por agora**, porque a falha medida depois do relógio é zero e o
que doía era o nosso teste. Se o objectivo passar a ser tirar a GitHub do caminho crítico, a
saída que não exige plano pago e que corre o Python como ele está é o Cloud Run — e isso é o
B9.29, já escrito.

## Nome e ícone (07/10/2026)

A app passou a chamar-se **OK4Sticks.DEV**, por escolha do dono — alinhado com o endereço de
suporte, `info.ok4sticks@gmail.com`. Antes era "Hóquei em Patins", que descrevia o desporto e
não identificava nada.

| onde | o que ficou |
|---|---|
| `web/src/lib/sitio.ts` | `APP_NOME` e `APP_NOME_CURTO`, e é daqui que os oito `<title>` o leem |
| manifesto | `name: OK4Sticks.DEV`, `short_name: OK4Sticks` — o ecrã principal corta aos ~12 caracteres e o nome completo tem 13 |
| `app.html` | `apple-mobile-web-app-title: OK4Sticks` |
| cabeçalho | `OK4Sticks` a cheio e `.DEV` em voz baixa. Medido a 375×812: 107 px de marca e 73 px de folga até aos ícones, numa linha |
| ícone | amarelo torrado `#c8860d`, gerado pelo `scripts/gerar_icones.py` |

**O descritor "em patins" saiu do cabeçalho.** O nome novo é mais largo e naquele espaço cabem
a marca, a frescura dos dados e dois ícones. Continua no manifesto e na página "Sobre a app e
os dados" — e é lá que um estranho descobre do que se trata.

**Só o ícone mudou de cor, e foi decisão com número à frente.** O `theme_color` do manifesto
acompanhou-o, porque é a cor com que o Android tinge o arranque e o alternador de aplicações.
Os dois `<meta name="theme-color">` do `app.html` **não** mudaram: aqueles são a cor do fundo
da página e um amarelo ali punha uma barra torrada em cima de uma página cinzenta. O acento da
interface continua verde — medido a 07/10/2026, nenhum amarelo passa os 4,5:1 exigidos a texto
nos dois temas com um valor só: o torrado dá 3,06 no claro e a mostarda clara 2,38. Para o
ícone serve, que aí o mínimo é 3:1 e o stick é branco sobre a cor.

**O `theme_color` deixou o amarelo a 04/11/2026** e passou a ser o `#0f1115` do
`background_color`. O que se escreveu acima estava incompleto: o Android também pinta com ele a
barra dos gestos, por baixo da nossa barra de navegação, e o dono viu-a torrada sobre uma página
cinzenta no telemóvel dele (Android 17, Chrome 156). A página não a consegue mudar — o Chrome só
lê o manifesto ao instalar e ao actualizar a app, e o manifesto tem uma cor para os dois temas.
O porquê da escolha está no comentário do `vite.config.ts`. O ícone continua amarelo.

Fica em aberto, por escolha do dono: experimentar a interface inteira em torrado, com dois
valores por tema — ocre `#8a5a00` no claro (5,93) e `#e0a92a` no escuro —, como já se faz com
a estrela dos favoritos.

## Pedidos de 06/10/2026

| ID | Item | Prio | Est. | Nota |
|---|---|---|---|---|
| P11.1 | Caixa de email a alimentar o backlog sozinha | should | M | **Não há acesso ao Gmail nesta sessão** — não há conector de email. O caminho que não precisa de um: Cloudflare Email Routing → Worker → API da GitHub a abrir uma *issue*. Já temos Worker e a skill `cloudflare-email-service`. O token precisaria de permissão de *issues* |
| P11.2 | Email → *issue*, **não** → Pull Request | must | XS | Separação deliberada, ver abaixo |
| P11.3 | Logs com níveis | should | M | Hoje são 30 `print()` no `cli.py`, sem `logging` e sem `--verbose`. Saem para os logs da corrida na GitHub, que expiram e morrem com ela |
| P11.4 | Interruptor manual de tema | should | S | ✅ **feito a 06/10/2026**, dentro do menu do ⋮ (P11.9). Três opções — Sistema, Claro, Escuro — e a escolha contraria o sistema nos dois sentidos, verificado. `sistema` **não se guarda**: a ausência da chave é a omissão |
| P11.5 | Saber que menus as pessoas usam | should | M | ✅ **construído a 06/10/2026**, e **falta um passo que é do dono** — criar o KV e ligá-lo ao projecto, ver abaixo. Contagem do lado do servidor, sem script no cliente, sem cookie, sem terceiros, e a `/privacidade` mudou no mesmo commit |
| P11.6 | O texto do comentário fica escrito depois de enviar | must | XS | ✅ **feito a 06/10/2026.** Limpa ao enviar, e **só** ao enviar: fechar pelo × ou pelo véu mantém o rascunho, verificado nos três caminhos |
| P11.8 | Um favorito com a forma antiga parte o `/clube` em silêncio | must | S | ✅ **feito a 07/10/2026.** O `ler()` passou a validar a forma de cada favorito e a descartar o que não a tenha — e a **gravar a lista limpa**, senão o inválido ficava no aparelho a ser descartado em cada abertura. Quem tinha um favorito antigo vê o ecrã de escolha em vez de um ecrã vazio, verificado no browser. 6 testes novos. Descoberto a 06/10 ao testar o tour: o `ler()` em `favoritos.svelte.ts` aceita o que está no `localStorage` sem validar a forma. Um favorito sem `competicoes` — guardado por uma versão anterior — faz o `resumir()` rebentar no `flatMap`, e a página fica **sem cartões, sem convite e sem erro à vista**. Validar a forma ao ler e descartar o que não a tiver |
| P11.9 | O ⋮ passa de página a menu | must | S | ✅ **feito a 06/10/2026.** Ver abaixo |
| P11.10 | A política de privacidade tinha ficado desactualizada | must | XS | ✅ **corrigido a 06/10/2026**, no mesmo commit do tema. Ver abaixo |
| P11.11 | Perguntas frequentes | should | S | Pedido a 06/10/2026. **Ainda não há perguntas reais** — as primeiras somos nós a inventar, e isso tem consequências no desenho. Ver abaixo |
| P11.12 | O `dados.yml` aborta se alguém commitar durante a corrida | should | XS | ✅ **feito a 07/10/2026.** `push` com três tentativas e `pull --rebase` entre elas, mais `fetch-depth: 0` no checkout — sem a história, um rebase sobre um clone raso não encontra antepassado comum. O rebase é seguro porque estes ficheiros são gerados e não editados à mão. Medido: o repositório são 2,64 MiB e 137 commits, logo trazer a história toda não custa nada | Apanhado a 06/10/2026, na corrida 37537581781: ela raspou, comitou os dados e o `git push` foi rejeitado porque eu tinha empurrado uma correcção nesse minuto. Abortou **antes** de publicar — falhou do lado seguro, e a ronda seguinte regenerou tudo —, mas perdeu a corrida e os 150 ficheiros daquela ronda. Um `git pull --rebase` antes do `git push`, ou um laço de duas tentativas, resolve-o. O `aovivo.sh` já lida com isto; o `dados.yml` não |
| P11.7 | Segundo site para testes | should | S | ✅ **feito a 07/10/2026**: `.github/workflows/testes.yml`, ramo `testes` → `https://testes.hoquei.pages.dev`. **Não raspa** — publica os dados commitados, porque a raspagem é central e o servidor da associação não paga o nosso ambiente de testes. O contador de utilização fica calado lá, por a ligação ao KV viver no ambiente de *Production*: o tráfego de testes não entra nas contagens reais |

### P11.2 — porque é que um email não deve virar Pull Request

Um Pull Request é código. Um email é um pedido. Abrir um PR a partir de um email seria
implementar, sem revisão, o que um remetente não autenticado escreveu — e o endereço de
suporte está publicado numa página legal, aberto a qualquer pessoa. Email → *issue* é
automatizável e seguro; *issue* → PR é trabalho com um humano a decidir no meio.

### P11.5 — a análise de utilização contra o que prometemos

A `/privacidade` diz, hoje, "sem conta, sem cookies, sem rastreio" e "zero tipos de letra
externos" — foi escrita a partir de uma auditoria ao código, e é verdadeira. Qualquer
contador de cliques por menu quebra isso, e a página teria de mudar **no mesmo commit**.

Três saídas, por ordem do que custa à promessa:

1. **Logs do lado do servidor, agregados por caminho.** O Cloudflare já vê os pedidos; contar
   quantos chegam a `/clube` e a `/competicoes` não acrescenta código no cliente, nem cookie,
   nem terceiro. Não distingue pessoas — e para "que menus se usam" não é preciso.
2. **Cloudflare Web Analytics.** Sem cookies, mas injecta um script de `cloudflareinsights.com`:
   é código de terceiros, e a frase da página deixa de ser verdade.
3. **Contador próprio por evento.** Máximo detalhe, exige servidor e passa a guardar
   comportamento de outras pessoas — o que obriga a reescrever a política a sério.

A recomendação é a 1. Dá a resposta à pergunta que fizeste sem tocar na promessa.

**Correcção de 06/10/2026, e ela muda a conclusão.** Eu disse-lhe que a contagem honesta exigia
um domínio próprio, porque a analítica de tráfego da Cloudflare vive ao nível da zona. Estava
incompleto: **não é preciso domínio nenhum.** Um `functions/_middleware.ts` no projecto Pages
corre **no servidor da Cloudflare** a cada pedido, portanto a contagem pode ser nossa, sem
script no cliente, sem cookie e sem terceiros. Verificado na documentação a 06/10/2026: o plano
gratuito dá 100 000 pedidos/dia partilhados com os Workers, e **os ficheiros estáticos são
grátis e ilimitados** enquanto não invocarem uma Function.

Três coisas a acertar no desenho, e a terceira é a que obriga a trabalho:

1. **Limitar o middleware às navegações.** Nos 548 ficheiros do `/v1` e nos 31 emblemas, uma
   carga fria gastava ~113 invocações em vez de 1.
2. **Onde guardar.** KV no plano gratuito dá 1 000 **escritas**/dia, e é esse o tecto real:
   uma escrita por navegação significa ~1 000 navegações/dia. Para um grupo de testes sobra;
   para os grupos dos clubes, não — aí agrega-se em memória ou passa-se a Durable Objects, que
   é plano pago.
3. **A `/privacidade` muda no mesmo commit.** Hoje ela diz que o alojamento vê o IP e guarda
   registos técnicos, e que *nós* não vemos nada. Passar a contar nós, mesmo só caminhos
   agregados e sem IP nem identificador, faz de nós uma parte que guarda algo sobre as visitas —
   e a página só vale porque é exacta. A frase "sem rastreio" continua verdade: contagens por
   caminho não distinguem pessoas.

Para comparar: a analítica da zona, com domínio próprio, é mais rica e não gasta invocações,
mas no plano gratuito vem com **24 horas de atraso** (documentação da Cloudflare). E a Web
Analytics continua fora: é um *beacon* servido de `static.cloudflareinsights.com`, logo código
de terceiros no telemóvel de quem usa.

### Como ficou, e o que falta fazer à mão (06/10/2026)

**Construído:** `web/functions/_middleware.js` conta no servidor, `web/functions/contagens.js`
lê, `web/static/_routes.json` decide o que invoca a Function e o que é servido direto do CDN.
A `/privacidade` ganhou a secção "A única contagem que fazemos" no mesmo commit, e a linha que
dizia "nem qualquer outra ferramenta de medição ou rastreio" foi reescrita — era a frase que
deixava de ser verdade.

**Contam-se duas coisas, e a razão da segunda foi medida:** contar navegações não chegava. O
nosso *service worker* registra um `NavigationRoute` ligado a `/`, por isso a navegação de
quem já visitou **nunca chega ao servidor**, e dentro da app a navegação é toda do lado do
cliente. Um contador de navegações media visitantes novos, não utilização. O que atravessa
sempre é o `meta.json`, que é `NetworkFirst` e é pedido a cada abertura e a cada ronda — e é
esse o sinal de "há alguém com a app aberta". Conta-se **1 em 10** porque o KV gratuito dá
1 000 escritas/dia e uma janela de jogos com 20 telemóveis abertos duas horas faz ~4 800
pedidos de `meta.json`.

**Verificado localmente** com `wrangler pages dev build --kv CONTAGENS`: 100 pedidos de
`meta.json` deram 9 contados → estimativa 90; as navegações de `/`, `/clube`, `/equipa/…` e
`/jogo/…` foram para as chaves certas; o `/contagens` sem chave e com chave errada responde
404; e — o que mais importava — o *fallback* do SPA continua a servir os links directos
(`/equipa/sub-13/parede-fc-a` devolve HTML) com a Function a correr à frente.

**Um alinhamento obrigatório:** as Functions são lidas da pasta `functions/` relativa ao sítio
de onde o `wrangler` corre. O `dados.yml` corria da raiz e o `scripts/aovivo.sh` corre de
`web/`: sem alinhar os dois, um publicava com contador e o outro sem, e quem publica mais
durante uma janela de jogos é o ciclo ao vivo. O passo do workflow passou a
`workingDirectory: web`.

**O que falta, e é do dono** (dois minutos no painel da Cloudflare, e nada chega aos meus
olhos):

1. Criar um *namespace* KV chamado, por exemplo, `hoquei-contagens`.
2. No projecto Pages `hoquei` → *Settings* → *Bindings*, ligar esse namespace com o nome
   **`CONTAGENS`**, em *Production*.
3. Na mesma página, adicionar a variável **`CHAVE_CONTAGENS`** com uma palavra-passe
   inventada. É ela que abre o `/contagens?chave=…&dias=7`; sem ela, o endereço responde 404
   e não admite que existe.

> **Rodada a 12/10/2026, e a razão é um descuido meu de registar.** A 09/10 o dono colou-me a
> chave na conversa para eu poder confirmar uma leitura, e a partir daí ela passou a existir
> escrita num histórico de sessão em disco. Ele rodou-a no painel e eu nunca vi o valor novo —
> é a forma certa, e é também por isso que recusei a chave do site de testes quando ele a
> ofereceu no dia seguinte.
>
> O que se verifica sem tocar na chave, e foi verificado depois da publicação: o `/consola`
> sem chave devolve a caixa para colar e **não** o 503 de "não tem chave configurada", logo a
> variável está lá; e com uma chave errada devolve "Essa chave não serve", apagando a guardada
> no browser antes de voltar a pedir — que é precisamente o caminho de quem tinha a antiga.
> Se o valor novo é o que ele pensa que é, isso é um clique dele e não se mede daqui.
>
> **O elo fraco fica.** Uma chave estática partilhada não expira, não se revoga a uma pessoa
> só, e basta aparecer escrita num sítio errado. O Cloudflare Access à frente do `/consola`
> tirava-a da equação — entrava-se com o email e não haveria segredo para rodar. Fica dito
> para a segunda vez que esta rotação aborrecer alguém.

Enquanto isso não existir, o middleware é um `next()` e mais nada — foi escrito assim de
propósito, para poder ser publicado antes do KV e não partir o site se o KV desaparecer.

Domínios grátis, a propósito da pergunta: a Cloudflare **não dá** domínios. Vende-os ao preço
de custo, sem margem — um `.com` ronda os 10,50 USD/ano. Os `.tk`/`.ml` do Freenom deixaram de
ser registados; grátis a sério só restam subdomínios de terceiros como `eu.org`, com aprovação
lenta e um nome que ninguém diz ao telefone num pavilhão.

### P11.5 — o pico de 28 e 29/12/2026 era um robô, e os contadores passam a separá-los

A consola disse **995 aparelhos, 940 pela primeira vez** a 29/12; o dono viu *"quase 1000 novas
pessoas"*. Lido na D1 de produção a 30/12: **925 eram `outro`**, todos novos, uma sessão cada,
864 entre a 01:00 e as 04:00, com 1 534 páginas de jogo abertas. A 28/12, às 22:00, uma primeira
leva: 129 `outro` e 100 "computadores" (o normal são 1 a 6). Gente real nos dois dias: os ~70 de
sempre — Android 33 e 37, iPhone 31 e 33. A APL não sentiu nada (77 pedidos a 29/12, o normal):
a app não fala com a fonte, e um robô a percorrê-la também não.

**Não se soube que robô foi.** O `User-Agent` não se guarda, os registos das Pages Functions só se
vêem em directo e as métricas do painel são totais. O perfil é o de um indexador que corre o
JavaScript (cada página uma vez, memória limpa); o `bingbot` encaixa, porque não diz o sistema e
cai em `outro`, mas é hipótese.

**O que mudou a 31/12/2026, a pedido do dono:** o `nomeDoRobo` (`web/src/lib/aparelho.js`) decide
o que é robô — anuncia-se como tal, ou não diz em que sistema corre — e os três contadores
(aparelhos, sessões, ecrãs) deixam-no de fora. As páginas que um robô abre contam-se na tabela
nova `robo`, pelo nome que ele dá a si próprio, e a consola mostra-os por baixo das barras. A
`/privacidade` diz isto no mesmo commit. Os números de 28 e 29/12 ficam como estão na base.

**Cuidados de segurança na Cloudflare, avaliados no mesmo dia:** no `pages.dev` só corre o
Browser Integrity Check, que não se desliga e não trava um indexador bem comportado. WAF, limites
por IP, Bot Fight Mode e o bloqueio de bots de IA são do domínio, e o `pages.dev` não é nosso —
exigem um domínio próprio. O Access fecharia a app a toda a gente. Ficou por decidir o
`robots.txt` contra os crawlers de IA.

**Falta um passo à mão antes de ir a produção:** criar a tabela `robo` na `ok4sticks-dados`
(`dados/esquema.sql`). Na de testes já existe, desde 31/12. Sem ela o código não parte — perde a
linha dos robôs e mais nada.

### P11.9 — o que estava no ⋮, e onde ficou

O ⋮ era um link directo para `/mais`, e `/mais` tinha cinco blocos: ficha técnica dos dados,
aviso de site não oficial, guia, resumo de privacidade e nomes de atletas. Três naturezas
diferentes — uma preferência, uma ficha técnica e duas páginas legais — num ecrã só, porque
tudo o que não tinha casa acabava ali.

Agora o ⋮ abre um menu de cinco linhas em três grupos, escolhidas pelo dono a 06/10/2026:

| Linha | Onde vive |
|---|---|
| Ver o guia outra vez | acção — navega para `/` e arranca o `guia` |
| Dar uma opinião | acção — abre o painel de crítica, agora com o estado em `critica.svelte.ts` |
| Aparência | **dentro do menu**, três botões, sem ecrã próprio |
| Sobre a app e os dados | `/mais`, reduzido a duas secções: os números e o aviso de site não oficial |
| Política de privacidade | `/privacidade` |

Duas coisas que ficaram **de fora** e porquê:

- **Termos de utilização.** A linha existia na proposta e o dono não a escolheu. Fica sem
  página até haver texto — e o texto é decisão dele, não minha.
- **Nomes de atletas.** Tinha linha própria na proposta e não ficou: a `/privacidade` já diz
  o mesmo por extenso, com o compromisso e o endereço. Dois textos a dizer a mesma coisa
  divergem no dia em que um deles mudar, e o resumo em `/mais` foi apagado.

A **lupa não entra no menu**: esconder navegação primária atrás de um menu corta a descoberta
a metade (`docs/04-benchmarking.md`).

Uma consequência a registar: a atribuição à APL passou de um toque para dois — ⋮ → *Sobre a
app e os dados*. O que foi dito à associação é que a aplicação a identifica como fonte, e
continua a identificá-la; o "em todas as páginas" era regra nossa, não promessa.

### P11.10 — a política de privacidade tinha deixado de ser verdade

Ela enumerava **uma** chave em `localStorage`, `hoquei:favoritos:v1`, e o comentário no topo
do ficheiro dizia "uma única chave". Medido a 06/10/2026: eram **duas**. O guia guarda
`guia-visto` desde 06/10 e eu não corrigi a página no mesmo commit — que é exactamente o que
a regra "código e documento no mesmo commit" existe para impedir. O interruptor de tema
trouxe a terceira.

Estão as três na página, cada uma com o que guarda. Fica também anotada a inconsistência que
não corrigi: a chave do guia é `guia-visto` e as outras duas são `hoquei:…:v1`. Renomeá-la
reporia o guia a toda a gente que já o viu — e isso é uma decisão sobre o produto, não uma
arrumação de nomes.

### P11.11 — um FAQ antes de haver perguntas · ✅ feito a 09/10/2026

**Como ficou:** `/ajuda`, treze perguntas em acordeão, e a sexta linha no menu do ⋮ acima de
"Sobre a app e os dados". As perguntas vivem em `web/src/lib/ajuda.ts` — **em dados e não
dentro do componente, para poderem ser testadas.**

O critério de aceitação dizia "as que dependem de coisas que vão mudar dizem onde vive a
verdade — senão o FAQ apodrece sem ninguém notar". Isso passou de intenção a teste, e são
cinco:

* **cada caminho interno de cada resposta é uma rota que existe.** As rotas são lidas do disco
  e não escritas no teste: uma lista copiada para um teste tem o mesmo problema que o teste
  tenta resolver;
* **a resposta da cadência não escreve números.** Diz *como* funciona — "durante um jogo, de
  meio em meio minuto" é a única excepção, e é a frase que um humano precisa — e manda quem a
  lê à hora a sério em `/mais`. O teste recusa um `\d+ segundos` ali;
* o endereço de contacto vem do `contacto.ts` e não escrito à mão;
* dez a quinze perguntas: o limite de cima é a regra do pedido, o de baixo é para não se
  esvaziar sem se dar conta;
* nenhuma repetida, e todas acabam em interrogação.

A resposta nova que não estava na tabela de candidatas: **"num dia sem jogos não vamos buscar
nada"**, que é a regra de 08/10. E a pergunta "o que é que a app sabe sobre mim" fecha a lista
a apontar para a `/privacidade`, em vez de repetir em resumo o que ela diz por extenso — dois
textos a dizer o mesmo divergem no dia em que um deles mudar.

Verificado a 375×812 nos dois temas, com todas as respostas abertas e os quatro destinos de
link confirmados: `/mais`, `/clube`, `/privacidade` e o `mailto:`.

#### O pedido original

O pedido veio com a ressalva certa: não há perguntas feitas, inventamos as primeiras. Vale a
pena, e o risco é conhecido — um FAQ escrito do lado de dentro responde ao que **nós** achamos
que se pergunta, e o sinal de que acertámos ou não só chega das pessoas. Duas regras que saem
daí:

1. **Começar curto.** Dez perguntas, não trinta. Uma lista comprida de perguntas que ninguém
   fez é trabalho a mais e, pior, esconde as três que importam.
2. **Revisitar depois do primeiro grupo de testes** (L7.6/L7.7) e do que chegar pelo botão de
   opinião. O que lá estiver a 06/10/2026 é um ponto de partida, não a versão final.

**Onde vive:** página própria, `/ajuda`, e uma sexta linha no menu do ⋮ (P11.9) — "Perguntas
frequentes", acima de "Sobre a app e os dados". É texto mostrado ao utilizador, logo não toca
no contrato de dados `/v1/...`.

**Critério de aceitação:** a página existe, abre do menu, cada resposta é verdadeira à data e
as que dependem de coisas que vão mudar dizem onde vive a verdade — senão o FAQ apodrece sem
ninguém notar.

As candidatas, com a fonte da resposta já identificada (é o que torna a escrita rápida e
honesta):

| Pergunta | A resposta vem de | Apodrece? |
|---|---|---|
| De quanto em quanto tempo actualiza? | `dados.yml` e o ciclo ao vivo: 30 s durante os jogos, duas horas aos fins de semana, seis nos dias úteis | sim, se a cadência mudar |
| Isto é oficial? | não — `/mais`, secção "Este site não é oficial" | não |
| Porque é que falta um jogo, ou um resultado está errado? | republicamos o que a fonte publica, tal como lá está; o caminho é escrever-nos | não |
| ~~Porque é que a classificação dos Escolares e Benjamins diz "não oficial"?~~ | **a pergunta deixou de fazer sentido a 10/10/2026**: esses escalões passaram a mostrar o Mérito da Formação e nunca tiveram tabela calculada desde então. O `/ajuda` que se construiu já pergunta o que interessa — *"porque é que a classificação dos Escolares e dos Benjamins é tão estranha?"* — e responde com o Artigo 92.º. Corrigido a 18/10/2026; esta linha apodreceu três dias depois de ser escrita, que é exactamente o que o critério de aceitação acima avisava | — |
| Como sigo as minhas equipas, e como as mudo depois? | `O Meu Clube` — o ecrã de escolha de emblemas | não |
| Dá para instalar no telemóvel? | é uma PWA: "Adicionar ao ecrã principal" | não |
| Funciona sem rede? | sim, com o que já foi lido — `/privacidade` descreve a cópia local | não |
| Há notificações? | ainda não; é a Fase 5 e depende da base de dados | **sim** |
| Porque é que aparecem nomes de atletas de formação, e como peço a remoção de um? | `/privacidade`, secção "Nomes de atletas — a parte séria" | não |
| O que são as séries de um campeonato regional? | W5.22 e a vista agregada | não |
| Porque é que o meu clube aparece com o nome estranho ou repetido? | ~~grafias erradas na fonte~~ — remedido a 13/10 e já não acontece; ver B1.13 | não |
| Tem custos ou publicidade? | não tem, nem conta | não |

Ficam **de fora** por agora, e de propósito: qualquer pergunta sobre notificações por clube,
histórico de épocas anteriores ou exportação de dados. Não existem, e um FAQ que explica o
que não há parece um roteiro de promessas.

---

## O regulamento da APL, lido de uma ponta à outra (10/10/2026)

O dono recebeu de um amigo treinador o *Regulamento Geral de Hóquei em Patins da APL, V11
2026*, e pediu que fosse lido na íntegra com atenção à página 93. Duas coisas saíram de lá
que o código fazia de outra maneira — uma porque adivinhávamos, e outra porque eu tinha
avaliado mal o que a fonte publica.

### 1. O desempate das classificações estava errado, e nós sabíamos

O `tabela.py` ordenava por `pontos → diferença de golos → golos marcados → nome`, e o próprio
comentário do módulo dizia, por escrito, que o regulamento "quase de certeza manda ver o
confronto directo primeiro" mas que não havia caso que distinguisse as duas regras. O
Artigo 7.º responde:

| 7.4.1 / 7.5.1 | pontos nos jogos realizados entre as equipas empatadas |
| 7.4.2 / 7.5.2 | diferença de golos nesses mesmos jogos |
| 7.4.3 / 7.5.3 | diferença de golos em toda a fase da prova |
| 7.5.4 | quociente entre as que ainda estão empatadas |
| 7.4.4 / 7.5.5 | quociente geral na fase |

**Golos marcados não é critério nenhum.** Era nosso.

Os pontos 4 (duas equipas) e 5 (três ou mais) parecem regras diferentes e dão a mesma chave
de ordenação: num par, se o confronto directo empata em pontos *e* em diferença, então a
diferença é zero dos dois lados, logo marcaram o mesmo e o quociente entre ambas é 1. O 7.5.4
é vazio num par, e por isso há uma função e não duas.

**A fonte não aplica o Artigo 7.º — medido.** *(Errado na metade de cima — ver "Correcção a
21/11/2026" mais abaixo: ela aplica o confronto directo, com a fase acabada.)* Das 42 tabelas
que a APL publica, duas ordenam
ao contrário do regulamento, e as duas pelo mesmo motivo:

* Torneio de Abertura sub-17, série C: AD OEIRAS B (12-6, racio 2.00) à frente de CD PAÇO
  ARCOS B (10-4, racio 2.50). Empatam em pontos, o confronto directo foi 4-4 e a diferença é
  +6 para ambas; pelo 7.4.4 decide o quociente, e o melhor é o do Paço de Arcos.
* Campeonato regional sub-17, série F: HC PORTIMÃO (4-3, 1.33) à frente de HC VASCO GAMA
  (3-2, 1.50).

Nos dois casos a fonte põe primeiro quem marcou mais golos — e publica, na coluna ao lado, o
rácio que a contradiz. Por isso o módulo tem duas ordens: a do regulamento, para as tabelas
que **nós** publicamos (onde a APL não publica nenhuma, e a regra que vale é a escrita), e
`_como_a_fonte`, que só o teste de reprodução usa, para continuar a provar que a nossa
**contagem** bate certo com as 42 tabelas dela.

### A armadilha: o confronto directo é um critério de fim de fase

O Artigo 7.º 4 abre com "no caso de empate pontual entre duas equipas **no final de qualquer
fase**". Ignorei essa frase na primeira implementação e os dados apanharam-me logo: com a
época em duas jornadas, aplicar a mini-tabela a meio da fase **tirava o CD BOLIQUEIME do 1.º
para o 3.º lugar da série F com 12-0 de diferença**, só porque ainda não tinha jogado com os
outros três empatados, enquanto o HC VASCO GAMA subia a 1.º por ter ganho a um deles. Três
das quatro divergências que a primeira versão produzia eram isto, e não o regulamento.

A regra ficou: a mini-tabela só conta quando **todos os pares** do grupo empatado já jogaram
entre si. Enquanto faltar um jogo, o critério não é determinável e a ordem cai para a
diferença de golos na fase — que é também o que a fonte mostra. Com a condição, as
divergências passaram de quatro para duas, e as duas que ficaram são a diferença real entre
golos marcados e quociente.

### Correcção a 21/11/2026: a fonte aplica o confronto directo, e nós aplicávamo-lo cedo

O teste de reprodução partiu-se com a série A de sub-13, que acabou a 21/11: o SC TORRES e a
APAC TOJAL com 9 pontos, -96 e -68 de diferença, e a APL com o Torres à frente. O confronto
directo foi 4-5 e 3-1 — três pontos para cada um e +1 para o Torres. **A fonte aplicou o
confronto directo**, coisa que esta secção dizia que ela não fazia. As contagens das 49
tabelas (42 da APL e, na cópia local, 7 da FPP) batiam todas; só a posição divergia, por isso
o parser estava inocente.

E a nossa condição para o aplicar estava errada. "Todos os pares jogados" era um atalho para
"no final de qualquer fase", e a série B de sub-15 separou-os no mesmo dia: o PAREDE FC e a
UD VILAFRANQUENSE A empatados a 10 pontos, as duas mãos jogadas entre eles (vantagem do
Vilafranquense), a última jornada por jogar — e a fonte com o Parede à frente, pela diferença
geral. Medido nas 49 tabelas, a ordem da fonte com cada condição: nunca, falha 1; pares
jogados uma vez, falha 3; todos os jogos entre elas jogados, falha 1; **fase acabada, falha
0** — que é o texto do 7.4.

Mudou no `tabela.py`: o confronto directo só conta com a fase acabada, nas duas ordens, e a
`_como_a_fonte` passou a tê-lo. A diferença entre a APL e o regulamento ficou reduzida ao
último critério, golos marcados contra quociente. O teste que conta as tabelas onde as duas
regras discordam passou a contar só as da APL: medir as da FPP contra o regulamento da APL não
mede nada, e o da FPP não foi lido. **Sobra por medir:** um empate de três ou mais numa fase
acabada, e o que a fonte faz entre diferença de golos e golos marcados *dentro* do confronto
(o caso de sub-13 não os separa — +1 e 7 contra 6).

### 2. O Mérito da Formação é computável — eu disse que não era, e enganei-me

O Artigo 92.º (páginas 92 e 93) pontua os clubes dos Encontros Distritais de Escolares e
Benjamins por coisas que não são o resultado: +1 por cada atleta que participa, +3 a quem
marca mais golos, +1 pela equipa completa (2 GR e 8 JC); e tira pontos por apresentar menos
de 8 atletas, por levar um só guarda-redes, e por pôr um atleta a fazer três meias partes
(-1, ou -3 numa equipa com mais de 8) ou as quatro (-4).

**Eu disse ao dono que isto não era calculável**, porque a participação por período vivia na
"Folha de Controlo de Jogo" em papel. Ele corrigiu-me, apontando a tab do boletim na própria
ficha de jogo. Tinha razão, e a avaliação estava errada em dois sítios ao mesmo tempo:

* a grelha `5I` do `#acta` marca com um `X` as meias partes em que cada atleta entrou;
* esse `#acta` vem **dentro do HTML que já descarregamos** em cada ficha — o `partido.asp`
  redirecciona para o `partido2.asp` e o cliente segue redireccionamentos. São 47 KB por
  jogo que estávamos a deitar fora.

**Custo de passar a usá-lo: zero pedidos novos.** A única despesa foi única e medida: 27
pedidos, um por cada jogo já disputado nas oito provas, para preencher a chave `merito` nas
fichas que já estavam em cache. Pedir o campo em todas as provas custaria 260 — o Artigo 92.º
não se aplica aos outros escalões, e o `vale_merito` é quem evita isso.

Das 27 fichas, 26 tinham boletim. A que falta (FSE/AJ SALESIANA B–CACO B) aparece contada no
ficheiro da prova como `jogos_sem_boletim`, e a app di-lo por extenso em vez de calar.

**"Sem boletim" era muitas vezes "ainda sem boletim", e nós só olhávamos uma vez.** Apanhado
pelo dono a 27/10/2026: a app dizia que o APAC Tojal–Sporting de Benjamins (jogo 10067, 17/10)
não tinha boletim, e a APL tinha-o. A ficha guardou-se às 16:19 UTC, minutos depois do fim e
antes de a mesa o anexar, e o crawl incremental não a voltou a pedir: a chave existia e o
resultado batia. Medido no mesmo dia: dos 479 jogos terminados, 12 estavam assim, e **11 já
tinham boletim** na APL — três deles com Mérito, que faltava nas tabelas. Os outros campos
batem todos nos 479 (golos da cronologia contra o resultado, fim de jogo, jogadores,
resultado final do boletim), por isso o buraco era só este.

Desde então a ronda das 00:30 volta a pedir, uma vez por dia e durante 30 dias, os jogos
terminados guardados sem boletim — o `--rever-boletins`, ver `_boletim_por_chegar` no
`cli.py`. Custa um pedido por jogo destes por dia; o que nunca chega (o 9965, de 27/09) custa
30 e depois deixa-se.

### Porque é que a grelha por criança nunca era publicada — e passou a ser

**Desde 07/11/2026 é publicada, na tabela do separador Equipas** (`em_pista.py`), por decisão do
dono nesse dia: *"isto não é assunto. Já estamos a colocar os nomes de todos os atletas
noutros menus, e portanto este não será um novo problema"*. O que está abaixo é o raciocínio de
antes, e continua a valer para o Mérito, que publica só o agregado da equipa. A licença nunca
sai, e a verificação de produção falha se aparecer.

Ela diz que período é que o filho de alguém jogou. O `parsers/participacao.py` lê-a, o
`merito.py` agrega-a ao nível da equipa, e **mais nada sai**. Três testes guardam a linha: dois
no `test_privacidade.py` do raspador e um no `merito.test.ts` da app, que percorre os
ficheiros publicados e falha se algum trouxer `periodos`, `numero` ou `licenca`.

A amostra de testes obrigou a mudar o `anonimizar_ficha.py`: ele **removia** o `#acta` por ser
o bloco com mais dados pessoais, e agora anonimiza-o em vez de o cortar. Cortar protegia os
dados e apagava a estrutura; trocar os trinta nomes por pseudónimos protege os dados e guarda
a estrutura, que é o que um parser precisa de ter debaixo dos pés. Ganhou também um
`--de-ficheiro`, para regerar uma amostra **sem** ir outra vez ao servidor da associação.

### A aproximação que fica, dita à vista

**O 4.1.7 não é aplicado.** São -6 pontos e a perda das bonificações por um atleta fazer um
só período, "excepto em caso de lesão ou situação impeditiva comprovada pelo árbitro" — e
essa comprovação é texto escrito no boletim em papel. Detectamos o caso, marcamo-lo como
por confirmar, e **não descontamos**: penalizar uma equipa que levou um miúdo ao hospital
seria pior do que uma tabela incompleta. Nos 26 jogos lidos não houve nenhum caso.

~~**Os cartões a não atletas (4.2) ficam de fora.** As colunas de disciplina do boletim são
dos atletas; as do banco não existem na grelha.~~ **Errado, e corrigido a 12/10/2026** — ver
a secção B9.33 mais abaixo. As linhas de banco do boletim têm as seis colunas de disciplina,
com `a.c.` e `dir.` separadas, que é exactamente a diferença entre -4 e -6.

E duas leituras literais que podem vir a ser discutidas: o 4.1.4 e o 4.1.5 **somam-se** numa
equipa com mais de 8 atletas (três seguidas são também três, -1 e -2, -3 ao todo), e quem faz
as quatro meias partes fica de fora do 4.1.3/4.1.5 por ter regra própria, mais pesada, no
4.1.6.

### O que as tabelas mostram, e a pergunta que fica para o dono

A conta funciona e os números são coerentes — um jogo bem corrido dá 11 a quem perde e 14 a
quem ganha, e a diferença entre as duas é exactamente os 3 pontos dos golos. Mas há equipas a
aparecer com pontuação negativa: o SPORTING CP dos Benjamins fez -11 num jogo por ter levado
6 atletas, quatro dos quais tiveram de fazer as quatro meias partes (-16). Não é um erro de
cálculo: é o Artigo 92.º a funcionar exactamente como foi escrito, porque com 6 atletas e 5
em pista é aritmeticamente impossível cumprir o rodízio.

**Isto é uma tabela pública, não oficial, que pode expor clubes.** A decisão de a mostrar é do
dono, e o interruptor é a aba: sem ela, tudo o resto fica igual.

### Onde ficou

| | |
|---|---|
| `scraper/src/hoquei/parsers/participacao.py` | lê a grelha `5I`; nada do que sai daqui é publicado |
| `scraper/src/hoquei/merito.py` | o Artigo 92.º, com as regras citadas artigo a artigo |
| `scraper/src/hoquei/tabela.py` | `_ordenar` (Artigo 7.º) e `_como_a_fonte` (só para o teste) |
| `web/static/v1/.../merito/<id>.json` | ficheiro novo, um por prova — não uma chave no `comp/` |
| `web/src/lib/TabelaMerito.svelte` | a tabela; o chapéu e a legenda são componentes à parte |
| `docs/09-regulamento-apl.md` | os artigos que o código cita, para não ser preciso abrir o PDF |

Testes: 243 no raspador (eram 188) e 172 na app (eram 161).

## As sugestões passam a virar registos sozinhas (13/10/2026)

O dono: *"porque é que não escreve diretamente na nossa BD D1 que já temos em Cloudflare e
depois temos um processo diário que vai verificar se existem novas entradas. Caso existam, então
liga-se ao Github para fazer este registo"*.

### Porque é que a proposta dele ganhou à minha

Eu tinha proposto **Cloudflare Email Workers**: um endereço que executa um Worker ao receber uma
mensagem. Funciona, mas exigia **comprar um domínio** — o Email Routing está ligado a uma zona,
e o `hoquei.pages.dev` é da Cloudflare — e exigia meter um token da GitHub dentro de um segredo
da Cloudflare.

A dele não precisa de nenhuma das duas coisas: a D1 já existe com ligação em Production, o
`/contar` já é uma Function que lhe escreve, e um GitHub Action já sabe criar registos. **Zero
credenciais novas no caminho de escrita.** É melhor, e por uma razão estrutural e não de gosto.

### Registos e não ramos, que era a pergunta a analisar

Registos. Um ramo sem commits não é nada — um ramo é trabalho a decorrer, e quarenta ramos
vazios contrariam o que este projecto mediu hoje sobre ramos de vida curta. Um registo tem
etiqueta, data, estado e fio de conversa. O ramo e o PR vêm depois, quando a sugestão virar
trabalho, e o merge fecha o registo.

### O que isto custou, e é a parte que exige cuidado

**O cabeçalho do `Feedback.svelte` argumentava contra isto, escrito por mim há dias:** *"não há
servidor nem recolha... pôr aqui uma caixa que grava texto noutro sítio obrigaria a mudar essa
página e a passar a guardar coisas de outras pessoas, e não vale a pena para uma funcionalidade
que sai daqui a umas semanas"*.

Não era um princípio, era uma conta — e o pedido do dono mudou os dois termos dela. Pediu um
processo automático, e com isso **o botão deixou de ser temporário**: o interruptor
`RECOLHER_FEEDBACK` passou de `ate: 2026-11-30` a permanente, porque alimentar um pipeline diário
a partir de um botão marcado para sair não faz sentido.

E o que a escolha antiga protegia tem de voltar de outra forma. **É a primeira tabela deste
projecto com texto de outras pessoas**, e daí três obrigações que não são opcionais:

| | |
|---|---|
| a política de privacidade enumera a tabela | o que fica, o que não fica, 180 dias, e como pedir que desapareça |
| a caixa avisa **antes** de a pessoa escrever | *"Guardamos o que escreveres, com o ecrã e a versão… Não guardamos quem és"* |
| apaga-se a pedido | a mesma promessa dos nomes de atletas, e no mesmo endereço |

E há um teste novo: **se a Function existir e a página não a descrever, o teste falha.** Os
testes antigos varriam as chaves do `localStorage`; esta é outra coisa — dados de alguém que não
o próprio aparelho —, e ao contrário de uma chave esquecida não é uma imprecisão, é guardar
texto de pessoas sem lhes dizer. Verificado a tirar o "180 dias" da página.

### Privado, e é uma porta de sentido único

As sugestões vão para um repositório **privado**. Um privado pode passar a público quando se
quiser; o que foi publicado **não se despublica**. São palavras de outras pessoas — uma sugestão
escrita em privado não pode virar uma página na Internet com o nome de um pai ou o clube do
filho. Quando virar trabalho, o registo público descreve a alteração pelas **nossas** palavras.

### O email fica, e para outra coisa

Uma sugestão não precisa de resposta, precisa de ser registada; uma dúvida precisa de resposta.
O `info.ok4sticks@gmail.com` continua a ser o caminho de quem quer falar com uma pessoa — e tem
de continuar, porque é lá que a política de privacidade promete responder a quem queira um nome
removido. O `mailto:` fica também como **segunda via**: se o envio falhar, a caixa abre o email
com o texto já escrito e nada se perde.

### A defesa é fraca de propósito

Sem identificador não há limite por pessoa. Há um tecto diário **global** (200) e um limite de
tamanho (2000 caracteres), mais uma armadilha anti-robô. É mais grosseiro e protege menos — um
abusador gasta o tecto do dia —, mas a alternativa era guardar quem é cada um, ainda que por
*hash*, e isso é precisamente o que a página diz que não fazemos.

### Duas coisas que o ensaio local apanhou, e uma delas custava sugestões

**1 · O `CREATE TABLE IF NOT EXISTS` não é uma migração.** Acrescentei a coluna `ramo` ao
`CREATE`, corri outra vez contra a D1 local que já tinha a tabela da tentativa anterior, e o
`INSERT` falhou com `no such column: ramo` — **503, e a sugestão perdida**. A tabela de produção
ainda não existia, por isso esta vez não custou nada; da próxima coluna custava. Ficou o
`COLUNAS_ACRESCENTADAS`: cada coluna que nasça depois da primeira versão leva um `ALTER TABLE`
que se tenta sempre e cujo erro se ignora. Verificado a correr contra a tabela antiga: 204, e a
coluna apareceu.

**2 · A coluna `ramo`, que nasceu de o dono querer testar primeiro em `testes`.** O site de
testes é o ambiente de Preview e **não tinha ligação à D1** — foi decisão dele hoje de manhã, e
na altura era sobre contar quem bate à porta. Para a caixa, a ligação é o que faz guardar. Se ele
a ligasse, os ensaios dele cairiam na mesma tabela das sugestões reais e virariam registos a par
delas. A coluna diz de que site veio; o `sugestoes.yml` só arquiva onde ela é `NULL`, e o tecto
diário também só conta essas.

**Não é um identificador de pessoa, é de ambiente**: diz qual é o nosso site, não quem escreveu.
Por isso não mexe na promessa da política de privacidade.

**E ao fim da tarde deixou de ser o que separa os dois ambientes** — ver a secção seguinte. Com
uma base de dados só para testes, um ensaio não tem por onde chegar à tabela de produção: a
separação passou a ser a base, não a coluna. A coluna fica como rede, e isso é uma despromoção
que tinha de ficar escrita: quem ler isto daqui a um mês não pode achar que é ela que garante a
separação, porque não é. Rede de quê, concretamente: de alguém apontar o Preview à base de
produção por engano no painel — que é configuração que o repositório não vê e nenhum teste
apanha. Custa uma coluna e um `ALTER TABLE` que já existe.

### O que ficou verificado, e o que não

Verifiquei a Function **ponta a ponta localmente**, com `wrangler pages dev` e uma D1 local: a
tabela é criada, uma sugestão válida devolve 204 e a linha entra com os acentos intactos, e as
quatro recusas — vazia, gigante, armadilha preenchida, corpo que não é JSON — devolvem 400. E no
browser, a 375px, o caminho de falha: sem ligação à base de dados a caixa mostra *"Não deu para
enviar daqui. Manda por email — já vai escrito"* e **o texto fica lá**.

**O que não está verificado:** o `sugestoes.yml` nunca correu. Falta-lhe o repositório privado e
um segredo `TOKEN_SUGESTOES`, e o `CLOUDFLARE_API_TOKEN` que já existe pode precisar de âmbito
de D1 — até hoje só publicava no Pages. A corrida diz qual das peças falta: as sugestões ficam na
D1 à espera e nada se perde entretanto.

E havia uma terceira razão, maior do que as outras duas, encontrada a 14/10 ao tentar dispará-lo
à mão: **a GitHub só conhece workflows do ramo por omissão.** Com o `sugestoes.yml` num ramo, o
`gh workflow run` responde `HTTP 404: workflow not found on the default branch`, e o `schedule`
também não existe. Não havia forma nenhuma de o correr antes de o PR ser junto.

~~Testei a geração do título e do corpo à mão, com aspas, acentos e mudanças de linha.~~ **Isso
era deixar a verificação de fora do que se publica** — uma coisa que corre todos os dias às 07:20
e que, na vez em que partir, parte sozinha, de madrugada, sobre o texto de outra pessoa. Saiu do
YAML para o `scripts/sugestao_para_registo.mjs`, com treze testes: ver a secção
"Dois defeitos que só se viam a correr o processo" mais abaixo.

## Dois defeitos que só se viam a correr o processo (14/10/2026)

O dono: *"e já temos o teste de quando é criado uma sugestão, a mesma é criada de forma
automática num processo diário no issues do github?"*. Não tínhamos, e ao ir ver porquê
apareceram dois defeitos — nenhum deles no código que grava, que esse estava verificado.

### 1 · Um erro de leitura contava-se como zero sugestões

O passo que lê a D1 mandava o `wrangler` escrever para um ficheiro e seguia se o ficheiro não
estivesse vazio. **Medido contra a base de produção**, onde a tabela `sugestao` ainda não
existia: o wrangler escreve no stdout um objecto de erro e sai com código diferente de zero —

    { "error": { "text": "A request to the Cloudflare API … failed.",
                 "notes": [{ "text": "no such table: sugestao: SQLITE_ERROR [code: 7500]" }] } }

— o ficheiro **não** fica vazio, o guarda deixava passar, e o `?? []` do `node` dava zero linhas.
A corrida dizia *"0 sugestões por arquivar"*, verde, a afirmar que não havia nada quando o que
houve foi uma falha. É a mesma classe dos avisos que não fechavam: **não se perdem dados,
perde-se o sinal** — e um número que mente ensina a não olhar para ele.

Agora distingue-se, e **falhar é deliberado**. Um `::warning::` aparece no resumo da corrida e
não notifica ninguém; seria trocar um número que mente por um aviso que ninguém vê, num processo
que corre uma vez por dia e cuja avaria só se notaria quando alguém estranhasse não haver
registos nenhuns. A GitHub avisa o dono quando um workflow agendado falha, e é esse o canal.
Falhar não perde nada: as sugestões ficam com `issue IS NULL` e a corrida seguinte apanha-as.

A excepção é continuar a ser um aviso: **faltarem os segredos**. Isso não é uma avaria, é uma
montagem por acabar, e falhar todos os dias por causa dela era o mesmo erro ao contrário.

### 2 · A geração do registo estava testada "à mão"

Eram três `node -e` dentro do YAML, e eu tinha escrito aqui que os testara à mão com aspas,
acentos e mudanças de linha. Para código que corre todos os dias às 07:20, sobre o texto de
outra pessoa, isso é deixar a verificação fora do que se publica.

Saiu para `scripts/sugestao_para_registo.mjs`, com treze testes. O formato do registo não mudou —
não vale a pena ter duas formas no mesmo arquivo. O que mudou foi uma coisa pequena que ninguém
tinha visto porque **isto nunca chegou a correr**: o título cortava aos 57 e somava `…`, dando 58
caracteres com um limite anunciado de 60. As reticências são um caracter, não três.

E ficou coberto o caso que perderia uma sugestão para sempre: um texto só com espaços dava título
vazio, o GitHub recusa uma issue sem título, e a linha ficava na D1 com `issue IS NULL` a tentar
outra vez todos os dias. Agora dá `Sugestão sem texto (12)`.

O ciclo do YAML passou a ler **ids**, um por linha, e nunca JSON — o texto da pessoa não chega a
passar pelo shell. Era a mesma preocupação de antes, resolvida de forma mais simples.

### O que continua por verificar

A criação da issue em si, e o `UPDATE sugestao SET issue = …`. Precisam do repositório privado e
do `TOKEN_SUGESTOES`, e não há como os simular sem criar registos reais num sítio real. A CLI foi
corrida contra as quatro sugestões verdadeiras do site de testes e contra a resposta de erro de
produção: imprime os quatro ids e escreve os quatro corpos no primeiro caso, e no segundo imprime
a razão e sai com 1.

## Duas bases de dados, para os dois ambientes serem o mesmo (13/10/2026)

*"eu quero garantir que os dois ambientes estão iguais. mas para isso temos de criar uma nova BD
D1 que seja só para testes"*. Criada nesse dia: `ok4sticks-dados-testes`, em WEUR, construída com
o `dados/esquema.sql` — o mesmo ficheiro que construiu a de produção, que é precisamente o que
faz as duas serem iguais sem ninguém as comparar à mão.

Confirmado a perguntar às duas o que têm dentro: produção tem `aparelho`, `entrada_hora`,
`estado`, `observacao`, `pedido_fonte`, `porta`, `visita` e o índice do `observacao`; a de testes
tem o mesmo mais o `sugestao` e o seu índice — porque a caixa de sugestões ainda só existe em
`testes`. Quando o PR for a produção, a Function cria lá a tabela na primeira escrita.

### O que isto resolve

O site de testes diferia de produção em mais do que o código: metade das Functions respondia 503
lá, porque não havia `DADOS` nenhum no ambiente de Preview. Testar nele era testar meia app. Isto
é a terceira peça da mesma ideia — depois de haver **um só** site de testes, e de ele ler os
dados de produção em vez de uma cópia commitada.

### A consequência que não era óbvia: a porta muda de base

A tabela `porta` conta quem bate no endereço de um site de ramo. A porta **só existe em sites de
ramo**, os sites de ramo **são** o ambiente de Preview, e o Preview está agora ligado à base de
testes. Logo estas linhas passam a nascer lá, e na base de produção a tabela fica vazia para
sempre.

Isto não se vê a olhar para o código da Function — ela escreve em `env.DADOS` e não sabe qual é.
Vê-se a seguir o caminho: `_middleware.js` → `env.DADOS` → a ligação do painel. E depois
mede-se, que é o que fecha a questão: uma navegação a `testes.hoquei.pages.dev` com `User-Agent`
de iPhone, logo a seguir à ligação estar feita, deixou `testes/aviso=1` na base de testes e
**zero** na de produção. Apaguei a linha a seguir — uma visita minha a confirmar que a porta
está de pé não é uma pessoa perdida, e deixá-la lá respondia a outra pergunta. O
`scripts/quem-bate.sh` perguntava à base de produção e passaria a responder *"Nada registado"*
para sempre, com uma mensagem a dizer que faltava ligar o `DADOS` ao `ok4sticks-dados` em
Preview — conselho que se tornou errado no momento em que esta decisão foi tomada. Corrigido no
mesmo commit: pergunta à base de testes, e a mensagem de zero linhas passa a dar uma forma de
separar as duas leituras (abrir o site de testes e ver se a caixa de sugestões consegue enviar).

### O que é do painel e o que é do repositório

A ligação `DADOS` → base é **configuração do painel de Pages**, por ambiente. Nada no repositório
a controla e nenhum teste a confirma. O que o repositório tem é uma forma de **perguntar ao site
publicado**: o `scripts/verificar_producao.py` manda um corpo que a caixa de sugestões deve
recusar com 400, e um 503 em vez disso quer dizer que não há base de dados naquele ambiente. É
assim que se sabe, de fora, se a ligação está feita.

## E voltou a acontecer uma hora depois, sem ninguém publicar (13/10/2026)

O dono, às 19h: *"estou outra vez sem consola"*. E isto derruba a premissa com que eu tinha
escrito a verificação de ontem.

### O que se mediu

A verificação nova passou nas publicações das **17:43** e das **18:03**, verde das duas vezes. A
ronda das **18:09 saltou a publicação** — terça sem jogos, o `vale_pedir` parou-a. Não houve mais
nenhuma. E por volta das 19h produção estava outra vez a servir só os ficheiros estáticos: as
Functions em baixo, os links directos a dar 404, e o `/v1/*` de volta à cache por omissão de sete
dias.

**Produção degradou-se sozinha, em menos de uma hora, sem ninguém publicar.** Ontem eu tinha
atribuído a avaria à publicação das 23:42; estava errado — ou, no mínimo, não era a causa.

E já se sabia uma coisa que o confirma: com produção em baixo, o **alias daquela mesma
publicação** servia tudo corretamente, no mesmo minuto e do mesmo cliente. Mesmo deployment,
mesmo nó de Lisboa, anfitriões diferentes, comportamentos diferentes. É a configuração do
anfitrião `hoquei.pages.dev` que se perde, e uma publicação nova repõe-na. **Nada no nosso
repositório controla isso.**

Contexto de fora, e não é prova: a página de estado da Cloudflare tem um incidente maior entre
as 16:39 e as 17:07 UTC de 13/10 — *"increased errors across Cloudflare services"* — e um
incidente aberto nos Workers desde as 15:18. Coincide com a primeira descoberta, mas a segunda
avaria apareceu depois de o incidente maior ter fechado. Fica registado como contexto, não como
causa: **a causa não a consigo determinar de fora.**

### A causa, encontrada — e eu ajudei a provocá-la

Às 18:44 a vigia disse "sã". Às **18:45:44**, oitenta segundos depois, estava em baixo. Depois
50 pedidos seguidos ao `/contar`, todos 404: não é intermitente, flipou e ficou.

Oitenta segundos não é "degrada-se com o tempo" — é um limite a ser atingido. E a documentação
da Cloudflare diz exactamente isto: no plano grátis, **os pedidos às Pages Functions contam para
os 100 000 por dia da conta Workers**, com reposição à meia-noite UTC, e o modo por omissão é
**"fail open"** — esgotado o limite, a Function é ignorada e o tráfego vai para os ficheiros
estáticos. Pedidos a ficheiros estáticos são gratuitos e ilimitados.

Todos os sintomas encaixam: sem Functions, o `/consola` e o `/contar` ficam sem ninguém a
responder, e o encaminhamento do site muda de camada.

**E o nosso `_routes.json` dizia `include: ["/*"]`.** Ou seja, **cada pedido ao site invocava o
middleware**: cada página, e cada sondagem de dados de cada telemóvel — de 5 em 5 minutos com a
app aberta, de 30 em 30 segundos durante os jogos. Mais o observador, mais o relógio a ler a
agenda e o `meta.json` de dez em dez minutos. Mais, hoje, as **centenas de pedidos que eu próprio
fiz** a diagnosticar e a medir a cache. É plausível que tenha sido eu a empurrar a conta por cima
do limite — e a avaria de ontem, 18 horas, caiu no mesmo dia UTC em que eu andei a testar a porta
dos ramos.

**Não está provado**, e digo-o: o que a documentação dá é um mecanismo que explica todos os
sintomas, e o que eu tenho é a coincidência do tempo. **O que prova é o painel**, que eu não vejo
e o dono vê: *Workers & Pages → uso*, os pedidos do dia contra as 100 000.

### A correcção, que é boa mesmo que a causa seja outra

O `/v1/*` passou para o `exclude` do `_routes.json`. É o caminho mais pedido do site com enorme
distância, e **não tem nada para decidir**: são ficheiros. Encaminhar o contrato de dados por um
Worker para contar visitas é pagar com a resiliência do site inteiro um número que se pode obter
de outra forma.

**O que custou:** o contador de "aberturas", que amostrava 1 em 10 dos pedidos ao `meta.json`. A
consola mostrará `aberturas` a zero nos dias novos; o histórico fica. **Volta pelo lado do
cliente** — é ele que já decide quando avisa o `/contar`, uma vez por dia — e isso fica como o
próximo item, pequeno.

E há um teste que recusa tirar o `/v1/*` do `exclude`, verificado a pôr o defeito de propósito.
Voltar a pôr os dados nas Functions é uma linha, e o sintoma demora horas a aparecer.

### A lição, e é sobre a correcção de ontem e não sobre a avaria

**Uma verificação que só corre quando publicamos nunca apanha uma avaria que aparece sem
publicação.** E num dia sem jogos não publicamos durante 24 horas. É por isso que a avaria de
12/10 durou 18 horas e que a de hoje foi descoberta pelo dono — **duas vezes seguidas, as duas
por ele e nenhuma por nós.**

Daí o `saude.yml`: a mesma verificação, de quinze em quinze minutos, com o aviso pelo registo
com etiqueta `ronda`. Seis pedidos ao nosso próprio CDN por corrida, zero à APL.

Quinze minutos e não um: o que se quer apanhar já durou 18 horas, e afinar para o minuto era
precisão a mais para o problema e ruído a mais no histórico. E fica na GitHub e não no
`worker/relogio` — que seria o sítio mais fiável, porque o agendador da GitHub é fraco a
intervalos curtos — porque mover a verificação para lá obrigava a reescrevê-la em JavaScript e a
ter duas versões da mesma regra. Para uma vigia de quinze minutos, uma corrida saltada apanha-se
na seguinte. Se um dia não bastar, o relógio é o sítio.

### O que a vigia **não** faz, e é uma decisão e não um esquecimento

Não publica sozinha. Sabe-se que uma publicação nova resolve, e é tentador mandá-la daqui — mas
a regra deste projecto é que nada se publica sem o dono pedir, e uma vigia a publicar sozinha é
exactamente isso. Abre o registo e espera.

**Fica como decisão dele:** autorizar a vigia a republicar sozinha quando a verificação falhar
duas vezes seguidas, no máximo uma vez por hora. Custa zero pedidos à APL e tira a avaria do ar
em quinze minutos em vez de esperar que alguém olhe. O argumento contra é o precedente: uma
máquina com autorização para publicar.

## Produção servia só os estáticos e ninguém deu por ela em 18 horas (12–13/10/2026)

O dono, ao fim da tarde de terça: *"ficámos sem consola"*.

### O que estava mal, e a consola era a menor das três

A publicação da ronda de fecho de 12/10 às 23:42 UTC **enviou tudo**: o log do `wrangler` diz,
por extenso, `Uploading Functions bundle`, `Uploading _headers`, `Uploading _redirects`. E o
alias daquela publicação — `a3189e4e.hoquei.pages.dev` — servia as três coisas corretamente.
Mas o `hoquei.pages.dev` servia **só os ficheiros estáticos**:

| | produção | o alias da mesma publicação |
|---|---|---|
| `/consola` | 404, 0 bytes | 200 |
| `/contar` | 404 | 204 |
| `/jogo/123` e qualquer link directo | 404 | 200 |
| `meta.json` | `public, s-maxage=604800` | `public, max-age=20, stale-while-revalidate=600` |

Três avarias, não uma. **E a terceira é a que importa.** Sem o `_headers`, todo o `/v1/*` passou
a ser servido com a cache por omissão da Cloudflare: **sete dias** em vez dos nossos 20
segundos. Naquele dia não havia jogos e não se perdeu nada. Num sábado, os resultados ao vivo
ficavam congelados na borda durante uma semana — e **ninguém daria por ela a olhar para a app**,
porque a app mostrava números, só que os de antes. Era a pior falha que este projecto já teve.

Duração: cerca de 18 horas, das 23:42 às 17:45.

### Não foi o nosso código, e verifiquei

Aquela foi a primeira publicação a levar o plugin do `/versao.json`, escrito horas antes, por
isso tive de considerar que fosse meu. **O mesmo build, republicado sem uma linha de diferença,
serve tudo corretamente** — e o alias da publicação estragada funcionou o tempo todo. Mesmas
entradas, resultado diferente: é o *rollout* da Cloudflare e não o que construímos. De fora não
se prova melhor do que isto.

A correcção foi uma publicação nova com `so_publicar`, zero pedidos à APL.

### Uma publicação nova limpa a cache da borda — em minutos, não instantaneamente

O dono pediu-me para o testar, e fez bem: eu tinha-lhe dito, duas vezes, que no sábado *"os
resultados ficavam congelados na borda durante uma semana"*. **Afirmei-o com mais certeza do
que tinha, e o ensaio mostrou que estava errado — mas também mostrou que a minha primeira
correcção estava optimista.**

O ensaio, no site de testes: um ficheiro servido com `Cache-Control: public, s-maxage=604800`
— os mesmos sete dias que a Cloudflare pôs no `/v1/*` quando o nosso `_headers` deixou de ser
aplicado —, lido várias vezes do nó de Lisboa, e depois publicado outra vez com conteúdo
diferente. Duas medições:

| publicação | quando apareceu o conteúdo novo |
|---|---|
| 1.ª | **41 segundos** depois de empurrar |
| 2.ª | entre **3 e 6 minutos** |

Na segunda fiz 15 leituras seguidas, todas com o conteúdo velho, e concluí por um momento que a
publicação **não** limpava — ia escrever isso. Estava a medir dentro da janela: minutos depois,
o mesmo endereço servia o novo. **Duas conclusões erradas seguidas no mesmo ensaio**, a primeira
por exagero e a segunda por impaciência.

**O que fica medido:** uma publicação refresca a cache partilhada, com um atraso de segundos a
poucos minutos, mesmo com um cabeçalho de sete dias. Não é instantâneo e não é uma semana.

O que **não** fica estabelecido: o mecanismo, e se um caminho **apagado** chega a ser refrescado
— substituí o ficheiro antes de descobrir. Enquanto ele esteve apagado, a borda continuou a
servi-lo, e com uma query diferente o mesmo caminho já devolvia a app. Fica como pergunta aberta
e com uma consequência prática a lembrar: **apagar um ficheiro publicado não o tira logo do ar.**

(Tentei primeiro medir pelo cabeçalho `age` e não dá: em estado saudável a Cloudflare não o manda
nestas respostas — quatro leituras de um emblema com cache de um ano, 45 s de intervalo, nenhuma
com `age`. Daí medir conteúdo e não cabeçalhos. O `age: 58268` que vi durante a avaria é ele
próprio o sintoma: só aparece quando a resposta vem mesmo da cache partilhada.)

**Então o que a avaria de 12/10 custava, sem exagero:** os sete dias valiam só *entre*
publicações. Num sábado, com o ciclo ao vivo a publicar a cada mudança de resultado — 809 vezes
a 11/10 —, o atraso seria de minutos. As 16 horas que medi aconteceram porque entre as 23:42 de
12/10 e as 17:43 de 13/10 **não houve uma única publicação**: a terça não tinha jogos e o
`vale_pedir` parou todas as rondas.

E o que fica de pé: a avaria era real, mas **precisava de uma segunda falha para magoar a
sério** — um dia de jogos em que o ciclo ao vivo não publicasse. É precisamente a combinação que
tivemos a 11/10, com sete rondas abortadas seguidas. Duas avarias que isoladamente se aguentam e
juntas davam uma tarde de resultados errados.

Nada disto muda o que se faz a seguir: o cabeçalho tem de estar certo, e desde hoje verifica-se
em cada publicação.

### A lição, que é a parte que fica

**Nada no projecto teria apanhado isto, e o CI estava verde — com razão.** Os 305 testes do
raspador e os 294 da app correram naquele commit e estavam todos certos: o código estava bem, o
build estava bem, o upload estava bem. O `sonda.yml` sonda o servidor da **APL**, não o nosso; a
cadeia do `vigia` e do `aviso` olha para o observador e para as Actions. Quem deu por ela foi o
dono, 18 horas depois, e pelo sintoma menos grave dos três.

Nenhum teste ao código apanha esta classe de avaria. Só há uma coisa que a apanha: **pedir ao
site publicado, depois de publicar.** É o `scripts/verificar_producao.py`, e verifica seis
coisas, cada uma escolhida por ser invisível de outra forma:

| | porque está lá |
|---|---|
| o `/contar` responde 204 | as Functions correm. É a sonda boa para qualquer anfitrião: é um `fetch`, logo a porta dos ramos deixa-o passar |
| o `/consola` responde 200 | só em produção — no site de testes o 503 está certo, porque a `CHAVE_CONTAGENS` só existe no Production |
| o `/jogo/999999` devolve a app | o `_redirects`, que é o que faz um link partilhado no WhatsApp abrir |
| o `meta.json` vem com `max-age=20` | **a mais importante**: é a que apanha o congelamento, e a única das três que não dá sinal a quem usa a app |
| a `agenda`, o `meta` e as `competitions` são JSON com as chaves certas | o contrato `/v1` é público e há builds antigos em cache nos telemóveis; renomear um campo deixa-os com uma app vazia e sem explicação |
| o `/versao.json` traz uma versão | sem ele a app volta a interromper todos a cada publicação |

E corre nos **dois** publicadores, porque há dois — é regra escrita deste repositório. Um teste
só no `dados.yml` deixava de fora todas as publicações do ciclo ao vivo, que são as que
acontecem durante os jogos, quando isto custa mais. No ciclo não corre a cada publicação: a
11/10 houve 809 num dia, e a cinco pedidos cada seriam ~4 000 ao nosso próprio CDN para repetir
o mesmo. Corre na primeira — a que estreia o código novo — e depois uma em cada dez.

**Avisa e não reverte.** Quando falha, o site já está no ar e já está mal; uma segunda
publicação automática a adivinhar era pior do que o aviso. Quem avisa é o passo "A ronda falhou",
que desde ontem já diz se o site foi publicado ou não.

### E o teste que prova que isto serve para alguma coisa

O `test_verificar_producao.py` reconstrói, resposta a resposta, o que produção serviu durante
aquelas 18 horas — os 404 de 0 bytes, o `s-maxage=604800` — e exige que a verificação o apanhe,
nomeando as três avarias. Sem esse teste, isto era uma verificação a dizer que está tudo bem,
que é precisamente o que já tínhamos.

É também o primeiro teste a um ficheiro de `scripts/` neste projecto.

## O registo de interruptores, e porque é que não foram mais ramos (12/10/2026)

O dono tinha ficado com a ideia de que a regra dele de 10/10 — um só site de testes — o obrigava
a um ramo só, e perguntou se não podia ter um ramo por funcionalidade. **Podia sempre**: a regra
era sobre *sites publicados*, não sobre ramos, e o `ramo.yml` só limita quem ganha endereço.

Eu tinha-lhe proposto, antes, um ramo e um pull request por funcionalidade. Fui ver as melhores
práticas e **a proposta era um passo atrás.** A página da DORA sobre trunk-based development diz
que os ramos "duram tipicamente não mais do que algumas horas", que se junta ao tronco "pelo
menos uma vez por dia", que a meta é "três ou menos ramos activos", e lista como armadilha a
revisão pesada que leva as pessoas a acumular alterações. Estamos na meta: dois ramos, zero
*code freezes*, juntas diárias. A ressalva honesta é que os múltiplos que circulam — "24 horas",
"2,3× mais provável" — são de artigos de fornecedores que citam a DORA sem ligação ao relatório;
a direcção é sólida, os números não os verifiquei.

**A excepção incómoda:** o `testes` acumulou cinco alterações ao longo de 12/10 e foram a
produção em bloco, o que tirou ao dono a possibilidade de levar umas e guardar outras. Pela
definição da própria DORA, isso é um ramo de vida longa com outro nome.

### A resposta não são ramos, são interruptores — e já cá estavam dois

Ramos controlam **quando o código se integra**; interruptores controlam **o que está ligado em
execução**. Para o problema dele — "quero publicar isto e guardar aquilo" — é o segundo.

E o dono inventou o padrão sozinho, a 10/10, sobre a transmissão em directo: *"mesmo que isto
avance para produção, não há qualquer problema, pois não vamos ter links de jogo. até acho que
já pode avançar, e já fica preparado para estas situações"*. O `AGENTS.md` já tinha a regra
escrita — *"uma experiência que não pode ir a produção fecha-se no código, não no calendário"*.
Faltava só não ser uma coisa que cada ficheiro sabia de si para si.

**Isto também reconcilia a regra de 09/10 com o trunk-based.** "Trabalho não aprovado vive no
`testes`" existe porque algo não aprovado em `main` foi ao ar na publicação seguinte. Com
interruptor, trabalho não aprovado pode viver no `main` sem risco, porque está desligado — e o
ramo deixa de ser preciso como sala de espera.

### O que ficou no registo, e porquê três entradas e não duas

| | data | porquê |
|---|---|---|
| `RECOLHER_FEEDBACK` | 30/11/2026 | dizia no cabeçalho que era temporário e **não tinha data**: saía quando alguém se lembrasse |
| `DIRECTOS` | permanente | o interruptor é a lista estar vazia, e vazia é o estado normal |
| `--anonimizar-formacao` | permanente | desligado por decisão de 30/09, e o `AGENTS.md` diz para não o remover — está aqui para não ser descoberto por acidente dentro de seis meses |

Os permanentes **não levam data de propósito**: um aviso que ninguém pode resolver ensina-se a
ignorar. O que não entra no registo é alcance — o convite do iPhone só no Safari, o Mérito só em
duas provas: isso é a regra da funcionalidade e é para ficar.

### O que faz isto valer a pena é o teste, não a lista

Uma lista escrita à mão que ninguém verifica é pior do que não haver lista, porque dá a sensação
de que alguém está a tomar conta do assunto. O `bandeiras.test.ts` falha quando um interruptor
passa da data — e a mensagem diz logo o que há a apagar —, quando o ficheiro apontado não existe,
e quando o nome registado já não aparece nesse ficheiro. Verifiquei os dois primeiros a pôr o
defeito de propósito.

### A entrada morta, e o teste que ela obrigou a reescrever

A lista de transmissões ainda tinha o jogo de 10/10 a 12/10. Inofensiva — a trava da data
impedia-a de aparecer — mas era o endereço da câmara de um amigo do dono num repositório público
a não dar nada em troca. Apagada a pedido dele.

E isso partia os testes: com a lista real vazia, os testes de comportamento do `naLista` e do
`directoDe` passavam a comparar dois `undefined` e **passavam por não testarem nada**. É o mesmo
erro do meu teste do id da época, a 11/10. A correcção: as duas funções aceitam a lista por
parâmetro, os testes de comportamento passam uma inventada, os de disciplina continuam a olhar
para a real — e há um teste novo que fixa a omissão, pondo uma entrada na lista real e tirando-a
no fim, porque comparar `undefined` com `undefined` passaria igual com a omissão trocada.
Verificado a trocá-la de propósito.

**E não se verifica que a lista real está vazia.** Enchê-la é o propósito da funcionalidade, e
um teste que falhasse por haver uma transmissão anunciada punha-se no caminho da coisa certa.

### Sobre as novidades, de passagem

As fontes separam **changelog** — o registo cumulativo, por categorias de quem programa — de
**release notes** — a camada curada para quem usa, uma versão, resultado e não mecanismo. O
nosso `NOVIDADES` é o segundo, e por isso os três grupos de hoje estão na forma certa. Changelog
cumulativo não se cria: este backlog com secções datadas já é isso, e um `CHANGELOG.md` ao lado
era uma segunda casa para a mesma verdade.

## A publicação da 1.1, e o aviso que reprovou uma ronda que correu bem (12/10/2026)

O dono: *"avança com o deploy em produção"*. O `testes` entrou no `main` (cinco commits do dia),
CI verde, e o `dados.yml` correu com `so_publicar` — **zero pedidos à APL**, que é o disparo
certo para levar código ao site sem pedir dados. Escolhido também o momento: segunda-feira sem
jogos, logo sem o ciclo ao vivo a publicar ao mesmo tempo, que é a regra dos "dois
publicadores".

**O site foi publicado e a corrida ficou vermelha.** O passo 12, "Publicar no Cloudflare
Pages", foi a verde; falharam os passos 15 e 16, que são os avisos que eu próprio acrescentei
a 11/10:

```
could not add label: 'fonte' not found
```

O `gh issue create --label` **não cria a etiqueta** — recusa, e o passo falha. O `if: failure()`
do passo seguinte disparou e falhou pela mesma razão. Resultado: uma corrida vermelha, **zero
avisos abertos** e um site publicado. O contrário exacto do que estes passos existem para fazer.

**A lição estava escrita no próprio repositório.** O `vigia.yml` tem o comentário desde
10/10/2026 — *"a etiqueta tem de existir antes de se usar... Apanhado no primeiro ensaio desta
vigia, e o mesmo defeito estava escondido no `aviso.yml`"* — e os dois criam a etiqueta com
`gh label create --force` antes de a usar. Os avisos do `dados.yml` nasceram no dia seguinte
sem essa linha. Não foi um erro novo: foi o mesmo erro, no terceiro sítio.

### O que ficou corrigido, e é mais do que a etiqueta

| | |
|---|---|
| a etiqueta cria-se antes de se usar, com `--force` | o mesmo padrão do `vigia.yml` e do `aviso.yml` |
| os três passos de aviso são `continue-on-error` | **um aviso que falha não pode reprovar uma ronda que publicou** |
| o aviso de falha diz se o site foi ou não publicado | lê o `outcome` do passo da publicação |
| o aviso da fonte deixa de comentar de duas em duas horas | o aviso do dia é o sinal |

O terceiro é o que mais importa depois do segundo: o texto dizia *"a ronda falhou e **não
publicou nada**"*, e desta vez isso era falso. Um aviso que mente sobre o estado do site é pior
do que nenhum — manda procurar um problema que não existe e esconde o que é.

No aviso da fonte o comentário por ronda saiu: doze por dia a dizer o mesmo ensinam a ignorar a
notificação, e a incoerência da fonte é crónica por natureza. No aviso de falha da ronda o
comentário por ocorrência **fica**, e de propósito: sete rondas falhadas seguidas e uma só não
são o mesmo problema, e foi exactamente essa contagem que faltou na noite de 11/10.

## As novidades por grupos, e um chavão por linha (12/10/2026)

Dois pedidos do dono sobre a caixa que ele acabara de reabrir: *"gostava de organizar as
novidades por contextos, por exemplo, funcionalidade nova ou corrigida, layout, regras...
avalia qual deverá ser a forma mais lógica num ponto de vista de experiência de utilizador"* e
*"temos muito texto e não temos logo um chavão ao início do bullet"*.

### A avaliação dos grupos: três, e o `layout` não é um deles

**Um grupo só se justifica se mudar a forma de ler o que vem a seguir.** Estes mudam:

| | o que diz a quem lê |
|---|---|
| **Regras da associação** | *"um número que vês mudou, e não foi avaria nossa"* |
| **Novo** | *"passas a poder fazer ou ver uma coisa que não havia"* |
| **Corrigido** | *"uma coisa que te irritava deixou de acontecer"* |

O grupo das regras é o que paga o custo dos cabeçalhos: é o único que **defende a
credibilidade da app**. Uma equipa que desce um lugar na tabela faz alguém pensar que nos
enganámos, e este grupo é onde ele descobre que não. Por isso vem primeiro, e não as
novidades: é a dúvida mais cara de deixar sem resposta.

**O `layout` ficou de fora, e é aqui que discordo do dono.** "Layout" é uma categoria sobre
*nós* — descreve o que mexemos, não o que mudou para quem usa. Uma alteração de desenho que se
nota é sempre uma das outras três: ou passou a dar-se para fazer algo, ou deixou de atrapalhar.
E uma que não se nota não entra nesta lista, pela regra que já estava no `versao.ts`.

**A outra hipótese séria era agrupar por zona da app** — Jogos, Competições, Ficha de jogo —, e
tinha um argumento real: quem segue só SUB-17 saltava o bloco dos Escolares de uma vez. Perde-se
por aritmética. Dez pontos espalhados por cinco ou seis zonas dão grupos de um ponto cada, e aí
há mais cabeçalhos do que conteúdo. A zona foi para o **título** de cada ponto — "Na ficha de
jogo", "No iPhone", "Nos Escolares e Benjamins" — onde se lê de relance sem custar uma linha.

### O chavão, e a correcção que a primeira tentativa precisou

Os nove pontos passaram a dez (o dos cartões ao banco era dois assuntos em um: a ficha, que é
de todos os escalões, e o desconto no Mérito, que é só de dois) e cada um passou a ter `titulo`
e `texto`.

A primeira versão punha os dois **na mesma linha**, com o título em negrito. Não resultou, e
viu-se logo a 375px: *"...é o Mérito da Formação É o que o regulamento manda nestes escalões"* —
uma frase corrida sem fronteira visível, que é exactamente o que o pedido vinha resolver. O
título passou a `display: block`. Com o chavão em linha própria o olho tem onde parar, e a lista
percorre-se aos saltos em vez de se ler toda.

### O que fica amarrado em teste

O pedido dele desfaz-se com o tempo se não houver quem o defenda, por isso há testes que
varrem os pontos **publicados** e não uma lista copiada:

* cada ponto tem chavão e descrição, e os dois dizem algo;
* o chavão tem no máximo 64 caracteres — cerca de duas linhas a 375px. Um título de três
  linhas deixa de ser um título e volta a ser a frase que isto substituiu;
* o chavão não acaba em ponto, porque é um título;
* cada ponto cai num grupo conhecido, e nenhum fica órfão no agrupamento.

E o `agrupar` **deixa de fora os grupos vazios**: um cabeçalho sem nada debaixo faz a pessoa
procurar o que não existe. Uma versão que só traga correcções mostra "Corrigido" e mais nada.

### Uma consequência de desenho

A caixa deixou de mostrar as novidades **por versão**. Quem salta da 1.1 para a 1.3 vê os três
lotes misturados nos mesmos três grupos, porque a pergunta é "o que mudou desde a última vez
que aqui estive?" e não "o que mudou em cada versão". A versão já não aparecia em sítio nenhum
desta caixa antes disto; agora também não há onde a pôr sem duplicar cabeçalhos.

## O menu passa a ser o de três traços, e as novidades voltam a abrir-se (12/10/2026)

Dois pedidos do dono no mesmo recado, depois de experimentar o site de testes: *"sem querer
carreguei em alguma coisa que me fez tirar a janela com as novidades. portanto, acho que é
interessante colocar outra opção no menu dos três pontos (que na verdade deveria ser o menu do
hamburguer, que são três traços paralelos. muda isto também) para que as pessoas possam ver
novamente o que há de novo nesta versão"*.

### O ícone: ele tem razão pela convenção

Três pontos querem dizer "mais acções **sobre isto**" e costumam viver ao lado da coisa a que
se aplicam — uma linha de uma lista, um cartão. Três traços querem dizer "o menu da
aplicação". O nosso tem aparência, cor, perguntas frequentes e privacidade: é o segundo, e
estava com o ícone do primeiro desde que nasceu, a 06/10/2026.

**As entradas antigas deste backlog continuam a dizer `⋮`, e ficam como estão** — o P11.9 e as
que falam dele descrevem o que se fez naquele dia, e reescrever história para a fazer coincidir
com o presente é pior do que uma nota. Os comentários do código, esses, descrevem o que *é*, e
foram todos corrigidos no mesmo commit: doze sítios em sete ficheiros, mais o diagrama do
`00-onde-retomar.md`. A referência em `04-benchmarking.md` fica também: aquela é a FotMob.

### A caixa só podia ser aberta de dentro de si mesma

O `novidades.svelte.ts` expunha uma **fábrica** e não um objecto: `novidades()` devolvia uma
instância nova a cada chamada, por isso o menu não tinha como falar com a caixa que o
`CaixaNovidades` tinha criado. Passou a ser um `export const` com estado dentro, como o `tema`,
a `cor` e o `guia` — e isso é a razão da mudança, não arrumação.

A reabertura é uma pergunta diferente da abertura automática, e por isso é outra função. O
`porMostrar` responde a *"há aqui alguma coisa que valha interromper esta pessoa?"*, e a
resposta certa é quase sempre não — a primeira visita não vê nada, quem já viu esta versão não
a vê outra vez. O `aReabrir` responde a *"ele pediu para ver, mostra o quê?"*, e aí **nunca**
pode devolver nada: um botão que não faz nada é pior do que não haver botão. Mostra as notas
desta versão e, se a versão em curso não trouxer notas — o caso de uma publicação que só mexeu
no raspador —, cai na entrada mais recente.

### Dois defeitos que só apareceram no browser

Nenhum dos dois era visível a ler o código, e os dois só passaram a doer **hoje**: até agora a
caixa aparecia uma vez, a quem acabava de actualizar, e ninguém a abria de propósito.

1. **Com nove pontos a caixa não cabia no ecrã.** Ancorada em baixo e sem tecto, crescia para
   cima até sair do ecrã, e a 375×812 o último ponto ficava cortado sem forma de chegar lá.
   Ganhou `max-height`, `overflow-y` e um cabeçalho colado ao topo, para o botão de fechar
   continuar à mão numa lista que rola.
2. **A bolha de opinião tapava o último ponto.** As duas vivem no `z-index: 20` e no mesmo
   canto, e a bolha é desenhada depois, logo ganha. O `main` já reservava 60px para este
   mesmo problema — a caixa passa a subir acima dela, o que não desperdiça espaço por dentro
   como um `padding` faria.

### Onde ficou

| | |
|---|---|
| `web/src/routes/+layout.svelte` | o ícone de três traços |
| `web/src/lib/novidades.svelte.ts` | `export const novidades`, `reabrir()` e o `aReabrir` puro |
| `web/src/lib/MenuMais.svelte` | a linha "O que há de novo", com o número da versão na ajuda |
| `web/src/lib/Icone.svelte` | o ícone `novidades` — duas estrelas de quatro pontas |
| `web/src/lib/CaixaNovidades.svelte` | o tecto, o rolamento, o cabeçalho colado e a folga da bolha |

## O convite para guardar a app no ecrã principal (12/10/2026)

Decidido pelo dono depois do diagnóstico da secção anterior: *"quero que avances com o convite
para instalar em testes, para eu verificar como fica. o outro do link não me faz muito
sentido"*. Fica só o convite; o link que guardava as equipas não se faz.

### Porque é que é só no iPhone

Porque é só lá que há problema. No iOS o Safari apaga o armazenamento de um site depois de 7
dias sem visitas, e a única excepção é um site que esteja no ecrã principal. No Android o
Chrome não apaga nada por inactividade e já mostra o seu próprio convite de instalação — um
aviso nosso ali seria ruído. E não há como contornar o tecto em código: o
`navigator.storage.persist()`, que no Android e no desktop pede armazenamento durável, **não
está implementado no Safari**.

### São duas mensagens e não uma

Dentro de um browser que vive noutra aplicação — um link tocado no WhatsApp — não há
"Adicionar ao ecrã principal" nenhum para tocar, e o armazenamento é daquela sessão. Dizer
"adiciona ao ecrã principal" a quem está ali é mandá-lo procurar um botão que não existe; a
essa pessoa diz-se "abre no Safari". **E é o caso que mais provavelmente se aplica a quem
recebeu o endereço numa mensagem**, que é como o endereço desta app andou a circular.

O que os distingue é o `navigator.standalone`, que só existe no iOS e tem três valores que
importam: `true` já está instalado, `false` está no Safari, `undefined` está numa vista dentro
de outra aplicação.

Duas armadilhas que ficaram em teste:

* **o iPad não diz `iPad` desde o iPadOS 13** — diz `Macintosh`, igual a um portátil. O que os
  separa é o ecrã táctil, e é por isso que o `maxTouchPoints` entra na conta;
* **nesse iPad o `standalone` também não existe**, e aí não sabemos se é uma vista embutida ou
  o Safari. Não se afirma: mostra-se o convite normal. Mandar abrir no Safari quem já está no
  Safari desacredita a app em vez de a ajudar.

### No fluxo e no topo, e não flutuante

As outras notas desta app — o aviso de versão, a caixa do que mudou — flutuam no fundo, e isso
resolve-se bem quando há uma. Com duas ao mesmo tempo ficavam uma por cima da outra, e para
evitar isso teria de partilhar estado com a `CaixaNovidades`, que cria a sua própria instância.
A faixa entra no fluxo da página: sem `z-index`, sem tapar nada, sem brigar com a bolha de
opinião. Verificado a 375px nos dois temas, e ao rolar a faixa sai de vista com a fita de dias
a colar-se ao cabeçalho como sempre.

### A ironia que se registou em vez de se esconder

A marca de "dispensei este aviso" fica no mesmo `localStorage` que o Safari apaga. A quem os
dados forem limpos, a faixa volta — e **é o comportamento certo**: essa é exactamente a pessoa
que ainda precisa de a ver.

### Onde ficou

| | |
|---|---|
| `web/src/lib/convite.ts` | a decisão, pura, e a razão toda no cabeçalho |
| `web/src/lib/ConviteInstalar.svelte` | a faixa |
| `web/src/routes/+layout.svelte` | montada no topo do `<main>` |
| `web/src/routes/privacidade/+page.svelte` | a chave nova, `hoquei:convite-visto:v1` — e o teste da privacidade recusa quem a esquecer, verificado |
| `web/src/lib/ajuda.ts` | *"Porque é que perdi as minhas equipas?"*, para quem dispensou a faixa e quer o motivo |

## O tour que nunca se calava, e os favoritos que desapareciam (12/10/2026)

O dono, antes da entrega de segunda: *"o meu cunhado tem um iPhone, e tem-me dito que cada vez
que entra na aplicação, está sempre a ver a tour a acontecer e que fica sem as equipas como
favorito"*.

São **dois** defeitos com causas diferentes, e só um deles é nosso.

### O tour: a marca só era escrita ao fechar

`marcarVisto()` vivia só no `sair()`. Quem levasse o tour até ao fim, ou carregasse em "Saltar
o guia", deixava a marca; quem **desistisse pelo caminho** não deixava nada — e fechar a app a
meio do tour é desistir. Resultado: abertura seguinte, tour outra vez. E outra.

Reproduzido no browser a 375px, com o defeito reposto de propósito para não ser uma suposição:

| | antes | depois |
|---|---|---|
| limpar o armazenamento e abrir | o tour arranca | o tour arranca |
| `hoquei:guia-visto:v2` enquanto ele decorre | **ausente** | `"1"` |
| recarregar a meio e abrir outra vez | **o tour arranca outra vez** | não arranca |

A marca passou a escrever-se **ao mostrar**, que é quando a frase "este tour já lhe foi
mostrado" se torna verdadeira. Quem o quiser rever tem o botão em "Sobre a app". O
armazenamento ficou injectável — o mesmo padrão do `presenca.ts` — para isto poder ter teste
sem arrastar um jsdom; os dois testes novos falham com o defeito reposto, verificado.

**Isto explica o "sempre" sem precisar de iPhone nenhum.** E explica porque é que o dono nunca
o viu: ele leva o tour até ao fim.

### Os favoritos: esses exigem perder o armazenamento

O tour e os favoritos irem juntos parece uma causa só e não é. O `jaViu()` já devolvia "não
mostrar" quando o `localStorage` **estoura** — janela privada, armazenamento bloqueado — e isso
é de propósito: um tour que reaparece porque não consegue guardar que apareceu é pior do que
tour nenhum. Logo, se o tour aparecia, o armazenamento estava a **funcionar**: escrevia-se e
lia-se. O que falta à explicação dos favoritos é um armazenamento que funciona e está **vazio**
a cada abertura.

No iPhone há quatro causas conhecidas para isso, e nenhuma é código nosso:

1. **O tecto de 7 dias do Safari.** Para um site que **não** está no ecrã principal, o Safari
   apaga o `localStorage` depois de 7 dias sem visitas. Uma app de resultados abre-se no fim de
   semana do jogo — que é exactamente o intervalo. É a hipótese principal.
2. **Um browser dentro de outra app.** Um link tocado no WhatsApp abre numa vista com
   armazenamento efémero: cada abertura é um aparelho novo. E o link desta app **andou a
   circular em mensagens**.
3. **Navegação privada**, onde o armazenamento morre com a sessão.
4. **Dois sítios diferentes.** A app no ecrã principal e o Safari não partilham armazenamento
   no iOS; e `testes.hoquei.pages.dev` é outra origem, com outros favoritos — o endereço que
   foi partilhado por engano a 10/10.

O que **não** é: o `desinstalar()` da porta dos ramos. Ele apaga o service worker e as caches,
nunca o `localStorage`, e só corre num site de ramo.

### Como se mede, sem acrescentar nada

A tabela `aparelho` já responde: `novos` é o número de aparelhos que abriram a app sem a marca
`hoquei:conhecido:v1`. Num uso saudável são poucos por dia e estabilizam; se `novos` for
sempre uma fatia grande do `total`, há aparelhos a perder o armazenamento em escala e não é só
um cunhado. A `porta` responde à causa 4: se ainda houver avisos, o endereço de testes
continua a circular.

### O que se pode fazer, e o que é decisão do dono

Feito: a marca ao mostrar. Em aberto, por ordem de proveito:

| | |
|---|---|
| ~~**Convidar a instalar no ecrã principal**~~ | **feito a 12/10/2026** — ver a secção seguinte |
| ~~**Um link que guarda e devolve as equipas seguidas**~~ | **recusado pelo dono a 12/10/2026**: *"o outro do link não me faz muito sentido"* |
| Um cookie posto pelo servidor em vez do `localStorage` | sobrevive ao tecto dos 7 dias, **mas a página de privacidade promete zero cookies em produção** — é decisão do dono e muda a página no mesmo commit |
| `navigator.storage.persist()` | **não serve**: o Safari não o implementa |
| Conta e sincronização | contra a Decisão 3, local-first |

## B9.33 — os cartões ao banco: na ficha, e no Mérito (12/10/2026)

O colega que emprestou o regulamento ao dono leu a página 93 e avisou-o de duas coisas: que há
penalizações para **não atletas**, e que essa informação *"também deverá estar na ficha de
jogo"*. O dono pediu para avaliar se elas valem só para Benjamins e Escolares ou para todos os
escalões, e depois mandou avançar com as duas.

### A avaliação: o 4.2 vale só onde o Mérito vale

O ponto 4 do Artigo 92.º abre com *"às equipas que participam nas provas designadas no ponto
1, será atribuída a seguinte penalização"*, e o 4.2 é um sub-ponto dele. Logo as penalizações
de **Mérito** por cartões ao banco aplicam-se só aos Encontros Distritais de Escolares e
Benjamins e às Taças APL desses escalões — que é o mesmo âmbito do resto do artigo.

A **ficha**, essa, é outra conversa: mostrar quem levou um cartão não é aplicar uma
penalização, é mostrar o que a fonte publica. Por isso a parte do colega — "também deverá
estar na ficha de jogo" — ficou feita em **todos** os escalões.

### O que estava lá e não se via

Medido nas 317 fichas publicadas a 12/10/2026: **42 cartões a não atletas** (37 amarelos, 5
vermelhos) em 1745 linhas de banco — 2,4% — e em sete escalões: SUB-17 (10), Seniores
Masculinos (9), SUB-19 (6), SUB-13 (5), e dois cada em SUB-15, Torneios e Seniores Femininos.
**Zero nos Encontros Distritais**, ou seja: o 4.2 entra em código mas hoje não muda uma única
linha de nenhuma tabela de Mérito. Entra porque o dado existe e a regra é a regra, não porque
alguma equipa esteja a ser mal pontuada agora.

Nós já tínhamos estes 42 cartões nos ficheiros publicados. O que faltava era desenho: a
`FichaEquipas.svelte` dava colunas de cartão aos jogadores e punha a equipa técnica numa
linha de nomes separados por `·`, sem nada.

### Duas avaliações minhas erradas, pela mesma razão

1. O `merito.py` dizia, em comentário, que o 4.2 **não era calculável** porque "as colunas de
   disciplina do boletim são dos atletas; as do banco não existem na grelha".
2. Corrigi-me para "é calculável, mas só pela ficha" — e a ficha dá um `cartoes_vermelhos: 1`
   sem dizer se o vermelho foi por acumulação (-4) ou directo (-6).

As duas estavam erradas porque ninguém tinha aberto uma linha de banco do boletim. Elas têm as
seis colunas de disciplina todas: amarelo, três suspensões, `a.c.` e `dir.`. Confirmado com
**um** pedido à APL, ao jogo 9864, onde a ficha diz "1 vermelho" ao treinador da FSE/AJ
Salesiana: o boletim tem o `X` na coluna `dir.`. Logo -6.

Esse jogo ficou como amostra anonimizada — `apl-ficha-cartao-ao-banco.html` — porque é a única
prova que temos de um vermelho a um não atleta.

### A armadilha que a amostra de seniores apanhou

A primeira versão do leitor distinguia uma linha de banco de uma linha de atleta **pelo número
de células**. Parecia bastar e não bastava: o boletim de Escolares dá 19 células a um atleta e
o de Seniores dá 15, e qualquer janela larga o bastante para as 9 de um banco apanha também as
15 de um sénior. Medido no momento: o capitão de uma equipa de seniores aparecia como membro do
banco com três azuis e duas expulsões, que eram os **cabeçalhos** das colunas.

O que distingue mesmo é o `colspan` da célula do papel — ela tapa as colunas que um não atleta
não tem. `colspan=7` nos Escolares, `colspan=3` nos Seniores, e 1 num atleta ou num cabeçalho.
Há um teste com esse nome.

### Onde ficou

| | |
|---|---|
| `parsers/participacao.py` | `nao_atletas()` e `NaoAtletaBoletim`, do mesmo `#acta` — zero pedidos novos |
| `merito.py` | `_disciplina_do_banco()` e o 4.2 no `_conta`; o cabeçalho corrigido |
| `cli.py` | `_merito_da_ficha` passa o banco ao `merito_do_jogo` |
| `web/src/lib/FichaEquipas.svelte` | as chapas de cartão na linha da equipa técnica, em todos os escalões |
| `web/src/lib/RegrasMerito.svelte` e `/mais` | as três regras novas, ditas a quem lê |
| `data-samples/paginas/apl-ficha-cartao-ao-banco.html` | a amostra do vermelho directo |

Uma nota de desenho que custou uma segunda passagem no browser: a 375px a linha partia entre o
nome e a chapa, e a chapa amarela do `T2` caía sozinha para a linha de baixo encostada ao `·`
do técnico seguinte — a ler como se fosse dele. Cada técnico passou a ser `white-space: nowrap`,
com os `·` de fora a dar as quebras.

## Sete rondas abortadas por um golo, e ninguém vigiava o pipeline (11–12/10/2026)

O dono, na manhã de segunda: *"quero que avalies o que se passou durante a noite"*. O que se
passou começou no domingo à tarde e explica, de passagem, o mistério que eu não tinha
resolvido no dia anterior.

### O que aconteceu

A meio da tarde de domingo a APL passou a discordar de si mesma: a classificação do CAMP.
REG. SUB-15 SÉRIE B não batia com os jogos do calendário dela, por **um golo** no jogo #9598
(UD VILAFRANQUENSE A – SPORTING CP A).

O `test_reproduz_as_tabelas_publicadas` apanhou-o, como foi escrito para apanhar. Mas esse
teste corre **antes** de publicar, e uma falha aborta a ronda inteira. Resultado: **sete
rondas seguidas falhadas**, das 16:10 de domingo às 06:09 de segunda. Dezesseis horas sem
publicar resultados, agenda nem fichas.

```
11-10 08:11 ✓   16:10 ✗   22:11 ✗      12-10 00:07 ✗
      10:10 ✓   18:11 ✗   23:39 ✗            06:09 ✗
      12:13 ✓   20:10 ✗
      14:10 ✓
```

### E foi isto que causou os +4 400 pedidos à APL

No sábado eu tinha atribuído as rondas em falta ao agendador da GitHub. **Estava errado — o
agendador disparou todas.** E o efeito de segunda ordem é o que custou caro:

1. sem commits, o checkout que o ciclo ao vivo lê congelou nas 14:10;
2. o ciclo reinicia de 10 em 10 minutos e lê sempre o último commit, por isso **esquece tudo
   o que as rondas anteriores descobriram**;
3. o `a_decorrer` só deixa de pedir um jogo quando a ficha **guardada** diz `Jogo Terminado` —
   e essa ficha voltava ao estado de 14:10 a cada reinício;
4. logo, 23 dos 39 jogos do dia foram repedidos de 30 em 30 segundos, durante horas.

Medido: 4 758 pedidos de ficha no sábado, **9 153** no domingo, com o trabalho real igual
(809→747 publicações, 415→383 resultados, 2 857→2 930 jogos-em-campo somados).

**Um teste escrito para proteger a integridade dos dados foi o que nos pôs a martelar o
servidor da associação.** Vale a pena guardar a frase.

### E o aviso apontou para o lado errado

A cadeia do observador ficou vermelha às 22:48 e abriu a issue #21 — sete horas depois do
primeiro erro — a dizer *"ao vivo preso em: 9764, 9598, 9618…"*. O sintoma, não a causa. O
observador vigia os **dados publicados**; o `vigia.yml` vigia o **observador**. Ninguém
vigiava o `dados.yml`.

### As duas correcções

**1 · O teste da fonte avisa e deixa de bloquear.** Os cinco testes que comparam o nosso
cálculo com a tabela que a APL publica *naquele momento* ficam marcados `fonte` — marca posta
automaticamente pelo `conftest.py` a quem use o fixture `provas`, para não se perder numa
reorganização nem depender de alguém se lembrar. O `dados.yml` corre `-m "not fonte"` no passo
que bloqueia e `-m fonte` num passo que avisa.

O argumento que decidiu isto foi de oportunidade: **a partir de hoje esse teste não protege
nada.** Com o Mérito a ser a classificação dos Escolares e Benjamins, o `vale_calcular` fica
só com `CAMP. REG.`, que nunca dispara porque a fonte publica todas as tabelas dos
campeonatos regionais. Ou seja, ele estava a poder parar tudo o que publicamos para defender
um cálculo cujo resultado é vazio nas 37 provas.

**2 · O `dados.yml` ganha aviso próprio.** Uma issue à primeira falha, reutilizada nas
seguintes, fechada sozinha quando a ronda voltar a correr. E uma segunda, separada, para
quando a fonte está incoerente — que avisa sem parar nada.

### O que fica por fazer, e é a raiz

Nada disto corrige o facto de **a memória do ciclo ao vivo valer o que valer o último
commit**. Isso está na decisão em aberto: o ciclo passar a ler o estado do CDN publicado em
vez do checkout. Com as duas correcções de hoje, uma ronda falhada deixa de ser silenciosa e
deixa de parar tudo — mas um checkout congelado continua a fazer o ciclo repetir trabalho.

---

## 809 publicações num dia: os dados vivem dentro do deployment da app (11/10/2026)

Pergunta do dono, depois de ver o número na consola: *"é normal estarmos sempre a fazer um
deploy total quando queremos apenas mudar um número? não é possível fazer com que a página
apenas atualize precisamente aquilo que precisa?"*.

A intuição dele está certa e o problema que o levou lá não era esse. Fica registado para a
decisão não ser retomada do zero daqui a três meses.

### O que são os 809

Publicações reais no CDN, uma por cada ronda ao vivo que escreveu alguma coisa — de 30 em
30 segundos enquanto há jogos. O observador conta-as pelo `generated_at` do `meta.json` a
mudar; a 10/10/2026, um sábado com 36 jogos, foram 809.

**Mas não são 809 cópias do site.** A Cloudflare desduplica, e o registo de cada publicação
di-lo: `Uploaded 0 files (685 already uploaded)`. O que atravessa a rede são os poucos JSON
que mudaram; o resto é um objecto de *deployment* novo a apontar para ficheiros que já lá
estavam.

**E não batem em limite nenhum.** O tecto de 500 construções por mês do plano gratuito é para
projectos ligados ao Git. Nós publicamos por *Direct Upload* a partir das Actions, que não
conta para essa quota — verificado na documentação de limites do Pages a 11/10/2026.

### O que já está certo, e não foi por acaso

A prática recomendada é o casco da aplicação em cache e os dados fora dela. Está feito:

* o `globPatterns` do service worker apanha `js`, `css`, `html` e imagens — **nenhum JSON**;
* a agenda, o `meta.json` e as fichas vão à rede primeiro, com 3 s de espera e queda para a
  cache, que é o compromisso certo para dados onde a frescura vale mais do que a velocidade.

É por isso que a correcção da versão determinista resolve o incómodo: 809 publicações que só
mexem em dados produzem um pacote **idêntico**, e um pacote idêntico não avisa ninguém. O
problema nunca foi o número de publicações — era o aviso.

### O que não é ideal, e é a intuição dele

Os dados vivem **dentro** do mesmo deployment que a aplicação, e isso junta dois ciclos de
vida diferentes: o código muda uma vez por semana, os resultados de 30 em 30 segundos.
Publicar o site para mudar um número é, conceptualmente, a coisa errada.

O padrão alternativo é tirá-los de lá — R2 (ou KV) com uma Function à frente. Escrever um
resultado passa a ser escrever um objecto, e o site só se publica quando o código muda.

### A decisão: **não mexer agora**

Não porque o desenho esteja certo, mas porque o que se ganha não paga o que custa.

| | |
|---|---|
| sintoma | resolvido pela versão determinista |
| custo actual | zero: desduplicação, e fora da quota de construções |
| custo de mudar | uma Function à frente dos dados, cabeçalhos de cache novos, o ciclo ao vivo reescrito, a cache do service worker reafinada — meio dia, no caminho crítico de um sábado |

**O que faz reabrir isto**, e é a parte que interessa ao próximo que ler:

1. querer resultados mais rápidos do que 30 segundos — aí o custo de um deployment por
   escrita passa a doer;
2. a Cloudflare pôr tecto aos *deployments* por Direct Upload, ou começar a cobrá-los;
3. os dados crescerem ao ponto de 685 ficheiros se tornarem 20 000, que é o limite de
   ficheiros por site no plano gratuito.

Enquanto nenhuma dessas três for verdade, mudar isto é trocar uma coisa que funciona por uma
mais elegante que também funciona.

---

## A transmissão passa a poder ir a produção, e expira sozinha (10/10/2026)

Horas depois de pedir a transmissão só para testes, o dono mudou de posição: *"mesmo que isto
avance para produção, não há qualquer problema, pois não vamos ter links de jogo. até acho que
já pode avançar, e já fica preparado para estas situações"*.

A frase tinha um pressuposto falso e vale a pena registar porquê: **a lista não estava vazia**,
tinha lá o jogo daquela tarde. Tirar a trava sem mais levava a transmissão de um jogo de
sub-13 para a app que todos abrem. Perguntei, e ele escolheu produção com a lista a valer
vazia.

Mas esvaziá-la ali não dava: ele estava a ver o jogo no site de testes naquele momento.

### A correcção: cada entrada vale no seu dia

Em vez de esvaziar à mão depois — e de confiar em que alguém se lembrasse — as entradas
ganharam `data` e o `directoDe` só devolve a de hoje. O jogo de 10/10 desapareceu sozinho a
11/10, e por isso a publicação de segunda leva a capacidade e não leva transmissão nenhuma.

**E isto é o desenho certo mesmo sem essa conversa.** A sala do XbotGo é reutilizada de jogo
para jogo pelo mesmo utilizador: o endereço de ontem continua a responder, **a mostrar o jogo
de hoje de outra gente**, e nós anunciávamo-lo como sendo o de ontem. Um endereço de
transmissão fora do seu dia não é informação velha, é informação errada.

### O que fica por responder antes disto ser usado a sério

Duas coisas, e nenhuma é código: quem mantém a lista ao longo de uma época, e o que acontece
quando um endereço morre a meio de um sábado. A segunda tem metade da resposta no botão de
abrir no sítio original, que está sempre visível e não escondido como recurso de último caso.

---

## O número por cima de cada barra, e o custo das rondas completas (10/10/2026)

Duas coisas do mesmo olhar do dono à consola.

### "por cima de cada barra que tenhas valores, o número total"

Pedido para **todos** os gráficos, e é o pedido certo: a legenda dá o total do dia, as alturas
dão a proporção, e o número de uma hora em concreto só se adivinhava.

Duas armadilhas, as duas apanhadas no browser e nenhuma delas pelo `svelte-check`:

1. **Parti o `consola.js` outra vez com plicas inclinadas** num comentário de CSS — a sexta
   vez que este ficheiro cai pelo mesmo buraco, e o comentário do próprio ficheiro avisa-o.
   O `consola.test.ts` apanhou-o: com o defeito reposto à mão, o ficheiro não chega a ser
   carregado e o `vitest` sai com código 1. É exactamente para isto que esse teste existe.
2. **Os números caíam dentro do topo das barras**, em texto escuro sobre laranja. A causa é
   de geometria: eu media a altura do rótulo contra a coluna inteira, que inclui a linha da
   hora **por baixo** da barra, enquanto a barra se media contra a mesma coluna mas assentava
   acima dessa linha. Duas percentagens com origens diferentes.

A correcção da segunda é uma `.area` à volta da barra: o espaço do desenho, sem a linha da
hora. As duas percentagens passam a ter a mesma origem. De brinde resolve um defeito antigo
que nunca se via — uma barra a 100% era espremida pelo `flex`, porque a coluna não tinha
espaço para ela e para o rótulo da hora.

Num ecrã estreito os números **deitam-se**. Vinte e quatro colunas em 375 px dão ~13 px cada e
um número de três dígitos precisa de 20; de pé não colidem nunca e custam ~14 px de altura.

### E a pergunta: porquê 37+37 de duas em duas horas?

Porque a ronda não tem como saber o que mudou sem perguntar — a plataforma da APL não responde
a "o que mudou desde as 15:00?". O calendário traz jogos novos, adiamentos e resultados; a
classificação traz a tabela publicada.

Mas há desperdício, e tem número. Medido a 10/10/2026, um sábado com 36 jogos, 3 399 pedidos:

| | |
|---|---|
| fichas de jogo | 2 982 — **88%** |
| classificações | 191 |
| calendários | 185 |
| lista de competições | 41 |

As cinco rondas completas (00:30, 11, 13, 15, 17) são **372 pedidos, 11% do dia**. O grosso é
o ciclo ao vivo, e esse é por desenho.

Dentro desses 372 há três coisas evitáveis:

1. **Nove das 37 provas já acabaram** — todos os jogos disputados: as 4 Supertaças, os 4
   Torneios de Abertura e o ZECA PINTO. São 18 pedidos por ronda a confirmar o que não pode
   mudar: **90 hoje**. É a proposta do dono de 09/10, ainda por fazer.
2. **Treze outras não tinham jogos hoje.** A classificação delas não pode ter mudado: mais
   **65 hoje**. O calendário desse grupo tem de continuar a ler-se — um adiamento aparece lá
   sem ninguém jogar.
3. **41 pedidos só para reler o id da época**, que muda uma vez por ano. A ronda ao vivo
   chama `_temporada_corrente` sempre que um jogo fecha, e o comentário ao lado dessa linha
   diz, por escrito, que pedi-la por ronda "era um pedido inteiro a confirmar o que já
   sabíamos". O `competitions.json` em disco já traz `"temporada": 5`.

Total evitável hoje: **196 de 3 399, ~6%**. Vale a pena fazer — o ponto 3 é gratuito — mas não
muda a forma do gráfico. Quem quiser mexer a sério no que pedimos à APL tem de olhar para as
fichas.

---

## O endereço de testes partilhado por engano (10/10/2026)

O dono partilhou `testes.hoquei.pages.dev` em vez de `hoquei.pages.dev` e ficou com pessoas a
usar o site errado. A primeira reacção — a minha e a dele — foi tratar isto como um problema
de endereço. Não é.

**Um site de ramo serve os dados do último commit, e nunca os do ciclo ao vivo.** Medido nesse
dia, às 13:40, com 36 jogos a decorrer e mais 39 no dia seguinte:

| site | dados de | atraso |
|---|---|---|
| `hoquei.pages.dev` | 10/10 12:37, `ao_vivo: true` | — |
| `versoes` e `regulamento` | 09/10 23:40 | 13 h |
| `testes` | 09/10 10:49 | **26 h** |

Quem seguiu aquele link não via **nenhum** dos 36 jogos do dia. Não era o endereço errado: era
a app a mentir a quem tinha um filho em campo.

### Porque é que a tranca é nossa e não o Cloudflare Access

A pergunta do dono foi se dava para ligar ao IAM da Google e escolher os contactos. Dá: o
Cloudflare Access faz isso, o plano gratuito do Zero Trust cobre 50 pessoas, o Google é um dos
métodos de entrada, e o Pages tem um `Enable access policy` que protege só as publicações de
pré-visualização. Confirmado na documentação, e continua a ser a escolha certa **se** um dia o
que se quiser for identidade a sério em vez de uma chave partilhada.

Para isto não serve, e por uma razão que não é técnica: o Access mostra a página de "acesso
negado" **dele**. Quem aqui chega por engano é precisamente a pessoa que mais precisa de uma
indicação, e essa página não lhe diz para onde ir. A nossa porta é a mesma coisa que o aviso:

* em letras grandes, que os resultados ali estão parados, e um botão para o site a sério com
  **o mesmo caminho** em que a pessoa estava — quem abriu um link para uma ficha quer aquela
  ficha, não a página inicial;
* a morada a guardar, escrita por extenso;
* e, pequena e dobrada em baixo, a caixa da chave.

### As duas decisões que não se adivinham a ler o código

**Só as navegações são travadas.** Um pedido que não é navegação — o `sw.js`, o manifesto, um
ficheiro de dados — passa. Parece um buraco e é a parte mais importante do desenho: quem
**instalou** o site de um ramo no telemóvel tem a app servida pela cache do *service worker*,
e os pedidos dessa pessoa nunca chegam à Cloudflare. A única forma de a alcançar é deixar o
service worker actualizar-se, apanhar a versão que traz o `SaidaDoRamo`, desinstalar-se e
mandá-la embora. Travar tudo selava essas pessoas no site errado para sempre, que é
exactamente o que se está a tentar desfazer. E não há secretismo a perder: os dados são os
mesmos que o site a sério publica a quem quiser.

**A porta falha fechada.** Sem `CHAVE_TESTES` definida no ambiente `Preview` não entra
ninguém, nem com cookie forjado. A alternativa — deixar passar quando falta configuração —
transformava um esquecimento no painel numa porta aberta sem aviso nenhum.

### O cookie, e a promessa da página de privacidade

Este é o único cookie do projecto. Nunca é posto em produção — a guarda é o `ehSiteDeRamo`, e
há um teste só para isso — e, mesmo num ramo, só aparece a quem escreveu a chave. A
`/privacidade` continua verdadeira onde é lida: no site que as pessoas usam.

### Contar quem ainda bate (pedido no mesmo dia)

*"Sim quero saber"*. A pergunta é uma decisão e não curiosidade: se daqui a uns dias ainda
houver gente a bater, o link anda a circular — num grupo, num favorito partilhado — e o dono
tem de avisar as pessoas directamente em vez de esperar que a porta resolva sozinha.

Tabela `porta(dia, ramo, evento, n)`, com `evento` a separar `aviso` (estranhos a ver a porta)
de `entrou` (o dono a usar a chave). Separados porque não se podem somar: sem isso, as visitas
dele a testar apareciam como pessoas perdidas. Quem já tem o cookie não conta — senão cada
clique dele era uma pessoa nova.

E não conta quem não é gente. Apanhei isto antes de publicar: as seis chamadas de `curl` que
eu próprio fiz a confirmar que a porta estava de pé teriam entrado no total, e o número diria
"ainda há gente a bater" quando era eu. O filtro é curto de propósito — não é segurança, é
tirar do caminho o que de certeza não é um telemóvel — e quem não manda `User-Agent` nenhum
também fica de fora, porque não há telefone que não o mande.

**E isto mudou quem garante uma promessa antiga.** O `ramo.yml` promete que o tráfego de testes
não entra nas contagens reais, e até agora isso era garantido por **não haver ligação à base
de dados** no ambiente de Preview. Essa ligação passa a existir, para esta tabela. Quem garante
a promessa agora é o `return next()` antecipado do `_middleware.js`, que trata os sites de ramo
e sai antes do contador do `visita`. É uma linha, e é o género de linha que se perde numa
reorganização sem ninguém notar — o que se notava, meses depois, eram os números reais
inflados em silêncio. Daí o teste chamar-se `A PROMESSA`, em maiúsculas.

> **Decidido a 12/10/2026: a ligação no Preview não se faz, e a tabela `porta` fica vazia.**
> O dono: *"em testes para já só estou eu, e é por aqui que vamos ficar"*. Sem outras pessoas
> no site de testes não há nada para contar, e a porta **funciona sem contar** — o
> `contarNaPorta` sai logo quando não há `env.DADOS`, e foi escrito assim de propósito.
>
> O que se perde é só a resposta por medição à pergunta de 10/10 — "o link errado ainda anda a
> circular?". O aviso continua a aparecer a quem se enganar, e continua a mandá-lo para o
> endereço certo; simplesmente não deixa rasto.
>
> E o que **não** se perde: o contador real de produção não depende disto. A outra leitura de
> `env.DADOS` no `_middleware.js` vive depois do `return next()` dos sites de ramo, logo é
> sempre no ambiente de Production, onde a ligação existe desde 09/10.
>
> Consequência que vale a pena deixar escrita: enquanto esta ligação não existir, **a promessa
> do `ramo.yml` volta a ser garantida pelas duas coisas ao mesmo tempo** — pela ausência da
> ligação *e* pela linha do middleware. Quem um dia ligar o Preview fica só com a segunda, e é
> aí que o teste `A PROMESSA` passa a ser a única rede.

### O defeito que isto teve, e que o dono apanhou na primeira tentativa

Ele definiu a `CHAVE_TESTES`, abriu o site de testes, e viu o `SaidaDoRamo` — **o aviso que
corre dentro da app, não a porta do servidor**. Mandou a imagem a perguntar o que faltava para
entrar. A resposta certa era: nada que ele pudesse fazer. Não havia entrada.

Duas causas, as duas minhas:

1. **O aviso não tinha caixa de chave.** Desenhei-o a pensar só em quem se engana no endereço
   e quer sair, e esqueci-me de que ele apanha na mesma quem tem a chave. Havia maneira de
   sair, não havia maneira de entrar.
2. **E mesmo com caixa, não chegaria.** O cookie que autoriza é `HttpOnly` — a app não lhe
   pode tocar — por isso, depois de passar a porta, o aviso voltava a tapar o ecrã por não
   saber que aquela pessoa já tinha entrado.

A correcção são três coisas pequenas: uma segunda marca no cookie, sem segredo lá dentro, só
para a app se calar; a caixa da chave no aviso; e o `desinstalar()` a devolver promessa, para
quem carrega em Entrar **esperar** que o service worker se vá embora antes de navegar — senão
a navegação com a chave era servida outra vez pela cache e nunca chegava à porta.

E há aqui uma lição sobre o desenho: o `_middleware.js` deixa passar os pedidos que não são
navegação para que um service worker instalado se possa actualizar e sair sozinho. Esse mesmo
buraco deixa-o buscar o HTML da app e continuar a servi-lo nas navegações — medido: um `curl`
sem `Sec-Fetch-Mode` ao `/` do site de testes devolve 21 referências a `_app/immutable`. O
aviso dentro da app não é um extra; **é a única coisa que trava quem tem a app instalada**, e
por isso tem de ser tão completo quanto a porta.

### Os dois testes que interessam, e a verificação deles

Nenhum destes se verifica a ler o código; verificam-se injectando o defeito e vendo quem cai.

1. **A porta a apanhar produção** fechava a app a toda a gente — é o pior que pode sair daqui.
   Pondo o `ehSiteDeRamo` a devolver `true` para tudo: falham três testes, passam os outros 30.
2. **A promessa das contagens.** Tirando o `return next()` antecipado: falha um, passam 32.

---

## B1.13 fecha-se sem uma linha de código (13/10/2026)

Ia abrir um PR para normalizar grafias de clube — era o item XS da lista, e o dono escolheu-o.
**Medi primeiro, e não há o que normalizar.** Das três grafias que eu tinha medido a 05/10:

| 05/10 | 13/10 |
|---|---|
| `HC LOURINHA` / `HC LOURINHÃ` | só existe `HC LOURINHÃ` — a APL corrigiu |
| `A STRUART HCM` / `A STUART HCM` | só existe `A STUART HCM` — a APL corrigiu |
| `AE FISICA D (B)` / `AE FISICA D B` | **nunca foi um erro** |

O terceiro par é o que interessa, porque eu classifiquei-o mal em Outubro. O parêntesis não é
uma grafia alternativa: é o **escalão**, e é assim que os Torneios Particulares nomeiam as
equipas. `AE FISICA D (B)` é a equipa *AE Física D* no escalão de Benjamins; `AE FISICA D B` é
a equipa *AE Física D B*, que é outra. Na mesma família há `(E)`, `(S)`, `(S13)`, `(S15)`,
`(S17)`, `(S19)` — e também `AE FISICA D B (B)`, que só faz sentido se o parêntesis for o
escalão. **Normalizar isto fundia duas equipas diferentes**, que é pior do que o problema.

E o dano que o item alegava não existe. Medido nos dados publicados:

* 86 nomes de equipa nos 37 ficheiros de prova, **86 chaves** no `emblemas.json`, **zero** sem
  emblema;
* 84 nomes nos jogos da agenda, **zero** sem emblema;
* as 22 variantes da AE Física apontam todas para `/emblemas/11.webp`, as três do A Stuart para
  `/emblemas/10.webp`. O emparelhamento por prefixo de clube já tolera as variantes.

Fica aberto o que sempre foi a outra metade do item e que não é uma grafia: o **slug estável**.
Hoje a identidade de uma equipa é o nome, e no dia em que a APL mudar um nome a equipa parte-se
em duas no histórico. Isso é a Fase 9, e paga-se quando houver histórico para partir.

**A lição é a de sempre neste projecto, e desta vez apanhou-me a mim:** o backlog dizia "medido
a 05/10" e eu quase o tratei como verdade de hoje. Uma medição tem data por alguma razão.

## Um review externo, verificado item a item (16/10/2026)

O dono pediu a outro agente um *code review* ao repositório e entregou-mo para avaliar. Está
bem feito e **as sete coisas que aponta são todas reais** — confirmei-as uma a uma contra o
código de hoje, e não contra o que ele diz. Fica aqui o que verifiquei, o que ele errou, e por
que ordem as faria.

**Foi feito contra o `46e1c87`, de 13/10 às 23:49 — treze commits atrás.** Não conhece nada do
que se fez desde então: a guarda do contador, o Mérito no ecrã da equipa, a publicação ao fundir,
a vigia no relógio, nem o `sugestoes.yml` a funcionar. Isso não invalida nenhum dos achados, mas
explica por que razão alguns mudaram de forma.

### O que confirmei

| | O quê | Como verifiquei |
|---|---|---|
| **R1** | O Worker `hoquei-observador` responde a qualquer pessoa, sem chave | pedido de fora ao `workers.dev`: **HTTP 200 e 8 224 bytes**, com `ent`, `horas`, `porDia`, `sempre` e `entradasHora` — exactamente as medições que o `/contagens` e a `/consola` protegem com a `CHAVE_CONTAGENS`. E `/observar` e `/verificar-aviso` estão abertos: forçam escritas na D1 e disparos de workflows com o `GITHUB_TOKEN` do Worker |
| **R2** | `comando_despejar` referencia cinco nomes que não existem | `uvx ruff check --select F821 src/` → **5 erros**, todos entre as linhas 112 e 129 do `cli.py`. O subcomando rebenta com `NameError` |
| **R3** | Sete ficheiros da interface usam `toISOString().slice(0, 10)` | `grep` confirma os sete. Em hora de verão, entre as 00:00 e as 00:59 de Lisboa, "hoje" é ontem |
| **R4** | A página de privacidade contradiz-se | linha 275: *"Não há servidor nenhum a receber opiniões"*. Linha 157: a contagem *"por amostragem — um em cada dez pedidos"* |
| **R5** | O `README.md` ficou no início do projecto | diz "39 testes", "`/web` por começar" e "três ecrãs". São 677 testes e sete ecrãs |
| **R6** | O `/sugerir` corre DDL em cada submissão | `CREATE TABLE IF NOT EXISTS` mais um `ALTER TABLE` antes de cada `INSERT` |
| **R7** | Os emblemas são pedidos fora da classe `Fonte` | `cli.py:783` chama `httpx.get` directamente, saltando o limite de um pedido por segundo e a contagem em `fonte.pedidos` |

### Três coisas que ele diz e que não são verdade

1. **"o `pyproject.toml` só activa `E`, `F`, `I`, `UP`, `B`, `SIM`"** — não activa nada: **não há
   configuração de `ruff` neste projecto**. A recomendação continua a valer, mas é acrescentar um
   linter, não ligar um que já lá está.
2. **O diagrama diz que a fonte é `placar.fpp.pt`.** É `{tenant}.assyssoftware.es` — ver o
   `fonte.py`. O diagrama não saiu do código.
3. **"Cron min-a-min" para o observador.** É de dez em dez minutos, e desde 09/10 vem do relógio
   porque os `cron` do próprio observador deixaram de disparar.

### E duas que ele não podia saber, e mudam a prioridade

**O R3 está adormecido até à primavera.** Portugal volta a UTC+0 a **25/10/2026**, e a partir daí
`toISOString()` e a data de Lisboa coincidem — o defeito desaparece sozinho e volta em finais de
março. Continua a ter de ser corrigido, porque é barato e volta de certeza, mas não está a arder.

**O R6 mudou de natureza hoje.** O DDL na Function existia porque criar a tabela de fora exigia o
`CLOUDFLARE_API_TOKEN` com âmbito de D1, que não tínhamos — está escrito no `sugerir.js`. **Hoje
já tem**, porque foi preciso para o `sugestoes.yml`. A premissa caiu, e o DDL pode sair.

### Por que ordem eu as faria — e não é a dele

Ele pôs a segurança em P0 e a documentação em P2. **Eu troco as duas**, e a razão é a regra
deste projecto e não uma preferência:

**Primeiro o R4, hoje.** A página de privacidade diz a quem usa a app que *"não há servidor
nenhum a receber opiniões"*, e desde 13/10 há: o texto é gravado na D1 e arquivado num
repositório privado. O `AGENTS.md` diz que um documento que afirma algo sobre o código se
corrige no mesmo commit, e dá esta página como exemplo. **Uma promessa que deixou de ser verdade
é pior do que um endereço aberto**, porque a pessoa não tem como saber. Três dias assim já é de
mais.

**Depois o R1.** É real e é a seguir: o que está exposto não são dados de pessoas — não há lá
identificador nenhum —, são as nossas medições de utilização e uma forma de queimar quota e
abrir registos. O caminho certo é o que o `worker/relogio` já usa para falar com o observador:
**ligação de serviço**, não chave partilhada. A `consola.js` é uma Pages Function e pode ter uma.
Isso fecha o `workers.dev` em vez de o proteger, que é melhor — e fecha também a tarefa B9.27,
que está aberta desde 10/10 à espera disto.

**Depois o R2 — mas com o linter, não só a correcção.** Corrigir cinco nomes é meia hora; o que
interessa é que **nada no CI olha para símbolos indefinidos**. Um `ruff check` no `ci.yml` fecha a
classe inteira, e este projecto já pagou duas vezes por defeitos que só se viam a correr. O
subcomando em si não é usado por ninguém: só aparece citado no `README.md`, que também está
errado.

**O R3, o R5, o R6 e o R7 a seguir**, por esta ordem de valor. O R7 é o mais pequeno de todos e
só dispara quando aparece um clube novo, mas é o único que toca na postura com a fonte, e essa
não se negoceia por tamanho.

## O catálogo de componentes, e porque é que ele não é um documento (18/10–12/11/2026)

O pedido chegou por email a 10/10/2026 e está aberto como [issue #4](https://github.com/pmontezinho17/ok4sticks-sugestoes/issues/4)
no repositório de sugestões: *"catalogar todos os componentes existentes na aplicação e criar
um documento que eu possa consultar. Calendário, tabela, cartão jogos, Bla Bla Bla. Eu tenho
de os ver a todos. Para poder identificar padrões e desenhar um a um."* O destinatário é um
designer gráfico, e o critério que o dono deu é **a facilidade de integração depois**, não a
beleza da entrega.

**O item não estava no backlog.** Verificado a 18/10: nem por ID, nem pelo texto do email, nem
na rastreabilidade — o issue existia e o backlog não sabia dele. É o primeiro pedido arquivado
à mão a 17/10 que ficou só do lado do GitHub, e fica registado aqui para não se repetir.

### Onde eu discordo do pedido, e o que fiz em vez disso

Um documento é a forma errada. Não por ser pobre — por ser uma **cópia** da interface. No dia
em que alguém mexe num ecrã, o documento fica errado e ninguém dá por isso; e um catálogo que
mente sobre uma cor é pior do que não haver catálogo. Foi exactamente o erro que este projecto
já pagou com o vault abandonado a 05/10.

O que existe em vez disso é uma **página gerada**, e a diferença não é de formato:

- as cores, as medidas, a lista de ícones e a dos crachás são **lidas do código** —
  `scripts/catalogo/tokens.mjs` lê o bloco `:root` do `+layout.svelte`, a paleta do
  `cor.svelte.ts` e os escalões do `CrachaEscalao.svelte`, e **rebenta** se não os encontrar;
- os 26 ícones saem de dentro do `Icone.svelte`, que é onde eles têm de continuar a viver;
- as 50 capturas (25 ecrãs × 2 temas) são tiradas pelo Playwright a 375×812, sempre com o
  mesmo dia de dados, para duas rondas se compararem.

Refaz-se em quatro comandos. Nada disto é commitado: seriam 19 MB de PNG por ronda no
histórico de um repositório público, e uma segunda cópia da interface a envelhecer ao lado da
primeira. O `scripts/catalogo/README.md` tem os comandos.

### Três medições que mudaram o que ficou feito

1. **A moldura do telemóvel ficava com 752 px e esmagava o texto para 169.** Uma coluna de
   grelha `auto` mede o conteúdo *máximo* da imagem — e as capturas têm 750 px de largura
   real, por serem de dupla densidade. A coluna passou a ser fixa em 375 px.
2. **O cromado fixo aparecia a meio da página.** Numa captura de página inteira o Playwright
   desenha o que é `position: fixed` onde ele está *no ecrã*, isto é a 812 px do topo — a
   barra de navegação atravessava a tabela do Mérito. Passam a `absolute` dentro de um `body`
   posicionado, e assentam no fim da imagem; a linha da dobra continua lá a dizer onde o
   telemóvel corta.
3. **O jogo com classificação não é o jogo terminado.** O separador da tabela só existe em
   jogos **por começar** — depois do apito ele dá lugar à cronologia e à ficha. Sondados
   quatro jogos antes de escolher os três que entram no catálogo.

### O designer recusou a primeira entrega, e tinha razão (19/10/2026)

O dono enviou-lhe o catálogo dos 25 ecrãs e a resposta veio no dia seguinte: *"o que me
deste não está errado mas é mais uma overview das páginas"*, *"eu assim não desenho páginas,
desenho apenas components, que depois irão formar as páginas"*, e — a frase que mais
importa — *"era bom o Claude dar os nomes a isto e separar primeiro, para que depois seja
fácil pedir-lhe para substituir"*. Mandou também o [Material 3](https://m3.material.io/components)
como referência do que esperava.

**O erro foi meu e é nomeável: entreguei o que era fácil de produzir em vez do que era
preciso para trabalhar.** Fotografar 25 ecrãs é uma travessia da app; catalogar 43
componentes obriga a decidir o que é um componente, a dar-lhe um nome que dure, e a
enumerar os estados em que ele tem de funcionar. A segunda coisa é a que torna possível
*"substituir"*, que era a palavra dele desde o início — está no email de 10/10 e eu li-a
como "ver".

A segunda versão inverte a ordem: **43 componentes, cada um com identificador, nome,
anatomia e estados**, recortados de onde vivem na app; os ecrãs ficam no fim, só para
mostrar onde encaixam. O identificador é a parte que faz o trabalho: `C09` é sempre a linha
de jogo, e é por ele que ele devolve e eu substituo.

### Terceira volta: o catálogo tinha ficado a descrever outra aplicação (12/11/2026)

Três semanas depois da segunda entrega, o dono pediu para rever o catálogo antes de o voltar
a enviar. Fui medir contra `origin/main` — **produção, 1.11** — em vez de olhar para o `dev`:
seis componentes `.svelte` novos e trinta e quatro alterados. O catálogo descrevia a
aplicação de 19/10.

**A lição não é "mudou muita coisa".** É que uma ronda de capturas que acaba com zero falhas
não prova nada. Quando as pílulas de escalão passaram a campos de selecção, a 21/10, o
selector antigo continuou a encontrar **alguma coisa** no mesmo sítio e a captura saiu
limpa — com os selects novos, debaixo do nome "Pílulas de escalão" e com a anatomia "pílula
Todos, pílula por escalão". Um designer a ler aquilo desenha a coisa errada com confiança. É
por isso que cada componente leva agora uma `anatomia` escrita: é o que se compara com a
imagem quando a captura não falha.

#### O que esta volta mudou

| | |
|---|---|
| **C04** | Era "Pílulas de escalão", passa a **campo de selecção** (`Escolha.svelte`). As pílulas desapareceram a 21/10 |
| **C05 e C06** | Eram "Separadores de texto" e "de ícone" — a mesma ideia em dois sítios. Há um `Separadores.svelte` só (C05); o C06 passa a ser a **faixa que se arrasta**, que estava escondida ali dentro |
| **C08** | Era "Interruptor de duas vias", que já não existe. É agora a **barra fixa de controlos** (`TopoFixo.svelte`), que apareceu no lugar dele |
| **C44–C51** | Oito componentes novos: antes do jogo, mérito deste jogo, legenda da classificação, aviso de actualização, caixa de novidades, convite para instalar, transmissão, faixa do site de testes |

Os cinco últimos **não são novos na aplicação — são novos no catálogo**. Só aparecem em
situações raras (uma versão nova, um iPhone por instalar, o site de testes) e tinham-me
escapado nas duas primeiras voltas. Nenhuma das duas rondas anteriores deu por isso, porque
nenhuma cruzou a lista do catálogo com a lista de ficheiros `.svelte` do repositório. Agora
cruza-se.

#### Três estados que não existiam nos dados, e um que não se alcança

O convite para instalar só aparece no iPhone, e o `decidirConvite()` decide pelo `userAgent`
e pelo `navigator.standalone` — que tem **três** valores que importam: `true` é "já
instalada", `false` é "Safari", e *não existir* é uma vista embutida. O capturador passou a
poder fingir um aparelho, e saem os dois convites. A faixa do site de testes decide-se pelo
anfitrião, e por isso é capturada em `testes.hoquei.pages.dev` — é a única imagem deste
catálogo que não vem de produção, e está marcada como tal.

O aviso de actualização (C47) **não se alcança**: precisa de um service worker a detectar
versão nova, e em desenvolvimento não há. A transmissão (C50) também não: a lista está vazia
por desenho. Ficam no catálogo sem imagem e com a razão escrita, que é melhor do que uma
imagem de outra coisa.

#### Um defeito meu, apanhado a medir

A página do catálogo tinha **deslocamento lateral a 390 px**: a amostra do maior degrau de
texto (`--t-placar`, 28 px) mede 413 px com `white-space: nowrap`. Estava lá desde a segunda
versão e ninguém tinha dado por ela, porque o `localhost` sem `<meta viewport>` apresenta uma
janela de 980 px e nenhuma emulação de telemóvel o corrige. Verificado depois: `scrollWidth`
igual a 390 e zero elementos a transbordar.

### Três armadilhas de captura, cada uma com uma ronda perdida

1. **`page.screenshot({ clip })` conta a partir do documento e `boundingBox()` a partir do
   ecrã.** Enquanto o alvo estava no topo as duas coincidiam; mal era preciso rolar para lá
   chegar, o recorte subia o tanto que a página tinha rolado, e a captura de "jogo por
   começar" trazia o cabeçalho do bloco em vez da linha. Passou a `locator.screenshot()`,
   que recorta o elemento e ainda espera que ele pare de se mexer.
2. **A faixa dos dias outra vez.** O aviso está no `AGENTS.md` desde que enganou um teste e
   o guia, e enganou-me na mesma: um selector solto no ecrã de Jogos apanha o dia vizinho,
   que está montado fora do ecrã, e a captura do bloco de escalão saiu com o cabeçalho da
   aplicação lá dentro.
3. **Um estado distingue-se pelo conteúdo, não pela posição.** `.linha:has(.golos)` é um
   jogo jogado, `.linha:has(.vivo)` é um a decorrer. Com `:first-child` a captura mudava de
   estado de cada vez que a jornada andasse.

### Os estados que os dados não têm, e como se mostram sem mentir

Dois estados reais do produto não existiam nos dados do dia: **o jogo a decorrer** (não
havia nenhum à hora da captura) e **a classificação calculada por nós** (medido a 19/10: das
23 provas com tabela, zero estão nesse caso — todas têm a oficial). Sem eles o catálogo
calava a cor `--vivo` e o rótulo de "não oficial", que são das peças que mais importam.

A saída foi reescrever a resposta do servidor antes de a página a ler, e **marcar a captura
como forçada**, com a razão escrita ao lado. A alternativa — mostrar sem dizer — tornava o
catálogo inútil para medir fosse o que fosse.

### Um componente que não está em uso

Ao percorrer os 43, o `SeletorCompeticao.svelte` não é importado por ecrã nenhum. Fica no
catálogo, sem captura e com a nota, porque existe no código; se voltar a ser preciso, é
aquele o desenho. E duas afirmações do catálogo que o código desmentiu: o "dia sem jogos"
não se alcança a usar a app — a fita só oferece dias que têm jogos — e "O Meu Clube" sem
equipas não mostra um estado vazio, mostra a grelha de escolher clubes.

### O que isto deixa decidido para quando o trabalho voltar

| o que ele devolve | onde assenta | o que custa integrar |
|---|---|---|
| ícones (`.svg`, grelha 20×20, traço 1,8, `currentColor`) | `web/src/lib/Icone.svelte` | colar, um ramo cada |
| crachás de escalão (`.svg`) | `web/static/escaloes/` | substituir o ficheiro |
| ícone da aplicação | `scripts/gerar_icones.py` → `web/static/icones/` | recortar três tamanhos |
| cores, aos pares claro/escuro | `:root` do `+layout.svelte` e `cor.svelte.ts` | medir contraste e verificar nos dois temas |
| ecrãs redesenhados | `web/src/lib/` e `web/src/routes/` | um item de backlog cada |

**O ícone da aplicação é o primeiro trabalho a sério que há aqui**, e é o mais fácil de
fechar: o que está no ar foi desenhado por um script em Python (`scripts/gerar_icones.py`,
um stick branco sobre amarelo torrado) e está marcado como provisório desde o W2.8. É uma
peça só, não depende de mais nada, e não mexe em nenhum ecrã.

---
## Sugestões de utilizadores — o lote de 16 a 20/10/2026

**Vinte e quatro sugestões**, vinte pela caixa "O que está mal" e quatro por email. Doze foram
escritas no sábado 17/10, o primeiro dia de jornada com a app na mão de pessoas que não o dono
— mais do que as três semanas anteriores juntas.

As palavras de quem escreveu ficam no arquivo privado `ok4sticks-sugestoes`. **Aqui estão as
nossas**, que é a regra do `AGENTS.md`: o registo público descreve a alteração, não cita quem a
pediu. Esta secção nasceu a 20/10/2026, **depois de o dono perguntar se as sugestões tinham
chegado a virar trabalho registado.** Não tinham: havia três PRs de código e zero itens de
backlog, e um pedido que só existe numa conversa é um pedido que se perde.

| | O quê | prioridade | tamanho | estado |
|---|---|---|---|---|
| S1 | Calendário da equipa: casa/fora saía do primeiro jogo do dia e mentia nos outros | must | S | ✅ 20/10 — a célula só afirma um local quando o dia concorda; 67 dias desta época estavam errados |
| S2 | Lista de marcadores: o total não dizia que era de vários jogos | must | XS | ✅ 20/10 — chave antes da lista, com os jogos contados. Os dados estavam certos: 414 fichas para 414 jogos |
| S3 | Chegar à equipa pelo emblema, e não só pelo nome | must | M | ✅ 20/10 — na ficha de jogo. **Não** na lista: ali a linha abre o jogo e um segundo alvo só faz o dedo falhar |
| S4 | Um jogo por disputar não abria nada | must | S | ✅ 20/10 — abre a ficha, no separador de Informações, com hora e recinto |
| S5 | Voltar na ficha de jogo leva ao ecrã de jogos e não a onde se estava | **must** | S | ✅ 21/10, na 1.8 — a seta volta para onde se estava |
| S6 | Mostrar a jornada no calendário | should | S | ✅ 09/11 em produção na 1.11 (entregue no #155; a sugestão #1 do arquivo privado fechada nesse dia) — no mês da equipa, por baixo de cada jogo, `J5` para a 5.ª jornada (`jornadaCurta` em `lib/calendario.ts`, com teste contra as jornadas publicadas). As rondas de Taça e os torneios, 74 de 805 jogos, ficam sem sigla. A competição já agrupava o calendário por jornada desde 01/10. **E nas listas de jogos**, a pedido do dono a 04/11: a do dia, a da equipa e o Resumo, por baixo da hora de cada jogo. A agenda ganhou o campo `jornada` (zero pedidos, +1,2 KB comprimida); em cada jogo e não no cabeçalho da série, porque 12 dos 353 dias-série têm jornadas misturadas |
| S7 | Notificações escolhíveis: golos, início, intervalo, resultado final | should | L | aberto — é a Fase 5, que depende da Fase 9 |
| S8 | Escolher o idioma da aplicação | could | L | aberto |
| S9 | Catálogo dos componentes, para entregar a um designer | should | M | 🟡 segunda entrega a 19/10, por componente e não por página — ver "O catálogo de componentes" acima. Falta o trabalho do designer voltar |
| S10 | As competições nacionais: o Placard, a 2.ª e a 3.ª divisão, os femininos (arquivo privado, #6) | should | L | 🟡 **em construção desde 17/11**; plano a 09/11, pedido do dono: por fases, e não tudo de uma vez — ver [11-ligas-nacionais.md](11-ligas-nacionais.md). **A fonte é a plataforma da FPP**, o mesmo programa da APL: o raspador leu as 18 competições de 2026/27 sem mudar uma linha — 1 566 jogos, 154 equipas, e a ficha do Placard inteira. **E o mesmo servidor** (85.152.58.11): o limite de um pedido por segundo passa a ser partilhado, e com o ciclo ao vivo de hoje os domingos de novembro chegavam a 25 jogos ao mesmo tempo, 0,83 pedidos/s. Por isso o ao vivo nacional fica para a fase 2, pela página "Jogos do Dia" do `hp.fpp.pt`: um pedido de 30 em 30 s para todos os jogos, noutro servidor. O `hoqueipatins.pt` não se usa — é trabalho editorial de terceiros sobre os mesmos dados. **Decidido pelo dono a 09/11:** essa fonte; a FPP fica a saber antes, por um email dele (rascunho em `docs/email-fpp.txt`), e a fase 1 só vai a produção depois de o email sair; e a fase 1 é **o Placard com ao vivo**. Antes de construir, mede-se o atraso da "Jogos do Dia" em relação à ficha: **aprovado para sábado 21/11**, ~670 pedidos ao `hp.fpp.pt` e ~250 ao servidor partilhado, pelo workflow "MEDIÇÃO · Atraso da Jogos do Dia da FPP", que chega ao `main` com a entrega de 16/11 **A 17/11 o dono enviou o email à FPP e juntou a 2.ª e a 3.ª divisão à fase 1** — os pedidos de seniores que se repetem no arquivo são de clubes fora do Placard (#27, #39, #42). O Feminino fica para depois. Construção no ramo `feat/placard-fase1`. |
| S11 | O balão de sugestões tapa resultados | should | XS | ✅ 26/10 em produção na 1.9 (#113, entregue no #115) — depois de rolar, encosta-se à margem com uma ponta de 12px, que cabe inteira nos 14px de margem da página (medido a 375×812). Esconder só enquanto se rola não resolvia: parado é quando se lê |
| S12 | Agrupar os jogos do dia por hora, escalão ou clube | could | M | ✅ 21/10, na 1.8 — por escalão, hora ou pavilhão |
| S13 | Pontuação de forma de 0 a 100 por equipa (arquivo privado, #11) — passou a **"Antes do jogo"**, em três fases, por decisão do dono a 06/11 | should | L | 🟡 **fase 1 a 06/11 no ramo** — um separador na ficha dos jogos por disputar, aberto por omissão: forma dos últimos 5 de cada equipa, confronto directo desta época, a época lado a lado com o lugar na série, e as sequências (marcou primeiro, ao intervalo, em curso). Feito no raspador, `prejogo/<id>.json`, a partir das fichas em disco: **zero pedidos à APL**. Também nos Benjamins e Escolares, a pedido do dono; fora só os Torneios Particulares. ✅ validada pelo dono a 06/11 (#165, #166, #167: as bolas e a lista da forma do jogo mais antigo para o mais recente, e um teste que garante que uma fase nova conta as anteriores). **Fase 2 a 06/11 no ramo:** golos marcados e sofridos em cada quarto do jogo, escritos em minutos a partir do formato (as partes vão de 8 a 25 minutos), disciplina — faltas de equipa e cartões azuis por jogo, vermelhos, penáltis e livres directos marcados — e os treinadores: o do último jogo, o que a equipa fez com ele, e as vezes que os dois se defrontaram esta época em qualquer escalão. Medido a 06/11 nos 260 prejogo: os 16 083 golos das equipas caem todos num quarto, todas as equipas com jogos têm treinador, e em 164 jogos os dois treinadores já se tinham defrontado. **Ajustes do dono a 07/11, no site de testes:** os golos por parte do jogo — duas, ou quatro nos Benjamins e Escolares — em vez de quatro períodos com minutos; e uma caixa por análise. **E outra vez a 07/11:** a forma recente lado a lado numa vista só, sem botões, do jogo mais recente para o mais antigo, com o último jogo marcado e o resultado mais pequeno do que o emblema; o separador fica depois do jogo, a seguir aos Eventos e sem abrir por omissão, com os números de antes dele (decisão do dono a 07/11: 459 dos 524 jogos disputados têm-no, os outros 65 são jogos em que nenhuma das equipas tinha jogado); e as percentagens de cada parte a somar sempre 100 — arredondadas uma a uma, 118 das 384 colunas de quatro partes davam 99% ou 101% (medido nesse dia; nas de duas partes, nenhuma). **Fase 3 retirada do `dev` a 07/11, por decisão do dono — *"não quero ter por agora a previsão"*. Fica no ramo `feat/previsao`, num PR à parte, pronta a voltar; o que se segue descreve-a como estava.** Fase 3 a 07/11 no ramo: a previsão de vitória, empate e derrota, no topo do separador — *"isto é apenas uma previsão"*, nas palavras do dono, e o que se lhe exige é não mentir sobre a própria confiança. A média de um Elo com margem e de golos esperados **ajustados ao adversário** (o modelo de Maher, base do Dixon-Coles), afinada com um expoente (`probabilidade.py`). A primeira versão contava os golos sem olhar a quem, e o dono apanhou-o no mesmo dia: 67% ao CD PAÇO ARCOS A contra o AD OEIRAS A, inflado por um 24–0 e um 26–0 ao SC TORRES — *"não faz sentido num jogo entre duas equipas boas"*. Ajustado, esse jogo fica 55–9–36. Medida a 07/11 prevendo cada mês só com os anteriores, em 331 jogos de outubro e novembro: o favorito ganhou 81% (47% sem modelo; 80% na primeira versão), log loss 0,487 (era 0,512). Limitar as goleadas aproximava aquele jogo mas tirava acerto, e foi posto de parte. Ainda a 07/11 o dono apontou outro: AE FISICA D A–PAREDE FC A, 16–3–81 e acabou 2–2. A causa era um 0–10 de castigo — a APL dá 10–0 contra quem comete uma irregularidade, como alinhar um jogador ainda não inscrito (explicação do dono) — com os dez golos no mesmo segundo e sem marcador; sem os 6 resultados assim da época o modelo deixa de aprender com eles, esse jogo fica 29–6–65, e o acerto sobe para 80,5% nos 406 jogos (84% em outubro e novembro). Continuam na forma e na época, porque contam na classificação. Nunca 100% contra 0%: nenhuma parte abaixo de 1%. Para afinar: `uv run python -m hoquei.cli probabilidade --destino …`, que mede sem pedidos, e o `test_probabilidade.py` falha se a calibração se estragar. Tentado e posto de parte: a força do clube noutros escalões e encolher o empate, ambos afinação sobre ruído. **O que se mediu a 06/11 e decidiu a forma:** um número de 0 a 100 mede força e não forma, e nenhuma das cinco apps que o dono trouxe o mostra — mostram a sequência de resultados e a probabilidade. Contra os 308 jogos oficiais em que as duas equipas tinham pelo menos 2 jogos, prevendo cada um só com os anteriores: a casa ganha 50%, mais pontos por jogo acerta 71%, melhor diferença de golos por jogo 79%, um Elo com margem 79%; 11 empates em 308. Ficam de fora, por não haver dados: remates, posse, xG, lesões; as defesas estão em 141 de 521 fichas, e uma percentagem com um quarto dos jogos não se mostra. E tudo o que tenha a forma de uma aposta. **A 07/11, depois de validada a fase 3,** o separador passou a chamar-se **Pré-jogo**, com uma prancheta por ícone: as quatro barras liam-se como mais um gráfico ao lado do pódio da classificação |
| S14 | ~~Pavilhão errado num jogo de sub-17~~ | — | — | ❌ **não é defeito nosso**: eram dois jogos do Torneio Abertura de 19/09, disputado todo no pavilhão do Alenquer, onde a equipa de fora era nominalmente "casa". Verificado contra o estado publicado às 10:20 de 17/10 |
| S15 | Abrir a morada do pavilhão no mapa | should | S | aberto — o `recintos.json` já tem as moradas |
| S16 | Tabela de classificação: clicar no clube **já funciona** e as pessoas não dão por isso | should | S | ✅ fechado pelo dono a 04/11, sem código: o link já existia e a 1.8 explicou-o nas novidades. Não é um link a faltar, é uma área de toque que não se dava a conhecer |
| S17 | A caixa de opinião separa a **sugestão** da **pergunta** — pedido do dono a 26/10, não de um utilizador | must | S | ✅ 26/10 em produção na 1.9 (#110, entregue no #115) — a sugestão segue para o arquivo privado como antes; a pergunta abre o email da pessoa e não grava nada nosso. Critério: o dono recebe uma pergunta do site de testes no Gmail e responde-lhe com um "Responder" |
| S18 | Jogos de quatro partes (Benjamins, Escolares e, na Taça APL, sub-13 e sub-15) mostravam duas nas Informações — aviso de um treinador a 26/10 | must | S | ✅ 26/10 em produção na 1.9 (#112, entregue no #115) — o boletim da APL só tem duas casas; as quatro saem da cronologia, e só quando as contas batem com o boletim. Medido: 86 jogos de quatro partes, 82 com boletim, os 82 batem nos golos e nas faltas. E os 12 jogos terminados **sem** boletim (4 de quatro partes, 8 de duas) passam a ter a tabela tirada da cronologia, que bate com o resultado nos 12 |
| S19 | O Mérito de cada jogo à vista: um separador na ficha com a conta regra a regra, e uma linha com duas barras por baixo de cada jogo disputado nas listas — pedido do dono a 27/10, a partir do 10071 (21–5 no jogo, 1–11 no Mérito) | should | M | ✅ 02/11 em produção na 1.10 (#128) — 27/10 no `dev`: — os dados no `main` (#118: o resumo na agenda, 79 jogos, 3,8 KB), a app no `dev`. Só as regras que deram pontos. Critério: no site de testes, a lista dos Benjamins mostra a linha em todos os jogos com Mérito e a soma do separador bate com o total publicado — há um teste que o exige nos 79 |
| S20 | Escolher **qualquer** série no ecrã de uma competição, e não só "todas" ou "a da minha equipa" — sugestão de 29/10 (arquivo privado, #38), que o dono quis fazer a 31/10 | should | S | ✅ 02/11 em produção na 1.10 (#128) — 31/10 no `dev`: no `dev` — uma fila Todas, A, B… com a estrela vazia na série de uma equipa seguida, em `lib/series.ts` com teste contra os dados publicados. Até aí a escolha só aparecia a quem tivesse uma favorita lá dentro. No mesmo pacote, a pedido do dono (*"temos de ter a aplicação uniforme"*): os separadores da competição e da equipa passam aos ícones da ficha de jogo, num só componente (`lib/Separadores.svelte`). E apareceu um defeito em produção ao medir: **a seta de voltar perdia o separador** na página da equipa (Jogos → jogo → voltar dava Resumo), porque o `replaceState` do SvelteKit guarda na história o endereço anterior — ver `lib/endereco.ts`. **Segunda volta no mesmo dia, depois de o dono ver no site de testes:** a barra de ponta a ponta e com o nome por baixo de cada ícone; o ícone dos Jogos redesenhado como um rinque, porque o placar não se percebia; a série e as colunas lado a lado em duas listas nativas (`lib/Escolha.svelte`, o mesmo componente dos filtros da lista de jogos); e a legenda das colunas uma vez só, no fim das tabelas (`lib/LegendaClassificacao.svelte`), em vez de uma por série. **Terceira volta, a 31/10:** o título e a barra da competição e da equipa ficam colados por baixo do cabeçalho ao rolar (`lib/TopoFixo.svelte`); os controlos da equipa (vista, prova, colunas) passam às mesmas listas lado a lado; e a barra de baixo deixa de se apagar numa ficha de jogo ou numa equipa — acende a secção de onde se veio (`lib/seccao.ts`, com teste). **E o deslizar:** a `lib/Faixa.svelte` passa a servir a competição e a equipa; estica-se até à barra de baixo (medido: num dia com dois jogos acabava aos 424px, e a barra começava aos 759px, por isso o gesto só pegava por cima dos jogos); nos três ecrãs da barra, arrastar para lá do fim levava ao menu vizinho, e o dono testou-o e **tirou-o** no mesmo dia (*"prefiro que não mudes entre menus inferiores"*). Ao testar no telemóvel, o dono não conseguia deslizar por cima do Plantel: uma caixa com `overflow-x: auto` fica com o arrasto mesmo quando não rola. Agora só rola quando não cabe (`lib/rolar.ts`); e para as tabelas de pontos caberem, o lado das células desceu para 0.2rem e o nome encolhe com reticências na vista simples. Medido a 360, 375 e 412px nas quatro provas regionais: nenhuma tabela simples rola; a 360px cortam-se dois nomes |
| S21 | O calendário da equipa num separador próprio, entre os Jogos e a Classificação — pedido do dono a 31/10: era uma segunda vista dentro dos Jogos, escolhida numa lista, *"e só quem sabe (e que tenho a certeza de que são poucos) é que acede"* | should | S | ✅ 02/11 em produção na 1.10 (#128) — 31/10 no `dev`: no `dev` — os endereços antigos `?aba=jogos&vista=calendario` abrem o separador novo; os dois passos do guia que levavam aos Jogos e ao calendário passam a apontar para os separadores. Ícone: o mesmo calendário da competição, para a mesma palavra ter o mesmo desenho; ficaram duas alternativas mostradas ao dono (com os dias marcados, e com a bola num dia) |
| S23 | As defesas dos guarda-redes — pedido de um utilizador por email a 01/12/2026, sobretudo nos Sub-15 e Sub-17; antes dele, um pai de um guarda-redes dos Escolares a 09/11 (arquivo privado, #46), que pedia os golos sofridos por jogo | should | S | 🟡 02/12 no `dev`. **A mesa só regista as defesas de penálti e de livre directo:** a coluna "Defesas" da ficha conta os "Defendido por" da cronologia. Medido a 02/12 nas 757 fichas publicadas: as 195 com defesas têm todas pelo menos um falhado, e nenhum jogo tem mais defesas do que falhados (298 em 470 falhados e 665 batidos). **Isto corrige uma conclusão de 06/11**, a de que "só 141 de 521 fichas registam defesas" por esquecimento da mesa: uma ficha sem defesas é um jogo em que nenhum foi defendido. Três coisas: o D da ficha e do plantel diz o que conta; a competição ganha um **separador Guarda-redes**, ao lado dos Marcadores, com um quadro de guarda-redes e outro por equipa. A primeira versão pô-los dentro dos Marcadores, numa lista à escolha, e o dono recusou-a a 02/12 — *"eles não são marcadores"* — porque queria uma área dedicada, para eles se sentirem valorizados; o separador só existe onde alguém defendeu. No mesmo dia o dono pediu um **interruptor Jogador/Equipa** — o dos enfeites de Natal, agora `lib/Interruptor.svelte` — no lugar da série, com a série à direita, nos Guarda-redes e nos Marcadores; nos Marcadores, a vista por equipa soma os golos dos jogadores (`lib/marcadores.ts`), e por isso conta os marcados em campo: medido a 02/12 em 1638 lados de jogo, 1631 batem com a soma, e dos 7 que não batem 6 são faltas de comparência de 10–0. O interruptor aparece sempre nos Guarda-redes: a primeira versão escondia-o enquanto o quadro não trouxesse `defesas_por_equipa`, e o dono deu pela falta no site de testes no mesmo dia, onde os quadros ainda eram os antigos; agora, num quadro antigo, a vista Equipa soma as defesas dos guarda-redes de cada equipa, sem os sofridos. No quadro por equipa ficam os que sofreu e os que defendeu — por equipa, porque a ficha não diz quem estava na baliza nos que deram golo; campo novo `defesas_por_equipa` no `scorers/`. E a cronologia diz "Penálti defendido · defesa de X", lido do `texto` do evento. **Zero pedidos, também para os jogos passados:** o "Defendido por" já vinha no `texto` publicado (312 dos 489 falhados a 02/12), e por isso os 289 pedidos que cheguei a propor para reler as fichas antigas não foram precisos. Medido a 02/12: cada "Defendido por" é um jogador da equipa que sofreu o lance, com defesas nessa ficha (`guardaRedes.test.ts`) |
| S22 | Quem jogou cada período, nos Escolares e Benjamins — sugestão do dono pela app a 07/11 | should | M | 🟡 **08/11 no ramo, para a entrega 1.11 de 09/11** — decisão do dono no mesmo dia, depois de ver as grelhas verdadeiras de cinco jogos (o 9988 com 9 `J`): *"também não vejo problema em entrar já na release de segunda"*. Dentro do separador **Equipas**. A 07/11 foi um separador próprio, o "Em pista", escolhido entre quatro simulações; a 08/11 o dono achou que eram separadores a mais (sete nestes jogos, 53px cada a 375) e escolheu, entre cinco simulações de junção, a tabela de sempre com quatro quadradinhos a seguir ao nome: cheios onde o atleta jogou, amarelo inteiro em quem entrou a meio (o `J` da ficha, **sem a letra**: num período com golos o número tomava-lhe o lugar, e o `J` é "Jogos" em três tabelas da app — decisão dele no mesmo dia; no escuro o amarelo sobe a `#a16207`, 3,5:1 do cartão e 2,56:1 do verde, porque o `#fcd34d` vivo ficava a 1,33:1 do verde), e os golos desse período **em número** dentro do quadrado — bolas uma a uma não cabiam, medido nos 110 jogos destes escalões um atleta chegou a 7 golos num período de 8 minutos. Pedidos dele para caber **sem rolar** a 375: golos e assistências numa célula (`1G/1A`), nome mais pequeno (primeiro e último), sem a palavra "parte" no cabeçalho, sem as frases de conclusão por cima das tabelas nem os avisos amarelos do `J` (a legenda chega). Medido a 375: a tabela de sempre com os quadradinhos ocupava 419px num cartão de 344; ficou em 344, também no pior caso inventado (`14G/3A`, penáltis, livres e dois cartões), porque é o nome que cede; 34 dos 1 944 nomes ficam com "…". Os outros escalões não mudam. A grelha passou a publicar-se, decisão dele a 07/11 (ver "Porque é que a grelha por criança nunca era publicada"). Custo: zero pedidos nos jogos novos; das 109 fichas com Mérito, 62 enchem-se na releitura semanal e **47 pedem-se uma vez** (`_em_pista_por_preencher`), confirmados pelo dono depois de eu ter contado 26 por engano. **A 10/11 o dono abriu os Escolares em produção e não viu a grelha:** 47 fichas com ela e 73 sem, todas de 31/10 a 08/11, à espera da releitura de 14–16/11. Escolheu pagar os 73 pedidos de uma vez, e a regra deixou de olhar para a data — qualquer ficha com Mérito e sem a chave pede-se uma vez. Ainda não se sabe se a grelha se preenche durante o jogo ou só no fim: os quadradinhos aparecem quando ela aparecer. A tarefa agendada que o devia medir a 07/11 nunca correu (ficou à espera de autorização); desde 09/11 mede-o o ciclo ao vivo, com **zero pedidos**: uma linha `grelha #id …` no registo por ronda e por jogo destes escalões, só com contagens por período (`resumo_ao_vivo`). Sai quando a resposta estiver aqui |

**Cinco das vinte e quatro não pedem nada** — são agradecimentos. Um delegado há 25 anos
escreveu *"nunca houve nada assim"*. Não entram em backlog nenhum e ficam aqui registadas
porque são a melhor medição que este projecto tem sobre se vale a pena continuar.

**A lição de processo, e é a mais cara deste lote:** o código de S1 a S4 ficou pronto antes de
qualquer destes itens existir. Fechar o ciclo não é publicar — é o pedido ficar escrito num
sítio onde o próximo a passar o encontre.

## Auditoria externa a dois modelos, verificada contra o código (29/11/2026)

Um colega do dono fez uma auditoria ao repositório público com o seu próprio arnês: quatro
revisores Claude redigem e um Codex, só de leitura, concorda, corrige, rejeita ou acrescenta,
até haver acordo. Saíram **53 problemas** (0 críticos, 11 altos), em três eixos — F de
funcional, T de técnica e U de interface — e **14 ideias** (I). Os IDs abaixo são os dela,
com a letra dela; não se confundem com os nossos porque cada um traz sempre esta secção ao
lado.

**Confirmei sete dos onze altos contra o `main` de 29/11, e são todos reais.** O "67/67
acordadas" do documento mede consenso entre os dois modelos, e não acerto; o que lhe dá valor
são as provas que cada achado traz.

**E num deles ela viu melhor do que eu.** Na manhã de 29/11 cheguei sozinho à causa da #224 —
a regra de desempate era nossa, não da APL — e escrevi uma correcção (o #247) sem ir ver o
`dev`. **A correcção já lá estava desde 21/11**, medida nas 49 tabelas desse dia, com uma regra
melhor do que a minha ("fase acabada" falha zero; a minha, "todos os jogos entre elas", falhava
uma). O F6 diz exactamente isso: o reparo estava há oito dias no `dev`, contra a regra de que o
que repara vai directo ao `main`. Fechei o #247 e levei a do `dev` (#251). **A lição:** antes de
escrever uma correcção no `main`, ver se o `dev` já a tem — `git log origin/main..origin/dev --
<ficheiro>`.

**Onde discordo:** a gravidade do T1 e do T2 ignora quem pode atacar. Os dois exigem permissão
de escrita no repositório, e num repositório de um dono só quem a tem já pode fazer tudo. São
médios. Fazem-se na mesma — o T1 são dez minutos. **E onde ela ficou aquém:** o T3 é mais grave
do que diz. Um anónimo a disparar o `aviso.yml` em ciclo é carga nas Actions de uma conta que a
GitHub tinha sinalizado na véspera. Era o R1 da revisão de 16/10, e ficou por fazer.

**Foi feita antes do incidente de 28/11, ou sem o conhecer**, e por isso não pondera que o T4,
o T5, o T9, o T11 e o T17 vivem todos nas Actions que vamos deixar. Esses entram na
reestruturação como critério de aceitação, e não como remendo.

**E é toda leitura de código.** Os U precisam de ser confirmados a 375×812 com dados reais
antes de se mexer, como manda a regra deste projecto.

### Para onde vai cada um

| Grupo | IDs | Estado |
|---|---|---|
| **Em PR a 29/11** | para o `main`: **F2** (#248), **T3** (#249), **F6** (#251), **T1** (#256), **T14** (#262) · para o `dev`: **F5**/U6 (#252), **U2** (#254), **U7** e o cabeçalho do **F4** (#255), a fuga de CSS do **U1** (#257), **U3** (#258), **T6** (#259), **F3**/T7 (#260), e as novidades (#261) | a validar pelo dono |
| **Já, a seguir** | **F4** — um jogo "ao vivo" que deixou de receber novidades: 20 min sem dados novos, medido a 29/11 contra quatro dias de jogos (o maior buraco normal foi 16 min) · **F1** — retirar um nome a pedido não sobrevive à ronda seguinte · **U1**, a outra metade — tirar a bolha das listas de jogos, ou começá-la recolhida · **F7** — horas `00:00` provisórias como reais · **T13** — dois `Cache-Control` nos `.ics` | o F1 e o U1 pedem uma decisão do dono; a ordem é a dos doze passos da auditoria, que eu tinha desarrumado sem o dizer — o dono apontou-o |
| **Na reestruturação "GitHub só código"** | **T2**, **T4**, **T5**, **T9**, **T11**, **T17**, **T18**, **F12** | critérios de aceitação do desenho novo |
| **Ligas nacionais** (sessão dos seniores) | **F9**, **F10**, **I6** | entregues a essa sessão |
| **Por confirmar no browser** | **U4**–**U20** (menos U6 e U7), **F15** (= U18) | antes de qualquer correcção |
| **Depois** | **F8**, **F11**, **F13**, **F14**, **T8**, **T10**, **T12**, **T15**, **T16** | sem urgência |

**Das ideias**, a melhor relação custo-valor é a **I1**, alertas de mudança de hora ou pavilhão:
compara a agenda anterior com a nova e não custa um pedido à APL. A **I5** (Web Push) muda a
política de privacidade e precisa de guardar subscrições; fica para depois.

### O que se leva do método

A G6 Independent review do nosso método pede um revisor de outro modelo, e temos trabalhado a
solo. Proposta: uma revisão cruzada, com o Codex só de leitura, ao PR semanal do `dev` para o
`main`, com cada problema no formato desta auditoria — prova (ficheiro e linha, comando ou
número), estado (`produção` ou `só no dev`) e esforço. Uma corrida por semana, na entrega de
segunda-feira. **Por decidir pelo dono.**

## As leituras à APL passam a seguir os jogos, e não o relógio (16–17/12/2026)

O dono, a 15/12: *"se fosse um humano a fazer isto, só quereria ver o resultado das tabelas de um
escalão após todos os jogos desse escalão terem terminado"*. A análise por cenários está na
conversa desse dia, e o que conta dela é isto: **depois de arrumadas as rondas, o ciclo ao vivo é
~95% dos pedidos**, e as rondas completas a horas fixas eram quase todo o desperdício que sobrava.

**Decidido pelo dono a 16/12/2026:**

| | decisão |
|---|---|
| tabela | uma por prova, **depois do último jogo dela nesse dia** — e não no fim do dia: custam o mesmo (1 pedido por prova que jogou) e a primeira fica certa mais cedo |
| cadência ao vivo | **30 s**, como está |
| a ronda ao meio-dia | **não**: em vez dela, **1 pedido à agenda da fonte no início de cada bloco de jogos**. Medido: nas 200 versões da agenda de 01/10 a 13/12 (1 264 jogos), depois da ronda da noite, 1 jogo entrou no próprio dia, 2 saíram, 0 mudaram de hora |
| a agenda da fonte | pode gastar-se um pedido a testá-la. Feito a 16/12, 23:45: **funciona** — 50 jogos de sete dias, de 17 provas, num pedido. O "não serve para nada" de 18/09 está corrigido em `docs/01` |

**Os itens, por ordem:**

| ID | o quê | critério de aceitação | estado |
|---|---|---|---|
| A1 | o ciclo ao vivo sobrevive a uma volta que falha, e o erro fica escrito | uma excepção numa volta não acaba a corrida; o `/estado` mostra o erro, o sítio e a hora | ✅ PR #340 para o `main`, 17/12 |
| A2 | ler a agenda da fonte e compará-la com a nossa | `parsers/agenda.py` e `agenda_da_fonte.py`, testados sobre a página real de 16/12 | ✅ PR #341, 17/12 |
| A3 | a agenda no início de cada bloco de jogos | 1 pedido; um jogo que entrou ou mudou de hora hoje entra no plano; um que sumiu pede o calendário da prova dele, e só esse | ✅ no `dev`, 17/12 — `contentor.inicio_do_bloco`; o plano novo segue para o despertador (`planoDaCorrida`) |
| A4 | a ronda da noite lê a agenda em vez dos 65 calendários | os calendários só das provas que a comparação aponta, e todos na varredura de segunda-feira; com a agenda vazia ou estranha lêem-se todos, como hoje | ✅ no `dev`, 17/12 — `leituras.da_noite` e `publicar --calendarios`; cada leitura fica em `medicoes/agenda_da_fonte.jsonl` |
| A5 | a tabela de cada prova depois do último jogo dela no dia, e não nas rondas | 1 pedido por prova que jogou; nenhuma ronda completa durante o dia | ✅ no `dev`, 17/12 — `comp/<id>.json` ganha a chave `tabela_depois_do_ultimo_jogo` |
| A6 | depois do jogo, só a ficha até o boletim chegar | no máximo 4 pedidos por jogo, de 10 em 10 min; sai a ronda completa de 40 min depois | ✅ no `dev`, 17/12 — o `cli fichas`, e não um `publicar` (ver `docs/02`) |
| A7 | o intervalo por escalão | a regra sai de 2–3 fins-de-semana de medição ("medir os intervalos") | a medir desde 14/12 |
| A8 | o planeador como função pura, com os quatro cenários como testes que contam pedidos | 1 jogo ≈ 105; 4 a horas diferentes ≈ 410; domingo de 27 ≈ 2 650; dia sem jogos = 1 | ✅ no `dev`, 17/12 — `leituras.custo_do_dia`: 100, 397, 2 638 e 1, fixados em `test_leituras.py` |

Cada um vai ao `dev` com o ensaio antes e depois, e a produção só depois de validado no site de
testes. **A3 a A6 e A8 foram juntos ao `dev` a 17/12**, num só PR, porque partilham a mesma peça —
ler calendários do disco —, provada por um teste que publica a árvore inteira dos dois modos e
compara ficheiro a ficheiro. O que se mede no site de testes: os pedidos da noite num dia em que a
agenda bate (o esperado é 1, mais fichas e tabelas que a noite reveja), o registo
`medicoes/agenda_da_fonte.jsonl` contra os jogos que de facto mudaram, e quantos jogos ficam
`sem_boletim` ao fim das quatro fichas. Pelas contas de 16/12 não fica pronto para a entrega de 21/12, e entre o Natal e 09/01 quase
não há jogos: a entrega proposta é a do início de janeiro.

**Adiado por decisão do dono a 17/12/2026 — o aviso da cadeia fora da GitHub.** O observador já
corre na Cloudflare; só a última perna, a notificação, é uma issue aberta pelo "PRODUÇÃO · Aviso da
cadeia", porque a atribuição era a única forma gratuita de lhe chegar um email (secção de 09/10,
acima). A proposta era um Web Push do Worker para a consola instalada no telemóvel dele, e o
observador a vigiar o sinal de vida do contentor em vez da idade dos dados — dos 7 alertas de 14 a
16/12, só 2 eram paragens a sério. Resposta: *"deixa as notificações para outra altura"*.

## Uma ficha de outro dia não é o resultado do jogo (17/12/2026)

A 11/12/2026 o 10121 (CRIAR-T GD–SC TORRES, sub-13, 21:00) tinha na APL a ficha de quando
estivera marcado, **01/12 às 11:00, "Jogo Terminado" 0–0** — um jogo adiado cuja ficha ficou. O
calendário da APL dava o mesmo 0–0. Três efeitos: a agenda mostrou 0–0 antes do apito, o ciclo ao
vivo nunca o pediu (julgava-o terminado) e o planeador do modo automático deixou-o fora do plano.
O 3–2 verdadeiro só entrou na ronda das 23:30.

**Medido a 17/12** nas 67 versões diárias da agenda de 01/10 a 13/12: dois casos, o 9817 (ficha de
08/11, jogo a 18/11) e o 10121. Os dois com a ficha **anterior** ao jogo, 0–0, e o jogo por vir;
nenhum resultado verdadeiro com o calendário mudado depois do jogo. Daí a regra, em
`modelos.ficha_de_outro_dia`: **ficha anterior ao dia do jogo, e o jogo hoje ou mais tarde** — passado
o dia, uma ficha que a APL não actualize volta a contar, em vez de esconder um resultado para
sempre. Aplica-se em três sítios, todos a zero pedidos:

| onde | o quê |
|---|---|
| a ronda (`_sem_resultado_de_outro_dia`) | o calendário perde o resultado **antes** de a decisão da tabela o ver, e só se for o da ficha guardada — um resultado diferente é o jogo já jogado, e a ficha nova pede-se |
| o ciclo ao vivo | a ficha guardada conta como "sem começar" (a cadência de um jogo por começar, não a de um a decorrer); uma ficha terminada de outro dia que a APL ainda sirva não se escreve, e o jogo fica aberto — **excepto** se o vimos a decorrer: não sabemos se a APL muda a data quando a mesa abre a ficha ou só no fim |
| o planeador (`contentor._terminados`) | só conta como terminado o jogo cuja ficha é do dia dele |

## O ao vivo à prova de bala — feito e por fazer (escrito a 20/12/2026)

**Porque é que esta secção existe.** De 16 a 20/12/2026 decidiu-se e mudou-se tanto no ciclo ao vivo
que o que faltava passou a viver só na conversa — e o dono, a 20/12: *"esta a chegar aquela altura em
que foi decidido e alterado tanta coisa, que me esqueço do que colocámos em backlog"*. O **desenho**
está na Decisão 9 do [02-arquitetura-e-stack.md](02-arquitetura-e-stack.md); aqui fica **o que falta,
por ordem**, e quem decide o quê.

O pedido que manda nisto é o de 19/12: o ao vivo tem de ser *"BULLET-PROOF"* — nenhum jogo a meio sem
actualizações, nenhum jogo que não aparece a começar, nenhuma classificação mal calculada. E a regra
que o acompanha: **nenhuma mudança ao ciclo ao vivo vai a produção sem o ensaio de avarias passar no
DEV e um dia inteiro do DEV igual a produção**.

### O caminho da recolha (Decisão 9)

| | O quê | Estado a 22/12 |
|---|---|---|
| 1, 2a, 3 | um objecto por fonte, voltas curtas de 30 s no DEV, ensaio de avarias | ✅ feitos; **o ensaio 3 passou** |
| 2b.1 | a volta em JavaScript, igual à de Python byte a byte | ✅ #387 |
| 2b.2 | a volta dentro do objecto do DEV, sem contentor de pé nos jogos | ✅ #390; a 21/12 seguiu 2 jogos, iguais a produção; os reinícios falsos que encheram os erros nessa noite, ✅ #400 |
| — | o despertador que ficava por marcar depois de um ensaio (21:31 de 20/12) | ✅ #391 |
| 2b.3 | o fecho de cada prova no contentor, chamado pelo objecto quando um jogo acaba | ✅ #394; a 21/12 os dois fechos correram a tempo, e as duas fichas com boletim vieram à primeira |
| — | o leitor da ficha em JavaScript sobre as fichas brutas que o DEV guarda (`brutas/` no balde de testes) | ✅ 23/12: **19 fichas reais, tudo igual** ao leitor de Python — 11 a meio (intervalo, 2.ª parte) e 8 terminadas, com 269 eventos de cronologia, equipas e boletim (`scripts/fichas_esperadas.py` + `worker/ficha/teste.mjs`). Uma alteração de um golo num ficheiro esperado deu "1 de 8 diferente(s)": o teste tem dentes. Limite: desde 21/12 a volta do objecto já não guarda fichas brutas, e por isso não há amostras mais recentes |
| — | o ensaio de avarias com as voltas no objecto, e um dia inteiro do DEV igual a produção | ✅ **o ensaio 5 passou** a 22/12 (perfil `sabado`, 30 jogos, as 9 avarias com rasto, 0 pedidos à APL); o pior buraco foi 62 s de 75 permitidos, numa volta que leu as fichas de antes do jogo de todos os que ainda não tinham começado, antes de qualquer avaria. ✅ **o dia 22/12 do DEV igual a produção**: os jogos 10346 e 10203, as tabelas e os marcadores iguais; as únicas diferenças eram esperadas — o `tabela_depois_do_ultimo_jogo` (só existe no `dev`) e as horas de 10507 e 10458, que a regra A4 só traz na varredura de segunda |
| — | **a simulação do dia verdadeiro, no site do ensaio** | pedido do dono a 23/12, antes de produção passar: o perfil `dia` do ensaio repete os jogos de 9/01/2027 (27, pico de 13) às mesmas horas uns dos outros, com os nomes e as provas deles, e o dono acompanha em `https://ensaio.hoquei.pages.dev` (publicado pelo "DEV · Site do ensaio" quando o `ensaio.yml` muda no `dev`). Primeiro limpo, depois com as avarias no pico, depois 10/01 (30 jogos, pico de 9). Limite: a ficha simulada só traz resultado, estado e relógio — sem cronologia, jogadores nem boletim. **Depois de validado, apaga-se o site do ensaio**: o `ensaio.yml`, o `SITE_DO_ENSAIO` na Function e o *deployment* do ramo `ensaio` no painel do Pages. **Validado pelo dono a 28/12/2026, e apagado no mesmo dia** — o código e o workflow por PR, o *deployment* no painel pelo dono. O ensaio de avarias fica: escreve no seu prefixo do balde do DEV e lê-se no relatório. **Corridas, todas a ritmo 2 e com 0 pedidos à APL:** 09/01 limpo (23/12) passou — 27/27 terminados, pior buraco 43 s. 09/01 com avarias (24/12) deu "passou" — 27/27, pior buraco 44 s, e uma publicação do contentor a meio (13:40, o #407 fundido durante o ensaio) sem buraco nenhum —, **mas a F7 não ficou provada**: o veredicto deu-lhe o rasto do reinício da F5, e a F7 não deixou linha nenhuma. 10/01 com avarias (24/12) não passou: o portátil ficou sem rede das 17:15 às 21:43, e F6, F7 e F9 não aconteceram; o resto — 30/30 terminados, pior buraco 39 s, F1 a F5 e F8 com rasto — correu bem sozinho. A 28/12 o objecto passou a registar as avarias da plataforma ao recebê-las, e o veredicto diz "não disparada" e já não confunde a F7 com a F5. **10/01 com avarias (28/12) passou**, e é a corrida que fecha a série: 30/30 terminados, pior buraco 40 s (permitido 75 s), 0 pedidos à APL, sem falhas de rede do lado do portátil, e as **nove** avarias disparadas e com rasto — o objecto recebeu a F6 às 14:20:29, a F7 às 14:46:08 e a F9 às 14:54:04, e nenhum jogo passou dos 40 s à volta de nenhuma delas. Com isto a F7 fica provada e o 09/01 com avarias não precisa de ser repetido. O texto da porta do site do ensaio dizia "site de testes" e "resultados parados", e morreu com ele |
| — | **produção passa para as voltas** | **decisão do dono**, só depois da linha anterior |
| depois | **um só recolhedor**: uma peça fala com a APL, com a configuração dentro, e entrega aos dois ambientes; e o objecto da FPP | pedido do dono a 20/12; o DEV nunca duplica pedidos à APL |

**O modo automático do DEV fica ligado** desde 20/12, por decisão do dono, para testar o #390 com
jogos. O preço é a APL receber em duplicado os jogos que o DEV segue — até ao recolhedor único, é a
única coisa nesta tabela que custa pedidos a mais. A proposta é desligá-lo quando o dia igual a
produção estiver medido; quem decide é o dono.

### O que o dia 20/12 mostrou, e ficou resolvido ou registado

- O contentor do DEV morreu no tecto das 6 h (16:38, saída 137, ~47 s sem voltas). **Deixa de
  importar com o #390**: nas voltas do objecto o contentor não está de pé.
- Duas "fichas por ler" no DEV (14:45 e 15:01), recuperadas na volta seguinte, **sem motivo
  registado**. O #390 passa a guardar o motivo de cada uma.
- Em produção, o ciclo longo pára ~3,5 min em cada ronda depois dos jogos e 10 min a cada 5 h de
  bloco — é o que as voltas curtas vêm resolver, e a comparação do dia mede-o.

### A entrega para produção

O `dev` estava **273 commits à frente** do `main` a 20/12, e a entrega de 21/12 estava à espera do
ensaio de avarias (passou) e do dia igual a produção (por medir). **Se ela sai, e com o quê, é
decisão do dono.** O código das voltas no objecto vai nela adormecido: o `wrangler.producao.toml`
não liga o balde.

### Fora do ao vivo, para não se perder

- **O grupo "Já, a seguir" da auditoria de 29/11** (secção acima): F4, F1, U1, F7, T13.
- **PRs parados**: #316 (o repositório fecha-se), #192 (catálogo de componentes), #178 (a previsão
  do pré-jogo, em rascunho) e quatro do dependabot.
- **As ideias de melhor custo-valor**: I1, alertas de mudança de hora ou pavilhão, que não custa um
  pedido à APL; I5, Web Push, que muda a política de privacidade.
- **[00-onde-retomar.md](00-onde-retomar.md) está parado em 13/10/2026** e diz coisas que já não são
  verdade. Reescrevê-lo quando o ao vivo assentar.

## Próximo incremento (revisto a 05/10/2026)

A lista que estava aqui — publicar no Cloudflare, ecrã de equipa, quadro de marcadores,
boletim — está **toda feita** há semanas. Ficou por actualizar, e um backlog que mente é pior
do que não ter nenhum.

O que falta, por ordem de valor e não de esforço:

| | O quê | Porquê agora | Bloqueio |
|---|---|---|---|
| 1 | **L7.6 + L7.7** — pôr isto na mão de 5–10 pessoas e partilhar nos grupos dos clubes | Dois dias inteiros de polimento numa app que, fora o dono, ninguém usa. O próximo erro a sério vem de um telemóvel que não é o nosso | é contigo |
| 2 | ~~**B9.14/B9.15** — publicar as classificações calculadas~~ | ✅ **feito a 07/10/2026**, por decisão do dono, com o travão à frente e sem resposta da APL. 8 séries, 43 equipas, rótulo de "não oficial" em três ecrãs. Os Torneios Particulares e as Supertaças ficaram **de fora**: são jogos-treino e eliminatórias, e ali uma tabela não quer dizer nada | — |
| 3 | **Movimento quando o resultado muda** | hoje um 2–1 passa a 3–1 e não se nota; é o que falta para o "ao vivo" parecer ao vivo | nenhum |
| 4 | **Fase 9 — a base de dados** (B9.1, B9.3–B9.5, B9.7–B9.11) | memória: jogos antecipados, histórico, e o `events.json` que a Fase 5 assume | nenhum, ~3–4 dias |
| 5 | **Fase 5 — notificações** (~20 itens) | o maior bloco que resta | depende do 4 |
| 6 | ~~**B1.13** — normalizar grafias de clube~~ | ✅ **fechado a 13/10/2026 sem código**: remedido, e das três grafias de 05/10 duas desapareceram na fonte e a terceira nunca foi um erro. Ver a secção abaixo | — |
| 7 | Qualidade: Q6.4 Lighthouse, Q6.5 orçamento de bundle, Q6.9 relatório de erros | nada disto se nota até haver utilizadores | depende do 1 |

**A ordem importa mais do que a lista.** O 1 muda o que vale a pena fazer a seguir; tudo o
resto é adivinhar o que as pessoas vão precisar.

**À frente de tudo isto está o ao vivo à prova de bala** (secção acima, de 20/12/2026), e depois o grupo "Já, a seguir" da auditoria de 29/11 (secção acima).
O R1 que se lê a seguir fechou-se nesse dia, como T3.

**À frente de tudo isto estão o R4 e o R1**, do review externo de 16/10 — uma promessa de
privacidade que deixou de ser verdade e um endereço aberto. Nenhum dos dois acrescenta nada ao
produto, e é por isso mesmo que se fazem primeiro: são dívidas, não funcionalidades.
