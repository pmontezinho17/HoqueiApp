#!/usr/bin/env bash
# Acompanha os jogos a decorrer: sonda, publica, repete. Corre na Action `aovivo.yml`
# e também à mão, a partir da raiz do repositório.
#
# Porque é um ciclo longo e não um cron de N em N minutos: o agendador da GitHub tem
# granularidade de 5 minutos e **não é de confiança**. Medido a 04/10, um sábado inteiro
# de jogos: das 8 corridas agendadas de `dados.yml` saíram 2, e das 3 de `aovivo.yml`
# saíram **zero** — as quatro que correram foram todas lançadas à mão. O atraso entre a
# criação e o arranque de cada corrida era de 0 s: a GitHub não as atrasa, simplesmente
# não as cria. O cron dá só o arranque; o compasso é daqui.
#
# A cobertura é feita por três camadas que se cobrem umas às outras:
#   1. o Worker `relogio`, que o dispara de 10 em 10 min quando há jogos (a rede de `cron` da
#      GitHub saiu a 24/11/2026: de 104 disparos previstos numa semana, aconteceram 11);
#   2. este ciclo longo (5 h), para uma tentativa que acerte cobrir quase o dia todo;
#   3. a `concurrency` da Action: uma corrida que dispare com outra a correr fica **em
#      espera** e arranca mal a primeira acabe. É o revezamento, e sai de graça — sem
#      precisar de um token pessoal para a Action se auto-disparar.
#
# **Não comita.** Um commit a cada 45 segundos seria absurdo, e colidiria com a Action dos
# dados — já aconteceu duas vezes num dia. O registo definitivo fica para o `dados.yml`,
# que passa de 2 em 2 horas; isto só actualiza o que o CDN serve.
#
# ⚠️ **Durante uma janela ao vivo há dois publicadores.** Os resultados deste ciclo vivem só
# no CDN, e um `wrangler pages deploy` feito à mão a partir de uma cópia local apaga-os —
# aconteceu a 04/10 às 10:23, com um jogo a decorrer. A ronda seguinte deste ciclo repõe os
# dados, por isso essa metade cura-se sozinha.
#
# As outras duas eram piores, porque aconteciam sozinhas, e estão resolvidas abaixo: o ciclo
# detecta **código** novo em `origin/main` e reconstrói-se, em vez de republicar para sempre
# o build do arranque; e detecta **dados** novos e traz-nos, em vez de republicar de 30 em
# 30 segundos a árvore que tinha quando começou.
set -uo pipefail

MINUTOS=${MINUTOS:-300}
INTERVALO=${INTERVALO:-30}
#: minutos de antecedência a partir dos quais vale a pena ficar acordado à espera do
#: próximo jogo. Mais do que isto e saímos: o relógio volta a disparar-nos 45 minutos antes, e traz-nos
#: de volta a tempo, e ficar a sondar a vazio é bater num servidor de uma federação para
#: não trazer nada.
ESPERA_MAX=${ESPERA_MAX:-40}
#: rondas sem nada a decorrer **e** sem nada por começar hoje antes de desistir.
#: Não se conta "sem novidade" (entre dois golos pode não mudar nada durante minutos), nem
#: só "a decorrer" — a 04/10 o ciclo saiu às 10:51 assim que o jogo das 10:00 acabou e
#: deixou o das 11:00 sem cobertura. Um intervalo entre jogos não é o fim do dia.
PACIENCIA=${PACIENCIA:-4}
DESTINO=web/static/v1/aplisboa/2026-27

fim=$(( $(date +%s) + MINUTOS * 60 ))
vazias=0
ronda=0

# A janela dura horas, e nesse tempo pode entrar código novo no repositório. Sem isto, o
# ciclo republicava para sempre o build que fez no arranque e **revertia** o que fosse
# publicado entretanto — aconteceu duas vezes a 04/10, a segunda logo depois de eu ter
# escrito o aviso a dizer para ter cuidado. Um aviso não é uma defesa.
#
CODIGO=(web/src web/static/_headers web/static/_routes.json web/functions web/vite.config.ts
        web/package.json web/package-lock.json scraper/src scripts)

# **Compara com o último código trazido, e não com o `HEAD`** (T5 da auditoria de 29/11/2026): o
# `git checkout origin/main -- …` traz os ficheiros mas não mexe no `HEAD`, e por isso, depois do
# primeiro código novo, a comparação com o `HEAD` dava "diferente" para sempre e cada volta de 30 s
# voltava a correr o `npm run build`.
SHA_CODIGO=$(git rev-parse HEAD 2>/dev/null || true)

reconstruir_se_houver_codigo_novo() {
  local novo
  novo=$(git rev-parse origin/main 2>/dev/null) || return 0
  [ "$novo" = "$SHA_CODIGO" ] && return 0
  if git diff --quiet "$SHA_CODIGO" "$novo" -- "${CODIGO[@]}" 2>/dev/null; then
    SHA_CODIGO=$novo; return 0
  fi
  echo "    código novo em origin/main — a actualizar"
  git checkout -q origin/main -- "${CODIGO[@]}" || return 0
  SHA_CODIGO=$novo
  # Com os dados no R2 este ciclo já não publica a app, e não há nada para construir agora — mas
  # fica marcado: se o site deixar de ler do R2 a meio da janela, a primeira publicação no Pages
  # tem de levar o código novo, e não o build do arranque (o defeito de 04/10).
  if $NO_R2; then BUILD_POR_FAZER=1; else (cd web && npm run build >/dev/null 2>&1); fi
}

# **E os dados também.** Isto estava de fora de propósito — "os dados ao vivo desta ronda
# vivem aí e um `git pull` em cima deles dava conflito" — e era um erro que custou um jogo
# inteiro.
#
# A 05/10 a ronda completa das 18h07 commitou o A STUART HCM–PAREDE FC A das 15h30 a 0–3,
# certo e vindo da página de calendário da fonte. Às 18h39 a app dizia que o jogo não tinha
# resultado nenhum. A razão é que este ciclo publica a árvore `web/static/v1` **toda**, e a
# dele era a do arranque: de 30 em 30 segundos republicava o `null` por cima do 0–3. O aviso
# que está em cima deste ficheiro falava do perigo na outra direcção — um deploy à mão a
# apagar os dados ao vivo — e esta, que é a que acontece sozinha, não estava coberta.
#
# Trazer os dados commitados é seguro porque eles são, por construção, melhores: vêm de uma
# raspagem completa e recente. O que esta ronda sabe dos jogos a decorrer volta a ser
# escrito em cima, no mesmo segundo, porque é o que ela faz a seguir — e o que ela sabia de
# um jogo **fora** da janela fica a cargo da recolha dos atrasados, que é por isso que a
# ronda logo depois de uma actualização de dados corre como ronda 1.
DADOS_NOVOS=0
# O estado dos dados com que arrancámos. Guarda-se a *hash da árvore* e não um `git diff`
# contra o `HEAD`: o `HEAD` nunca avança — este ciclo não comita — e um diff contra ele
# passaria a diferir para sempre depois da primeira actualização, o que daria uma reposição
# a cada 30 segundos e faria piscar de volta o que esta ronda já sabia.
SHA_DADOS=$(git rev-parse "HEAD:$DESTINO" 2>/dev/null || true)

actualizar_dados_commitados() {
  local sha
  sha=$(git rev-parse "origin/main:$DESTINO" 2>/dev/null) || return 0
  [ "$sha" = "$SHA_DADOS" ] && return 0
  echo "    dados novos em origin/main — a trazer para cima dos locais"
  git checkout -q "origin/main" -- "$DESTINO" || return 0
  SHA_DADOS=$sha
  DADOS_NOVOS=1
}

# **E as árvores que este ciclo não escreve, que são as mesmas contas de 05/10 com outro nome.**
#
# Desde as ligas nacionais (`docs/11-ligas-nacionais.md`) o `web/static/v1` tem uma segunda
# árvore, a da FPP, que só o `dados.yml` escreve. O `publicar` abaixo copia o `v1` **inteiro**
# para o build; sem isto copiava a FPP tal como estava no arranque, e de 30 em 30 segundos
# repunha os resultados nacionais de há três horas por cima dos que o `dados.yml` acabou de
# commitar. O mesmo para os emblemas: um emblema novo commitado a meio da janela não chegava
# ao site até ao ciclo seguinte.
#
# Aqui não há dados locais a proteger — o ciclo nunca escreve nestas pastas —, por isso
# traz-se o que estiver no `origin/main` sem reiniciar a contagem das rondas.
#
# Dois vectores paralelos e não um `declare -A`: o script também corre à mão num Mac, e o bash
# do macOS é o 3.2, que não tem vectores associativos.
OUTRAS_ARVORES=(web/static/v1/fpp web/static/emblemas)
SHA_OUTRAS=()
for i in "${!OUTRAS_ARVORES[@]}"; do
  SHA_OUTRAS[$i]=$(git rev-parse "HEAD:${OUTRAS_ARVORES[$i]}" 2>/dev/null || true)
done

actualizar_outras_arvores() {
  local i sha
  for i in "${!OUTRAS_ARVORES[@]}"; do
    sha=$(git rev-parse "origin/main:${OUTRAS_ARVORES[$i]}" 2>/dev/null) || continue
    [ "$sha" = "${SHA_OUTRAS[$i]}" ] && continue
    echo "    ${OUTRAS_ARVORES[$i]} mudou em origin/main — a trazer"
    git checkout -q "origin/main" -- "${OUTRAS_ARVORES[$i]}" || continue
    SHA_OUTRAS[$i]=$sha
  done
}

#: Quantas publicações do ciclo passam entre duas verificações do site publicado.
#:
#: **Não é a cada uma, e a razão é aritmética.** A 11/10/2026 houve 809 publicações num dia; a
#: cinco pedidos por verificação seriam ~4 000 pedidos ao nosso próprio CDN para repetir o
#: mesmo. Verifica-se a primeira — que é a que estreia o código novo e a que mais provavelmente
#: estraga — e depois uma em cada dez.
VERIFICAR_CADA=10
publicacoes=0

# ─── Os dados no R2 (fase 1 de "GitHub só código", 30/11/2026) ─────────────────────────────
#
# **Produção já serve o `/v1` do R2?** Pergunta-se ao próprio site, e não a uma variável: a
# Function do `/v1` responde com `X-Dados: r2` quando tem a ligação ao balde. Enquanto não
# responder, este ciclo publica no Pages como sempre — publicar só no R2 antes de o site o ler
# seria deixar os telemóveis sem os golos. Pergunta-se no arranque e de 20 em 20 voltas (~10 min),
# um pedido ao nosso próprio CDN de cada vez.
NO_R2=false
BUILD_POR_FAZER=0
SITE=${SITE:-https://hoquei.pages.dev}
ver_se_producao_le_o_r2() {
  if curl -fsSI -m 10 "$SITE/$DESTINO_URL/meta.json" 2>/dev/null | grep -qi '^x-dados: *r2'; then
    # **Sem a chave, com o site a ler do R2, este ciclo não consegue publicar em lado nenhum**: o
    # Pages fica escondido atrás do balde. Sai vermelho em vez de correr cinco horas em silêncio.
    if [ -z "${R2_CHAVE_ID:-}" ]; then
      echo "o site lê o /v1 do R2 e este ciclo não tem a chave (R2_CHAVE_ID) — não há onde publicar" >&2
      exit 1
    fi
    $NO_R2 || echo "    produção serve o /v1 do R2 — este ciclo passa a enviar só os ficheiros que mudam"
    NO_R2=true
  else
    $NO_R2 && echo "    AVISO: produção deixou de servir o /v1 do R2 — volta a publicar no Pages"
    NO_R2=false
  fi
}
DESTINO_URL=${DESTINO#web/static/}
RETRATO=$(mktemp)
falhas_r2=0
# **Um envio que falhou fica pendente, e repete-se.** O retrato só se volta a tirar depois de um
# envio bom: tirá-lo a cada volta fazia o ficheiro por enviar parecer igual ao retrato, e ele
# ficava velho no R2 até mudar outra vez (revisão de 30/11/2026).
PENDENTE=0
# **Comparar com o balde, uma vez**, quando chegam os dados da ronda: ela enviou os ficheiros que
# mudou, escritos minutos antes, e alguns por cima de versões deste ciclo mais novas. Depois de esta
# volta voltar a ler os jogos sem resultado, o que este ciclo tem é o mais novo, e envia-se o que
# for diferente do balde. Também se usa se o retrato falhar.
REPARAR=0

# **Só o que esta volta mudou.** O retrato tira-se depois de trazer os dados commitados e antes
# do `hoquei.cli aovivo`, por isso o que se envia é exactamente o que esta volta escreveu — e nunca
# uma cópia mais velha por cima do que a ronda acabou de pôr no R2. Ver `scraper/src/hoquei/r2.py`.
tirar_retrato() {
  [ "$PENDENTE" = 1 ] && return 0
  if ! (cd scraper && uv run python -m hoquei.r2 retrato --raiz ../web/static \
      --prefixo "$DESTINO_URL" --saida "$RETRATO" 2>/dev/null); then
    echo "AVISO: o retrato falhou — o próximo envio compara com o balde" >&2
    REPARAR=1
  fi
}

enviar_ao_r2() {
  [ -n "${R2_CHAVE_ID:-}" ] || return 0
  local modo=(--desde "$RETRATO")
  [ "$REPARAR" = 1 ] && modo=(--tudo)
  if (cd scraper && uv run python -m hoquei.r2 enviar --raiz ../web/static \
        --prefixo "$DESTINO_URL" "${modo[@]}"); then
    falhas_r2=0; PENDENTE=0; REPARAR=0
  else
    PENDENTE=1
    falhas_r2=$((falhas_r2 + 1))
    echo "AVISO: o envio ao R2 falhou ($falhas_r2 seguidas)" >&2
    # **Uma falha que se repete tem de ficar vermelha** (T4 da auditoria de 29/11/2026): com o
    # site a ler do R2, três voltas sem enviar são 90 s de golos que não chegam a ninguém, e uma
    # corrida verde no fim escondia-o. O relógio lança a corrida seguinte.
    if $NO_R2 && [ "$falhas_r2" -ge 3 ]; then
      echo "três envios ao R2 seguidos falharam — a sair com erro" >&2
      exit 1
    fi
  fi
}

publicar() {
  enviar_ao_r2
  # com produção a ler do R2, o envio é a publicação: nada de reenviar o site
  if $NO_R2; then return 0; fi
  if [ "$BUILD_POR_FAZER" = 1 ]; then
    (cd web && npm run build >/dev/null 2>&1) && BUILD_POR_FAZER=0
  fi
  # `/.` copia o conteúdo: sem isso o `cp -R` aninha e cria build/v1/v1
  cp -R web/static/v1/. web/build/v1/ || return 1
  cp -R web/static/emblemas/. web/build/emblemas/ || return 1
  # **Versão fixada**, como nos outros publicadores. Sem ela, o `npx` ia buscar a mais recente:
  # no sábado 21/11/2026 resolveu a 4.166.0, contra a 4.149.0 do `dados.yml` e do site de testes.
  # Dois publicadores do mesmo site com versões diferentes do mesmo programa é pedir que um dia
  # publiquem de maneira diferente, e numa janela de jogos não se quer descobrir qual.
  (cd web && npx --yes wrangler@4.149.0 pages deploy build \
      --project-name hoquei --branch main >/dev/null 2>&1) || return 1

  # **O segundo publicador também verifica.** A avaria de 12/10/2026 — produção a servir só os
  # ficheiros estáticos, sem Functions, sem `_redirects` e com o `/v1/*` a congelar sete dias
  # na borda — veio de uma publicação do `dados.yml`, mas pode vir de qualquer uma. E as deste
  # ciclo são as que acontecem **durante os jogos**, quando custa mais.
  #
  # Avisa e não reverte: o ciclo continua a publicar, porque uma segunda publicação a adivinhar
  # era pior do que uma mensagem no log que o observador apanha.
  publicacoes=$((publicacoes + 1))
  if [ $(( (publicacoes - 1) % VERIFICAR_CADA )) -eq 0 ]; then
    if ! python3 scripts/verificar_producao.py >&2; then
      echo "AVISO: o site publicado não está a servir o que lhe mandámos" >&2
    fi
  fi
}

echo "ciclo ao vivo: até $MINUTOS min, de $INTERVALO em $INTERVALO s"
ver_se_producao_le_o_r2
while [ "$(date +%s)" -lt "$fim" ]; do
  ronda=$((ronda + 1))
  t0=$(date +%s)
  [ $((ronda % 20)) -eq 0 ] && ver_se_producao_le_o_r2
  git fetch -q origin main 2>/dev/null
  reconstruir_se_houver_codigo_novo
  actualizar_dados_commitados
  actualizar_outras_arvores
  tirar_retrato
  # A ronda que vem logo depois de chegarem dados novos conta como a primeira: é nas rondas
  # `1 mod 10` que o comando vai buscar os jogos de hoje que ficaram sem resultado, e é
  # precisamente depois de trocar a base que isso faz falta.
  if [ "$DADOS_NOVOS" = "1" ]; then ronda=1; DADOS_NOVOS=0; REPARAR=1; fi
  saida=$(cd scraper && uv run python -m hoquei.cli aovivo \
            --tenant aplisboa --destino "../$DESTINO" --ronda "$ronda" 2>&1)
  vivos=$(echo "$saida" | grep -oE '^a_decorrer=[0-9]+' | cut -d= -f2)
  porvir=$(echo "$saida" | grep -oE '^por_vir=[0-9]+' | cut -d= -f2)
  proximo=$(echo "$saida" | grep -oE '^proximo=[0-9:]*' | cut -d= -f2)
  novos=$(echo "$saida" | grep -oE '[0-9]+ com novidade' | grep -oE '^[0-9]+')

  if [ "${novos:-0}" -gt 0 ] || { $NO_R2 && { [ "$PENDENTE" = 1 ] || [ "$REPARAR" = 1 ]; }; }; then
    publicar && echo "[$(date -u +%H:%M:%S)] ronda $ronda · ${novos} novidades · ${vivos:-0} a decorrer · $(( $(date +%s) - t0 ))s"
    echo "$saida" | grep -E 'a decorrer$' | sed 's/^/    /'
  else
    echo "[$(date -u +%H:%M:%S)] ronda $ronda · sem novidade · ${vivos:-0} a decorrer · ${porvir:-0} por começar"
  fi
  # a grelha dos Escolares e Benjamins durante o jogo, só contagens (S22, ver `resumo_ao_vivo`)
  echo "$saida" | grep -E '^grelha ' | sed 's/^/    /' || true

  if [ "${vivos:-0}" -eq 0 ] && [ "${porvir:-0}" -eq 0 ]; then
    vazias=$((vazias + 1))
    if [ "$vazias" -ge "$PACIENCIA" ]; then
      echo "nada a decorrer e nada por começar hoje — a sair"
      exit 0
    fi
  else
    vazias=0
  fi

  # Nada a decorrer e o próximo jogo ainda longe: sair é mais barato e mais educado do que
  # ficar a sondar. Quem nos traz de volta é o relógio, que dispara de 10 em 10 min com jogos —
  # e uma corrida que não tem nada para fazer custa ~40 s e sai.
  if [ "${vivos:-0}" -eq 0 ] && [[ "$proximo" =~ ^([0-9]{2}):([0-9]{2})$ ]]; then
    # minutos até ao próximo jogo, em aritmética de shell e não com `date`: o runner é
    # GNU e a máquina de desenvolvimento é BSD, e as duas não partilham sintaxe nenhuma
    # para "hoje às 16:30". `10#` força base 10 — sem isso "08" e "09" são octal inválido.
    #
    # `TZ=Europe/Lisbon` não é enfeite: as horas dos jogos vêm da agenda, que está na hora
    # de Lisboa, e o runner da GitHub corre em UTC. Sem isto, a 05/10 às 10:21 o ciclo
    # calculou que o jogo das 11:00 estava a **99** minutos em vez de 39, e saiu quando
    # devia ter ficado. No inverno, com Portugal em UTC, o erro desaparecia sozinho — que
    # é a pior espécie de bug.
    alvo=$(( 10#${BASH_REMATCH[1]} * 60 + 10#${BASH_REMATCH[2]} ))
    agora_min=$(( 10#$(TZ=Europe/Lisbon date +%H) * 60 + 10#$(TZ=Europe/Lisbon date +%M) ))
    faltam=$(( alvo - agora_min ))
    if [ "$faltam" -gt "$ESPERA_MAX" ]; then
      echo "próximo jogo às $proximo (agora $(TZ=Europe/Lisbon date +%H:%M) em Lisboa), daqui a ${faltam} min — a sair, o relógio traz-nos de volta"
      exit 0
    fi
  fi

  # ── Acordar o observador ────────────────────────────────────────────────────────────
  #
  # **O ciclo ao vivo é o relógio mais fiável que este projecto tem durante um jogo**, e por
  # isso passa a acordar também o observador. Os `cron` do Worker observador deixaram de
  # disparar a 09/10/2026 — aceites ao publicar, nunca executados — e o do relógio, que o
  # substituiu nessa noite, também não acordou na manhã seguinte.
  #
  # **A dependência é ao contrário do que parece.** O observador existe para dar pelo
  # silêncio deste ciclo, e aqui é este ciclo que o alimenta: se ele morrer, o observador
  # emudece com ele. É por isso que o pulso na consola importa — um observador calado passou
  # a ser vermelho, e é precisamente esse o sinal de que o ciclo parou.
  #
  # Sem bloquear nada: em segundo plano, com um tempo de espera curto, e o erro vai para o
  # lixo. Uma medição perdida não pode atrasar a publicação de um golo.
  # Com a `CHAVE_RONDAS` desde 29/11/2026: o `/observar` deixou de abrir a quem passa — ver o
  # `podeAgir` no `worker/observador`.
  if [ -n "${OBSERVADOR:-}" ]; then
    curl -fsS -m 5 -o /dev/null -H "Authorization: Bearer ${CHAVE_RONDAS:-}" \
      "$OBSERVADOR/observar" 2>/dev/null &
  fi

  # **Espera-se o que falta para os 30 s, e não 30 s depois do trabalho.** Como no ciclo das ligas
  # nacionais desde 21/11/2026. Medido na semana de 15 a 22/11: com o sono inteiro no fim, um golo
  # chegava de ~49 em ~49 s, porque a ronda e a publicação (~17 s) somavam-se aos 30. O custo
  # aprovado sempre foi o de uma leitura de 30 em 30 s; isto repõe-no, e no pico são até +60% de
  # pedidos face ao que corria de facto. Aprovado pelo dono a 22/11/2026. Com mais trabalho do
  # que 30 s, a ronda seguinte começa logo.
  resto=$(( INTERVALO - ($(date +%s) - t0) ))
  [ "$resto" -gt 0 ] && sleep "$resto"
done
echo "fim da janela — se ainda houver jogos hoje, é a corrida em espera que continua"
