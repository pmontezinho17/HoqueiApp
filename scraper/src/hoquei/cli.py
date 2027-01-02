"""Ferramentas de linha de comandos sobre os parsers.

    uv run python -m hoquei.cli jogos --tenant aplisboa --de 2026-09-19 --ate 2026-09-20
    uv run python -m hoquei.cli despejar --tenant aplisboa --destino ../data-samples/json
"""
from __future__ import annotations

from dataclasses import replace
import argparse
import json
import pathlib
import re
import sys
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from .fonte import UA, Fonte, a_fonte_esta_mal
from .merito import escalonar, merito_do_jogo, vale_merito
from .em_pista import em_pista, resumo_ao_vivo
from . import prejogo
from .modelos import (Calendario, Competicao, Equipa, Jogo, em_curso, ficha_de_outro_dia,
                      para_dicionario, por_comecar)
from .parsers.calendario import calendario
from .parsers.participacao import marcas_da_grelha, nao_atletas, participacao
from .parsers.classificacao import classificacao
from .tabela import calcular, calcular_de_json, vale_calcular
from .parsers.competicoes import competicoes, temporadas
from .parsers.jogo import ficha
from .privacidade import anonimizar_ficha, escalao_permite_individual
from .emblemas import caminho_publico, chave_do_emblema, corrigir_emblemas, garantir, id_do_logo
from .inquilinos import categoria_publicada, prefixo
from .grupos import identificar
from .ics import feed, nome_ficheiro
from .recintos import conhecidas
from .quadros import agregar
from .rondas import (TOLERANCIA, acumular_pedidos, contar, diario_de, quedas,
                     registar, ultima)
from .provas_a_pedir import pedir_tabela, resumir
from .leituras import tabela_agora
from . import tabelas_incompletas
from . import intervalos


def _temporada_corrente(fonte: Fonte) -> int:
    """A época corrente é o maior id do select — nunca hardcodar."""
    return temporadas(fonte.seccao("competiciones").html)[0].id


def so_das_categorias(provas: list, categorias: list[str] | None) -> list:
    """As provas das categorias pedidas, ou todas quando não se pede nenhuma.

    **Pela categoria e não pelo número da prova**, porque o número muda de época para época e
    a categoria não: o Placard é a prova 348 em 2026/27, e a categoria dele é
    `CAMPEONATO NACIONAL 1ª DIVISAO` todos os anos. É o que deixa a FPP entrar por fases
    (`docs/11-ligas-nacionais.md`) sem pedir os 18 calendários dela: a fase 1 é um.

    Uma categoria pedida que não exista na fonte é um erro e não uma lista vazia. Uma ronda
    que publicasse zero provas por causa de uma gralha apagava o Placard da app sem avisar.
    """
    if not categorias:
        return provas
    pedidas = {c.strip().upper() for c in categorias}
    escolhidas = [p for p in provas if p.categoria.strip().upper() in pedidas]
    faltam = pedidas - {p.categoria.strip().upper() for p in escolhidas}
    if faltam:
        raise SystemExit(f"categoria(s) que a fonte não tem: {', '.join(sorted(faltam))}")
    return escolhidas


def _tudo(fonte: Fonte, id_temp: int, com_classificacao: bool = False,
          quer_tabela=None, categorias: list[str] | None = None,
          provas: list | None = None, do_disco=None, corrigir=None):
    """Percorre as competições da época e devolve (competicao, calendario, classificacao).

    `quer_tabela(prova, calendario)` decide, prova a prova, se vale a pena gastar o pedido da
    classificação — ver `provas_a_pedir.py`. Sem ele pede-se sempre, que é o comportamento de
    todos os outros comandos e o que esta ronda fazia até 12/10/2026.

    **O calendário lê-se sempre**, e é de propósito: é dele que sai a agenda, as fichas, os
    emblemas e a nossa tabela calculada. Quem decide precisa dele para saber se houve jogo hoje
    ou se um resultado mudou, por isso a decisão vem **depois** de o ler e antes do segundo
    pedido.

    **Desde 17/12/2026 há dois atalhos, e os dois só tiram pedidos** (ver `leituras.py`):

    * `provas` — a lista das provas já conhecida (o `competitions.json` em disco), em vez de a
      pedir. Fora da segunda-feira a lista não muda, e uma prova nova aparece primeiro na agenda
      da fonte com um nome que não conhecemos — é aí que se volta a pedir.
    * `do_disco(prova)` — o calendário que publicámos dessa prova, em vez de o pedir; `None` quer
      dizer "pede-se". A agenda da fonte diz, num pedido, que provas mudaram nos próximos dias, e
      só essas se lêem. Uma prova sem ficheiro em disco pede-se sempre: em dúvida, pede-se.

    `corrigir(calendario)` mexe no calendário **antes** de `quer_tabela` o ver — desde 17/12/2026,
    para o resultado de uma ficha de outro dia não contar (ver `_sem_resultado_de_outro_dia`).
    Depois de `quer_tabela` era tarde: um 0–0 velho contra o `None` publicado parecia um
    resultado novo, e a tabela pedia-se em todas as rondas enquanto a ficha não mudasse.
    """
    tenant = getattr(fonte, "tenant", "aplisboa")
    if provas is None:
        provas = [replace(p, categoria=categoria_publicada(tenant, p.categoria))
                  for p in so_das_categorias(
                      competicoes(fonte.seccao("competiciones", id_temp=id_temp).html), categorias)]
    for i, prova in enumerate(provas, 1):
        cal = do_disco(prova) if do_disco else None
        print(f"  [{i}/{len(provas)}] {prova.categoria} · {prova.nome}"
              + (" (do disco)" if cal is not None else ""), file=sys.stderr)
        if cal is None:
            html = fonte.seccao("calendario", id_comp=prova.id, id_temp=id_temp, grupo="").html
            cal = calendario(html, prova.id, id_temp)
        if corrigir is not None:
            corrigir(cal)
        tabela = None
        if com_classificacao and (quer_tabela is None or quer_tabela(prova, cal)):
            tabela = classificacao(
                fonte.seccao("clasificacion", id_comp=prova.id, id_temp=id_temp).html,
                prova.id, id_temp)
        yield prova, cal, tabela


def _com_tabela_calculada(conteudo: dict, nome_da_prova: str, jogos) -> dict:
    """Acrescenta `classificacao_calculada` quando a fonte não publica tabela (B9.14/B9.15).

    **Chave nova, e não a `classificacao` existente.** Encher a que já existe era o caminho
    óbvio e está errado: os telemóveis com um build antigo em cache mostrariam a nossa tabela
    calculada **sem o rótulo de "não oficial"**, porque o rótulo é interface nova. Acrescentar
    uma chave é seguro — quem tem código antigo ignora-a; reutilizar uma muda o significado
    do que já está em cache. É a mesma regra do contrato `/v1` ao contrário.
    """
    conteudo["classificacao_calculada"] = (
        [para_dicionario(g) for g in calcular(jogos)]
        if vale_calcular(nome_da_prova, conteudo.get("classificacao"))
        else []
    )
    return conteudo


def comando_jogos(args) -> int:
    de, ate = date.fromisoformat(args.de), date.fromisoformat(args.ate)
    with Fonte(args.tenant) as fonte:
        id_temp = args.id_temp or _temporada_corrente(fonte)
        print(f"temporada {id_temp} em '{args.tenant}'", file=sys.stderr)
        linhas = []
        for prova, cal, _ in _tudo(fonte, id_temp):
            for j in cal.jogos:
                if j.data and de <= j.data <= ate:
                    linhas.append((j, prova))
    linhas.sort(key=lambda p: (p[0].data, p[0].hora or __import__("datetime").time(0, 0)))
    print(f"\n{len(linhas)} jogos entre {de} e {ate}\n")
    for j, prova in linhas:
        hora = j.hora.strftime("%H:%M") if j.hora else "  ?  "
        res = f"{j.golos_casa}-{j.golos_fora}" if j.disputado else "  ·  "
        print(f"{j.data}  {hora}  #{str(j.id or '?'):>5}  {j.casa[:20]:22}{res:^7}{j.fora[:20]:22}"
              f"{prova.categoria[:18]:20}{(j.recinto or '')[:28]}")
    return 0


def comando_despejar(args) -> int:
    """Todas as competições da época em JSON, com a tabela de cada uma — para amostras e consultas.

    **Esteve partido desde 30/09/2026 até 17/12/2026**, sem ninguém dar por isso, porque nenhum
    teste o corria. A 30/09 a colecta dos emblemas foi copiada do `publicar` com os dois nomes que
    só existem lá (`logos` e `emblema_da_equipa`), e a 12/10 uma edição pensada para o `publicar`
    caiu aqui por ser a primeira ocorrência do mesmo bloco: trouxe o `_quer_tabela`, o `_anterior`
    e o `tabelas_saltadas`. O `ruff --select F821` contava 5 nomes indefinidos (R2 no backlog). O
    despejo não descarrega emblemas nem salta tabelas — pede sempre as duas páginas de cada prova —,
    por isso nada disso lhe faz falta: só reescreve o campo `logo` para a nossa origem.
    """
    destino = pathlib.Path(args.destino)
    (destino / "comp").mkdir(parents=True, exist_ok=True)
    with Fonte(args.tenant) as fonte:
        id_temp = args.id_temp or _temporada_corrente(fonte)
        provas, total = [], 0
        for prova, cal, tabela in _tudo(fonte, id_temp, com_classificacao=True,
                                        categorias=getattr(args, "categorias", None)):
            provas.append({**para_dicionario(prova), **identificar(prova.categoria, prova.nome)})
            conteudo = _com_tabela_calculada(
                {"competicao": para_dicionario(prova), **para_dicionario(cal),
                 "classificacao": para_dicionario(tabela)["grupos"] if tabela else []},
                prova.nome, cal.jogos)
            # aponta os emblemas para a nossa origem; resolve de caminho a inconsistência
            # entre os URLs absolutos do calendário e os relativos da classificação
            for eq in conteudo["equipas"]:
                idl = id_do_logo(eq.get("logo"))
                eq["logo"] = caminho_publico(chave_do_emblema(idl, args.tenant)) if idl else None
            (destino / "comp" / f"{prova.id}.json").write_text(
                json.dumps(conteudo, ensure_ascii=False, indent=1))
            total += len(cal.jogos)
    (destino / "competitions.json").write_text(
        json.dumps({"temporada": id_temp, "competicoes": provas}, ensure_ascii=False, indent=1))
    print(f"\n{len(provas)} competições, {total} jogos → {destino}")
    return 0


def comando_jogo(args) -> int:
    """Despeja a ficha completa de um jogo: cabeçalho, jogadores e cronologia."""
    with Fonte(args.tenant) as fonte:
        fx = ficha(fonte.jogo(args.id).html, args.id)
    if args.destino:
        pathlib.Path(args.destino).write_text(
            json.dumps(para_dicionario(fx), ensure_ascii=False, indent=1))
        print(f"{args.destino}: {len(fx.cronologia)} eventos")
        return 0
    print(f"{fx.casa} {fx.golos_casa}-{fx.golos_fora} {fx.fora}   {fx.estado or 'por disputar'}")
    print(f"{fx.competicao}   {fx.data} {fx.hora}   {fx.recinto}")
    print(f"Árbitros: {', '.join(fx.arbitros)}   Faltas: {fx.faltas[0]}-{fx.faltas[1]}\n")
    for e in fx.cronologia:
        marca = {"golo": "⚽", "cartao": "▮", "falta_equipa": "·", "desconto_tempo": "⏱"}.get(e.tipo, " ")
        res = f"{e.golos_casa}-{e.golos_fora}" if e.golos_casa is not None else ""
        minuto = f"{e.minuto}'" if e.minuto is not None else ""
        print(f"  {marca} {minuto:>5} {(e.relogio or ''):>6} {res:>5}  {e.texto[:72]}")
    return 0


def _sem_chave(caminho: pathlib.Path, chave: str) -> bool:
    """Se a ficha guardada ainda não conhece este campo, há que ir buscá-lo à fonte."""
    if not caminho.exists():
        return False
    try:
        return chave not in json.loads(caminho.read_text())
    except (OSError, json.JSONDecodeError):
        return True

#: Quantos dias depois do jogo se continua a perguntar pelo boletim que faltava.
DIAS_DO_BOLETIM = 30

#: **A data em que a tabela da fonte se leu depois do último jogo da prova nesse dia**, no
#: `comp/<id>.json` (17/12/2026). Escreve-a o ciclo ao vivo, que pede a tabela quando o último jogo
#: de uma prova acaba (A5 em `docs/03-backlog.md`); lê-a a ronda da noite, para não pedir a mesma
#: tabela uma segunda vez. Chave nova e não um campo mexido: os telemóveis com a app antiga ignoram-na.
TABELA_DEPOIS_DO_ULTIMO = "tabela_depois_do_ultimo_jogo"


def _boletim_por_chegar(caminho: pathlib.Path, hoje: date) -> bool:
    """Um jogo terminado que guardámos sem boletim, e que ainda pode vir a tê-lo.

    **O boletim chega depois do jogo, e nós só olhávamos uma vez.** A ficha de um jogo
    terminado guarda-se na primeira ronda a seguir ao apito, muitas vezes antes de a mesa
    anexar o boletim; fica `boletim: null`, a chave existe, o resultado bate, e o jogo nunca
    mais se pedia. Sem boletim não há Mérito, e a tabela mostrava a equipa com um jogo a
    menos. Apanhado pelo dono a 27/10/2026 no APAC Tojal–Sporting de Benjamins (jogo 10067,
    17/10), guardado às 16:19 UTC, minutos depois do fim.

    Medido no mesmo dia: dos 479 jogos terminados, 12 estavam guardados sem boletim, e
    pedidos outra vez **11 já o tinham** — 3 deles com Mérito. O 12.º, de 27/09, continua
    sem ele um mês depois.

    O custo: um pedido por jogo destes, uma vez por dia, só na ronda das 00:30 (o
    `--rever-boletins`), e só durante `DIAS_DO_BOLETIM` dias depois do jogo. No pico são os
    jogos do fim-de-semana que acabaram antes do boletim — uma mão-cheia. Um jogo cujo
    boletim nunca chega custa 30 pedidos num mês e depois deixa-se em paz.
    """
    try:
        dados = json.loads(caminho.read_text())
    except (OSError, ValueError):
        return False
    if dados.get("boletim") or dados.get("estado") != "Jogo Terminado":
        return False
    try:
        dia = date.fromisoformat(dados.get("data") or "")
    except ValueError:
        return False
    return timedelta(0) <= hoje - dia <= timedelta(days=DIAS_DO_BOLETIM)


#: De quantos em quantos dias se relê uma ficha com Mérito, e até quantos dias depois do jogo.
DIAS_ENTRE_RELEITURAS = 7
DIAS_DE_VIGIA = 30


def _merito_por_rever(caminho: pathlib.Path, hoje: date) -> bool:
    """Uma ficha com Mérito que ainda está no mês de vigia e não foi relida esta semana.

    **Uma ficha corrigida pela APL não chegava à app.** A ficha de um jogo terminado só se
    volta a pedir se o resultado mudar, e uma correcção às marcas das meias partes não muda o
    resultado. Decisão do dono a 29/10/2026, depois de ouvir quem conhece o regulamento sobre o
    -3 da AE Física (jogo 9913): *"a APL faz as contas baseando-se nas fichas de jogo, como a
    app [...] se a pontuação não está correcta, o clube terá que pedir uma correcção à ficha"*.

    **Relê-se todas as semanas, durante um mês** — nos dias 7, 14, 21 e 28 depois do jogo —, e
    aos 30 dias a ficha dá-se por fechada. Decisão do dono a 01/11/2026, entre três opções: *"mais
    vale a mais do que a menos"*. Até aí relia-se uma vez, uma semana depois, e a primeira ronda
    com isso, a de 31/10/2026, mostrou porque não chegava: das 72 fichas relidas, o Mérito mudou
    em **4** (10041, 10045, 10046 e 9972), corrigidas pela APL duas a três semanas depois do jogo —
    tarde de mais para uma releitura só ao sétimo dia. Nenhuma delas tem `J` hoje, e não se sabe se
    o tinha: foram lidas antes de se contarem as letras. Por isso a vigia é de todas as fichas, e
    não só das com `J`, que foi a primeira proposta do dono no mesmo dia.

    O custo, contado na agenda a 29/10/2026: 11 a 23 jogos de Mérito por semana, 18 em média, e
    cada um relido quatro vezes — **~72 pedidos por semana**, na ronda das 00:30
    (`--rever-merito`). A ronda conta no `meta.json` quantas fichas releu e em quantas o Mérito
    mudou; é esse número que diz, ao fim da época, se o mês é de mais ou de menos.

    O sinal é o `merito_revisto`, com a data da última releitura.
    """
    try:
        dados = json.loads(caminho.read_text())
    except (OSError, ValueError):
        return False
    if not dados.get("merito"):
        return False
    try:
        dia = date.fromisoformat(dados.get("data") or "")
        revisto = date.fromisoformat(dados["merito_revisto"]) if dados.get("merito_revisto") else None
    except ValueError:
        return False
    if not timedelta(days=DIAS_ENTRE_RELEITURAS) <= hoje - dia <= timedelta(days=DIAS_DE_VIGIA):
        return False
    return revisto is None or hoje - revisto >= timedelta(days=DIAS_ENTRE_RELEITURAS)


def _em_pista_por_preencher(caminho: pathlib.Path, hoje: date) -> bool:
    """Uma ficha com Mérito sem a grelha dos períodos (`em_pista`): pede-se uma vez.

    O separador nasceu a 07/11/2026, e as fichas lidas antes guardavam só o Mérito da equipa.
    A primeira versão desta regra pedia só as **47** que nenhuma releitura ia ler — 26 fora do
    mês de vigia e 21 cuja releitura seguinte já cairia fora dele — e deixava as outras 62 para a
    releitura semanal, sem pedidos a mais. O preço era as fichas mais recentes, que são as que se
    abrem, ficarem sem grelha até quatro a seis dias depois de a 1.11 chegar a produção.

    A 10/11/2026 o dono abriu os Escolares e não viu a grelha: medido nesse dia em produção,
    47 fichas com ela e **73 sem**, todas de 31/10 a 08/11. Escolheu pagar os 73 pedidos de uma
    vez para não esperar até 14–16/11. Por isso a regra deixou de olhar para a data: qualquer
    ficha com Mérito e sem a chave pede-se, uma vez. A releitura semanal continua igual, e
    não custa mais por isto.

    Depois de lida fica a chave, mesmo a `None`, e não se repete. O `hoje` fica na assinatura
    porque é a forma das outras regras deste ciclo.
    """
    try:
        dados = json.loads(caminho.read_text())
    except (OSError, ValueError):
        return False
    return bool(dados.get("merito")) and "em_pista" not in dados


def _pedido_a_reler(reler: str | None, jogo_id: int, com_merito: bool) -> bool:
    """Se o botão do site de testes mandou reler este jogo, mesmo que nada tenha mudado.

    Existe para o site de testes ter dados seus, por decisão do dono a 30/10/2026: *"não quero
    dependência entre ambientes"*. Uma alteração ao que se lê de uma ficha só se testa relendo
    fichas, e o `publicar` normal salta as que já tem. `merito` relê as fichas das provas com
    Mérito; uma lista de ids (`9988,9989`) relê esses. Só corre a partir do botão do `ramo.yml`,
    e o custo de cada escolha está escrito lá.
    """
    if not reler:
        return False
    if reler == "merito":
        return com_merito
    return str(jogo_id) in {i.strip() for i in reler.split(",")}


def _temporada_em_disco(destino: pathlib.Path) -> int | None:
    """O id da época lido do `competitions.json` que já publicámos. `None` se não der.

    **Existe para não gastar um pedido à APL a confirmar o que muda uma vez por ano.** A
    ronda ao vivo pedia a lista de competições sempre que um jogo fechava, só para saber o
    id da época — e o comentário ao lado dessa linha já dizia, por escrito, que pedi-la por
    ronda "era um pedido inteiro a confirmar o que já sabíamos". Medido a 10/10/2026, um
    sábado com 36 jogos: **96 pedidos** gastos assim, de 5 447 no dia.

    Devolve `None` em vez de adivinhar quando o ficheiro não existe ou não traz o campo — e
    quem chama volta a perguntar à fonte. Uma época errada raspa a época errada, e isso é
    muito pior do que um pedido a mais.
    """
    try:
        d = json.loads((destino / "competitions.json").read_text())
    except (OSError, json.JSONDecodeError):
        return None
    temporada = d.get("temporada")
    return temporada if isinstance(temporada, int) else None

def _provas_do_disco(destino: pathlib.Path) -> list[Competicao] | None:
    """As provas do `competitions.json` que já publicámos, já com a categoria da app. `None` se o
    ficheiro não se ler — e aí pede-se a lista à fonte."""
    try:
        d = json.loads((destino / "competitions.json").read_text())
        return [Competicao(id=int(c["id"]), nome=c["nome"], categoria=c["categoria"])
                for c in d["competicoes"]]
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


_EMBLEMA_PUBLICO = re.compile(r"^/emblemas/([\w-]+)\.webp$")


def _calendario_do_disco(destino: pathlib.Path, prova: Competicao, tenant: str) -> Calendario | None:
    """O calendário de uma prova tal como o publicámos no `comp/<id>.json`, para a ronda o usar
    em vez de o pedir (17/12/2026, ver `leituras.py`). `None` quando não há ficheiro ou ele não se
    lê — e aí pede-se.

    **O resultado tem de ser o mesmo que o da página**, e é o `test_ronda.py` que o prova: um
    calendário lido do disco e um pedido à fonte, sem nada mudado entre os dois, publicam os mesmos
    ficheiros. Por isso os emblemas voltam a ter o endereço da fonte: o `publicar` reescreve-os
    para a nossa origem, e um `/emblemas/10.webp` que entrasse como estava saía `None`.
    """
    try:
        d = json.loads((destino / "comp" / f"{prova.id}.json").read_text())
        if d.get("competicao_id") != prova.id or not isinstance(d.get("jogos"), list):
            return None

        def logo(caminho):
            m = _EMBLEMA_PUBLICO.match(caminho or "")
            if not m:
                return None
            idl = m.group(1).removeprefix(prefixo(tenant))
            return f"https://{tenant}.assyssoftware.es/intranet/logos/{idl}.png"

        def hora(h):
            return time.fromisoformat(h) if h else None

        return Calendario(
            competicao_id=prova.id, temporada_id=d["temporada_id"],
            equipas=[Equipa(id=e["id"], nome=e["nome"], logo=logo(e.get("logo")))
                     for e in d.get("equipas") or []],
            jogos=[Jogo(id=j.get("id"), numero=j.get("numero"), grupo=j.get("grupo"),
                        jornada=j.get("jornada") or "",
                        data=date.fromisoformat(j["data"]) if j.get("data") else None,
                        hora=hora(j.get("hora")), casa=j.get("casa") or "", fora=j.get("fora") or "",
                        golos_casa=j.get("golos_casa"), golos_fora=j.get("golos_fora"),
                        recinto=j.get("recinto"), ao_vivo=bool(j.get("ao_vivo")))
                   for j in d["jogos"]])
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None


def _ids(texto: str | None) -> set[int] | None:
    """`"1,2"` → `{1, 2}`; `"nenhum"` → vazio; `None` → `None` (todos)."""
    if texto is None:
        return None
    if texto.strip() in ("", "nenhum"):
        return set()
    return {int(x) for x in texto.split(",") if x.strip()}


def _merito_da_ficha(html: str, dados: dict) -> list[dict] | None:
    """O Mérito da Formação das duas equipas, **do mesmo HTML que a ficha já leu**.

    Zero pedidos novos à fonte: a grelha de participação vive no `#acta` da página que
    acabámos de descarregar. `None` quando o boletim ainda não está lá — só aparece uns
    minutos depois do apito — e aí fica `None` guardado, que é diferente de não haver chave:
    sem a chave, o `_sem_chave` mandava-nos buscar a mesma página outra vez, para sempre.

    O que sai daqui é agregado por equipa. A grelha por criança não é guardada nem publicada
    — ver `parsers/participacao.py`.
    """
    lido = participacao(html)
    if lido is None:
        return None
    # o 92.4.2 — cartões a quem está no banco — sai das linhas de equipa técnica do mesmo
    # boletim. `None` aqui não é motivo para desistir do mérito: só quer dizer que não há
    # banco para ler, e o `merito_do_jogo` faz a conta sem o 4.2
    banco = nao_atletas(html)
    contas = [para_dicionario(m) for m in merito_do_jogo(
        dados.get("casa"), dados.get("fora"), lido,
        dados.get("golos_casa"), dados.get("golos_fora"), banco)]
    # as letras que não são o `X` normal, por equipa e sem dizer de quem — ver
    # `marcas_da_grelha`. Só quando as há: um jogo normal fica exactamente como era.
    for conta, letras in zip(contas, marcas_da_grelha(html) or ()):
        fora_do_x = {k: v for k, v in sorted(letras.items()) if k != "X"}
        if fora_do_x:
            conta["marcas_fora_do_x"] = fora_do_x
    if any((c.get("marcas_fora_do_x") or {}).get("J") for c in contas):
        _regras_do_j(html, dados, banco, contas)
    return contas


def _regras_do_j(html: str, dados: dict, banco, contas: list[dict]) -> None:
    """Em que linhas da conta pesa o `J`, para a app as pintar de amarelo.

    O `J` é uma substituição a meio de uma meia parte, e conta como meia parte jogada (87.º
    7.6) — decisão do dono a 01/11/2026. Mas é a única marca que um clube pode pedir à APL para
    tirar, justificando-a, e o dono quer que o pai que estranhe um ponto o veja assinalado:
    *"na linha de onde o J vai penalizar, colocamos esse ponto com fundo amarelo"*.

    A pergunta é contrafactual, e responde-se assim: a mesma conta, lida como se os `J` não
    estivessem na grelha. As regras cujos pontos mudam são as do `J`. Zero pedidos: é o mesmo
    HTML. Só se guarda nas equipas que têm `J`; uma lista vazia diz "tem `J`, e não mexeu em
    nada", que é diferente de não ter a chave.
    """
    sem_j = participacao(html, ignorar=frozenset({"J"}))
    if sem_j is None:
        return
    alternativa = [para_dicionario(m) for m in merito_do_jogo(
        dados.get("casa"), dados.get("fora"), sem_j,
        dados.get("golos_casa"), dados.get("golos_fora"), banco)]

    def por_regra(conta: dict) -> dict[str, int]:
        soma: dict[str, int] = {}
        for p in conta["parcelas"]:
            soma[p["regra"]] = soma.get(p["regra"], 0) + p["pontos"]
        return soma

    for conta, outra in zip(contas, alternativa):
        if not (conta.get("marcas_fora_do_x") or {}).get("J"):
            continue
        com, sem = por_regra(conta), por_regra(outra)
        conta["regras_do_j"] = sorted(r for r in com.keys() | sem.keys()
                                      if com.get(r, 0) != sem.get(r, 0))


def _sem_marcas(merito: list[dict] | None) -> list[dict] | None:
    """O Mérito sem a contagem das letras, para a releitura comparar só a conta: sem isto, a
    primeira releitura de cada jogo com um `J` contava como ficha corrigida."""
    if merito is None:
        return None
    return [{k: v for k, v in m.items() if k not in ("marcas_fora_do_x", "regras_do_j")}
            for m in merito]


def _merito_a_guardar(novo: list[dict] | None, antigo: list[dict] | None) -> list[dict] | None:
    """O Mérito que fica na ficha depois de a ler outra vez: o novo, menos quando desapareceu.

    Um boletim que estava lá e deixa de estar não é um jogo sem Mérito, é uma ficha a meio de
    ser corrigida, ou uma página que a fonte serviu incompleta. Guardar o `None` tirava o jogo
    da tabela da série e da linha das listas, e o `_merito_por_rever` deixava de olhar para
    ele — a correcção que se esperava nunca chegava. Visto na revisão da entrega de
    02/11/2026: o defeito já existia, mas a releitura semanal lê cada ficha quatro vezes num
    mês em vez de uma, e por isso torna-o quatro vezes mais provável.

    **Só na releitura semanal**, e isso é de propósito. Ela marca o `merito_revisto` e só volta
    à ficha daí a sete dias. Nas outras releituras guardar o antigo podia fazer pedir a mesma
    página a cada ronda: uma ficha com `J` e sem `regras_do_j` continuava a ser um
    `_j_por_explicar` enquanto o boletim não voltasse.
    """
    if novo is None and antigo:
        return antigo
    return novo


def _j_por_explicar(caminho: pathlib.Path) -> bool:
    """Uma ficha com `J` guardada antes de haver `regras_do_j`, que tem de se ler outra vez.

    As linhas a pintar só saem da grelha atleta a atleta, e essa não se guarda — ver
    `parsers/participacao.py`. Custo, contado a 01/11/2026: os cinco jogos com `J` em produção
    (9895, 9913, 9988, 9989 e 10008); a 02/11 eram seis, com o 9976 lido pelo raspador antigo
    no dia anterior. Seis pedidos, uma vez só. Depois a chave fica lá, mesmo
    vazia, e não se repete; os jogos novos já a trazem da primeira leitura.
    """
    try:
        merito = json.loads(caminho.read_text()).get("merito") or []
    except (OSError, ValueError):
        return False
    return any((m.get("marcas_fora_do_x") or {}).get("J") and "regras_do_j" not in m
               for m in merito)


def _resumo_do_merito(ficha: dict) -> dict | None:
    """O Mérito de um jogo em duas contas, para a linha do jogo nas listas da app.

    Pedido do dono a 27/10/2026: ver o Mérito por baixo de cada jogo já disputado, numa linha
    só, sem abrir a ficha. As listas lêem a `agenda.json` e não as fichas — abrir 79 fichas
    para desenhar uma lista estava fora de questão —, por isso o resumo tem de viver na agenda.

    **Zero pedidos novos:** sai da ficha que já está em disco. Fica ao mínimo, `[bonificação,
    penalização]` por equipa, porque a agenda traz ~800 jogos numa só resposta: medido no mesmo
    dia, são 79 jogos com Mérito e 3,8 KB a mais nos 291 KB da agenda. O total é a soma, e o
    pormenor regra a regra fica na ficha, que é onde se lê.

    A ordem do `merito` da ficha é casa e fora, mas procura-se pelo nome primeiro: é o nome
    que diz de quem é a conta, e uma ordem trocada punha os pontos de uma equipa na outra.
    Nos 79, o nome bate sempre; a ordem fica só de recurso.
    """
    contas = ficha.get("merito") or []
    por_nome = {m.get("equipa"): m for m in contas}
    casa, fora = por_nome.get(ficha.get("casa")), por_nome.get(ficha.get("fora"))
    if (casa is None or fora is None) and len(contas) == 2:
        casa, fora = contas
    if casa is None or fora is None:
        return None
    resumo: dict = {"casa": [casa["bonificacao"], casa["penalizacao"]],
                    "fora": [fora["bonificacao"], fora["penalizacao"]]}
    # sem isto, a linha mostrava como certo um total que tem uma penalização em aberto. Uma
    # grelha com um `J` também deixou o jogo por confirmar, de 29/10 a 01/11/2026, até o dono
    # saber que o `J` é uma substituição e que penaliza: medido nesse dia, eram cinco dos seis
    # `?` em produção (9895, 9913, 9988, 9989, 10008), e o sexto, o 10048, é um 4.1.7.
    if any(m.get("avisos") for m in (casa, fora)):
        resumo["por_confirmar"] = True
    # o lado com um `J`, para a linha pintar o total de amarelo, por pedido do dono a 01/11/2026:
    # *"colocar os pontos de méritos totais mas com fundo amarelo, para destacar que há algo que
    # está a afetar essa pontuação"*. Lê-se da contagem das letras, que todas as fichas com
    # Mérito lidas desde 29/10/2026 já têm, e por isso não espera por nenhuma releitura.
    com_j = [lado for lado, m in (("casa", casa), ("fora", fora))
             if (m.get("marcas_fora_do_x") or {}).get("J")]
    if com_j:
        resumo["com_j"] = com_j
    return resumo


def _resultado_conhecido(caminho: pathlib.Path) -> tuple | None:
    """Resultado já publicado para este jogo, ou None se ainda não existe ficheiro."""
    try:
        d = json.loads(caminho.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return (d.get("golos_casa"), d.get("golos_fora"), d.get("estado"))


def _proxima_hora(agenda: list[dict], hoje: str, agora: datetime) -> str | None:
    """A hora do próximo jogo de hoje que ainda não começou, ou `None` se não há mais.

    É o que permite ao ciclo em CI decidir entre ficar a sondar e sair já: sem isto só sabe
    "há jogos por começar", e ficava acordado horas a fazer rondas vazias contra o servidor
    da federação por causa de um jogo que só é às 18:00.
    """
    agora_hm = agora.strftime("%H:%M")
    horas = [j["hora"][:5] for j in agenda
             if j["data"] == hoje and j.get("hora") and j["hora"][:5] > agora_hm]
    return min(horas) if horas else None


LISBOA = ZoneInfo("Europe/Lisbon")


def _agora() -> datetime:
    """A hora de Lisboa, numa função para os testes a poderem fixar.

    Existe por causa de uma falha real e repetida: as corridas agendadas das 23:38 e 00:06
    UTC falharam duas noites seguidas — 06/10 e 07/10/2026 — e o dono recebeu um email de
    cada vez. Não era o agendador da GitHub, era um teste nosso.

    O teste constrói "um jogo de há quatro horas" com a **data de hoje** e a hora de
    `agora - 4h`. Depois da meia-noite em Lisboa isso dá um jogo marcado para hoje às
    20:38 — vinte horas no futuro, não quatro no passado. O `em_atraso` ignorava-o, e com
    razão; era a expectativa do teste que estava errada.

    Com o relógio aqui, um teste fixa o instante e a regra deixa de depender da hora a que
    a Action calha correr. É a terceira vez que esta família de erros — data local contra
    data UTC, e agora a passagem da meia-noite — custa tempo neste projecto.
    """
    return datetime.now(LISBOA)


#: De quantas em quantas voltas se pede a ficha de um jogo que ainda não começou: dez voltas de
#: 30 s, cinco minutos.
PREJOGO_CADA = 10
#: Até quanto tempo depois da hora marcada um jogo que não começou se continua a pedir em todas
#: as voltas, para o apito inicial aparecer logo.
TOLERANCIA_DO_APITO = timedelta(minutes=15)
#: O que se escreve na ficha de um jogo enquanto a mesa não dá o apito inicial.
SEM_COMECAR = "Jogo sem começar"
#: Estados em que a fonte diz que o jogo parou sem acabar. Nenhuma ficha real com eles em
#: `data-samples/` a 06/12/2026, por isso não se sabe se voltam a mudar no mesmo dia: pedem-se
#: de 5 em 5 min, como um jogo atrasado, em vez de em todas as voltas.
PARADOS = ("Jogo Adiado", "Jogo Suspendido")


def _convocatoria_completa(guardada: dict) -> bool:
    """As duas equipas já têm jogadores na ficha — cinco em pista, no mínimo.

    A fonte preenche a convocatória de uma vez, quando a mesa a lança (medido a 04/10/2026: três
    horas antes a ficha está vazia, e 25 minutos antes já tem as duas listas).

    A equipa técnica vem na mesma lista, com `papel` (D, T, T2, MAS), e não conta: três
    jogadores com o delegado e o treinador não são uma convocatória.
    """
    equipas = guardada.get("equipas") or []
    return len(equipas) == 2 and all(
        sum(1 for p in e.get("jogadores") or [] if not p.get("papel")) >= 5 for e in equipas)


def _vale_a_ficha(guardada: dict | None, inicio: datetime, agora: datetime, ronda: int) -> bool:
    """**Se esta volta pede a ficha de um jogo que está dentro da janela ao vivo.**

    Até 06/12/2026 pedia-se a ficha de 30 em 30 s desde 25 min antes da hora marcada, e o dono
    perguntou porquê: *"não me faz sentido estar a pedir de 30 em 30 segundos a ficha de jogo
    quando o mesmo ainda não começou"*. Não fazia. Eram ~47 fichas por jogo antes do apito
    (25 min a uma volta de ~32 s, medida no piloto de 05 e 06/12), perto de um terço do que um
    jogo custava à APL, para apanhar uma convocatória que chega de uma vez só.

    A regra, decidida com ele nesse dia:

    * **antes da hora marcada**, de 5 em 5 min, e só até a convocatória estar completa — depois
      disso não há nada a ganhar até ao apito. **1 a 5 fichas por jogo, em vez de ~47**;
    * **da hora marcada até 15 min depois**, em todas as voltas, para o início aparecer logo
      mesmo num jogo que comece atrasado;
    * **depois disso, ainda sem começar**, de 5 em 5 min até a janela ao vivo fechar (3 h). Um
      jogo adiado custava 3 h de voltas, ~360 fichas; agora custa ~65. Medido de 01/10 a
      06/12/2026: 6 jogos em 692 estavam na agenda da manhã e não se jogaram nesse dia.

    Não há corte "adiado às duas horas", e houve. A ficha guardada pode ser velha — o ciclo caiu
    a 05/10 com a ficha de antes do apito em disco —, e um corte assim deixava de pedir, ao
    regressar, um jogo que já ia na segunda parte. A revisão de 06/12/2026 apanhou-o.

    **Um jogo que esta volta salta continua aberto**: quem chama conta-o como a decorrer (ver
    `comando_aovivo`), senão o ciclo desliga às 19:20 com um jogo das 19:00 por começar.

    Um jogo a decorrer pede-se em todas as voltas, como sempre: é aí que estão os golos.
    `ronda % PREJOGO_CADA == 1` dá a primeira volta de cada corrida, e por isso um jogo é visto
    logo que uma corrida arranca.
    """
    if guardada is None:
        return True                                  # nunca a vimos: é a primeira
    estado = guardada.get("estado")
    if estado == "Jogo Terminado":
        return False
    de_vez = PREJOGO_CADA <= 1 or ronda % PREJOGO_CADA == 1
    if estado in PARADOS:
        return de_vez
    if estado != SEM_COMECAR:
        return True                                  # a decorrer, ou ao intervalo
    if agora < inicio:
        return de_vez and not _convocatoria_completa(guardada)
    if agora - inicio <= TOLERANCIA_DO_APITO:
        return True
    return de_vez


#: o tempo de espera de cada ficha no ao vivo (ver `comando_aovivo`); a ficha vem em ~1 s
FICHA_AO_VIVO_S = 10.0


def _ficha_em_disco(destino: pathlib.Path, id_jogo) -> dict | None:
    """A ficha publicada de um jogo, ou `None` se não há ou não se lê."""
    try:
        return json.loads((destino / "match" / f"{id_jogo}.json").read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _fechar_provas(destino: pathlib.Path, comps, agenda: list[dict], hoje: str, fonte, id_temp) -> None:
    """**O fecho das provas que mexeram**: a tabela da fonte depois do último jogo de hoje, a nossa
    tabela e os marcadores. Era o fim do `comando_aovivo`, e saiu para aqui a 20/12/2026 (passo 2b.3
    da Decisão 9) para o contentor o fazer também quando é o objecto do Worker a fazer as voltas
    (`comando_fechar`). O código é o mesmo; só a ficha guardada se lê do disco, sem a regra da ficha
    de outro dia — que o `tabela_agora` nunca usou, porque a chamava sem a data."""
    for comp in sorted(comps):
        # uma prova que rebente não leva as outras, nem a agenda, que se escreve a seguir
        # (19/12/2026; ver "um jogo que falha não leva a volta com ele")
        try:
            alvo = destino / "comp" / f"{comp}.json"
            try:
                d = json.loads(alvo.read_text())
            except (OSError, json.JSONDecodeError) as e:
                print(f"  competição {comp}: {e}", file=sys.stderr)
                continue

            # **Onde a fonte não publica tabela, não se lhe pede uma.**
            #
            # Nos Escolares e nos Benjamins a tabela é a nossa — ver `vale_calcular` — e
            # pedir a página de classificação a cada jogo que fecha era um pedido inútil
            # ao servidor da federação por jogo. No sábado de 10/10 são 36 jogos em cinco
            # escalões; a conta soma.
            #
            # Saber que a fonte não publica vem do nosso último retrato dela. Se ela
            # começar a publicar a meio da época, é a ronda completa do `dados.yml` que
            # o nota — ela vai buscar as 37 tabelas de duas em duas horas ao fim de
            # semana — e a partir daí esta condição passa a ser falsa sozinha.
            nossa = vale_calcular(d.get("competicao", {}).get("nome", ""),
                                  d.get("classificacao"))
            # **Só depois do último jogo da prova hoje** (17/12/2026, A5 em `docs/03-backlog.md`).
            # Até aqui pedia-se a cada jogo que fechava: uma prova com três jogos à tarde pedia
            # a tabela três vezes, e as duas primeiras ficavam velhas uma hora depois. Decisão
            # do dono a 16/12: *"depois do último jogo de cada prova"*. A nossa tabela, mais
            # abaixo, não espera — é uma conta.
            ultimo = tabela_agora([(_ficha_em_disco(destino, x["id"]) or {}).get("estado") for x in agenda
                                   if x.get("comp") == comp and x.get("data") == hoje and x.get("id")])
            if not ultimo:
                print(f"  tabela {comp}: fica para depois do último jogo de hoje", file=sys.stderr)
            elif nossa:
                # a ronda da noite vê a marca e não volta a pedir — ver `TABELA_DEPOIS_DO_ULTIMO`
                d[TABELA_DEPOIS_DO_ULTIMO] = hoje
            if not nossa and ultimo:
                try:
                    tabela = classificacao(
                        fonte.seccao("clasificacion", id_comp=comp, id_temp=id_temp).html,
                        comp, id_temp)
                    d["classificacao"] = para_dicionario(tabela)["grupos"]
                    # só com a tabela na mão: uma que falhou fica para a ronda da noite
                    d[TABELA_DEPOIS_DO_ULTIMO] = hoje
                except Exception as e:
                    # A tabela da fonte falhou. **Não se salta a competição por isso**: a
                    # nossa não depende dela, e para os escalões sem tabela publicada era
                    # a única que havia. O `continue` que estava aqui deixava a tabela
                    # calculada presa na jornada anterior enquanto os jogos já mostravam
                    # o resultado novo.
                    print(f"  classificação {comp}: {e}", file=sys.stderr)

            # A tabela calculada tem de andar com os resultados. Não custa um pedido: o
            # `_actualizar_calendario` já escreveu o resultado neste ficheiro, e a conta
            # sai dos jogos que ele tem dentro.
            if vale_calcular(d.get("competicao", {}).get("nome", ""), d.get("classificacao")):
                d["classificacao_calculada"] = [
                    para_dicionario(g) for g in calcular_de_json(d.get("jogos") or [])
                ]
            alvo.write_text(json.dumps(d, ensure_ascii=False, indent=1))
            # e os marcadores, com a ficha final que acabou de chegar: zero pedidos
            contados = _marcadores_do_disco(destino, comp, d.get("jogos") or [])
            if contados is not None:
                print(f"  marcadores {comp}: {contados} jogos", file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print(f"  competição {comp} não se tratou: {type(e).__name__}: {e}", file=sys.stderr)


def comando_aovivo(args) -> int:
    """Actualiza só os jogos que estão a decorrer (B9.17).

    O `publicar` percorre as 37 competições e demora minutos — não serve para acompanhar um
    jogo. Isto parte da `agenda.json` já publicada, escolhe os jogos cuja hora já passou e
    que ainda não têm resultado, e vai buscar **só esses**. No pico da época são 15 jogos à
    mesma hora, ou seja 15 pedidos por ronda: ao nosso ritmo de 1/s, 15 segundos.

    A sonda de 02/10 provou que vale a pena — a fonte reflecte os golos enquanto o jogo
    decorre, com latência abaixo dos 3 minutos que conseguimos medir.
    """
    destino = pathlib.Path(args.destino)
    agenda_f = destino / "agenda.json"
    agenda = json.loads(agenda_f.read_text())["jogos"]

    agora = _agora()
    hoje = agora.date().isoformat()
    # **Só os jogos pedidos**, quando há lista (`--so-jogos`): o piloto ao vivo do site de
    # testes, de 05/12/2026, segue uns poucos jogos escolhidos pelo dono para custar ~150
    # pedidos por jogo em vez de duplicar o ao vivo inteiro. A agenda fica toda — é ela que se
    # reescreve no fim — e a escolha só decide quem se vai buscar.
    so = {int(x) for x in (getattr(args, "so_jogos", None) or "").split(",") if x.strip()}
    escolhido = (lambda j: j.get("id") in so) if so else (lambda j: True)

    def guardada(id_jogo: int, data_do_jogo: str | None = None) -> dict | None:
        """A ficha que publicámos deste jogo, ou `None` se ainda não há, ou não se lê.

        **Uma ficha de outro dia conta como "sem começar"** (17/12/2026, ver
        `ficha_de_outro_dia`). A 11/12 o 10121 tinha guardada a ficha de 01/12, "Jogo Terminado"
        0–0, e o `_vale_a_ficha` nunca o pedia: o jogo das 21:00 ficou sem directo. Como "sem
        começar", e não como `None`, para seguir a cadência de um jogo por começar — de 5 em 5 min
        antes da hora, em todas as voltas nos 15 min a seguir — e não a de um jogo a decorrer:
        a APL pode continuar a servir a ficha velha a noite inteira, e um adiado custava ~360
        fichas em vez de ~65."""
        try:
            g = json.loads((destino / "match" / f"{id_jogo}.json").read_text())
        except (OSError, json.JSONDecodeError):
            return None
        if (g.get("estado") == "Jogo Terminado"
                and data_do_jogo and ficha_de_outro_dia(g.get("data"), data_do_jogo, agora.date())):
            # sem a convocatória velha, senão o `_convocatoria_completa` dava-a por lida
            return {**g, "estado": SEM_COMECAR, "situacao": SEM_COMECAR, "equipas": []}
        return g

    def na_janela(j: dict) -> datetime | None:
        """A hora marcada, se o jogo está na janela ao vivo; `None` se não está.

        Começou, ou está para começar, e ainda não acabou.

        O critério **não** pode ser "ainda não tem resultado": um jogo a decorrer tem
        resultado, e a primeira versão deste filtro deixava de seguir cada jogo exactamente
        no momento em que ele se tornava interessante. O que marca o fim é o estado que a
        fonte põe na ficha.
        """
        if j["data"] != hoje or not j.get("id") or not j.get("hora") or not escolhido(j):
            return None
        # `--antes` minutos antes da hora marcada: é quando a mesa lança a convocatória,
        # e é a única janela em que ela existe na fonte. Medido a 04/10: três horas antes,
        # a ficha está vazia.
        #
        # A comparação é entre instantes e não entre textos "HH:MM". Com texto, a janela
        # partia-se à meia-noite: às 23:41 o limite de cima era "00:06" e `"23:31" <= "00:06"`
        # é falso, por isso um jogo ainda a decorrer desaparecia da ronda. Foram os testes
        # a apanhá-lo, por acaso de estarem a correr às 23:41.
        try:
            hora = datetime.strptime(j["hora"][:5], "%H:%M").time()
        except ValueError:
            return None
        inicio_jogo = datetime.combine(agora.date(), hora, tzinfo=agora.tzinfo)
        if not (agora - timedelta(hours=args.janela) <= inicio_jogo
                <= agora + timedelta(minutes=args.antes)):
            return None
        return inicio_jogo

    def em_atraso(j: dict) -> bool:
        """Hoje, a hora já passou há muito, e continuamos sem o resultado final.

        É a rede de recolha deste comando, e nasceu de um buraco real. A 05/10 o `dados.yml`
        perdeu as corridas das 14h e das 16h — o agendador da GitHub outra vez — e este
        ciclo não estava de pé entre as 12h30 e as 17h50. Resultado: o A STUART HCM–PAREDE
        FC A das 15h30 ficou sem resultado nenhum na app até à noite, como se não tivesse
        sido jogado, e o HC VASCO GAMA das 12h ficou preso em "2ª Parte" sete horas depois
        do apito final. A fonte tinha os dois, e tinha-os na página de calendário.

        A `janela` de três horas é a razão: serve para decidir quem **seguir ao vivo**, e um
        jogo das 15h30 às 19h37 está fora dela. Mas um jogo fora da janela e sem resultado
        não é um jogo que não interessa — é um jogo que nos escapou.

        Duas cautelas, porque isto bate num servidor de uma federação:
        só de `cada_atraso` em `cada_atraso` rondas (cinco minutos, por omissão), e só
        enquanto o apito inicial estiver a menos de `atraso_max` horas. Um jogo adiado
        nunca terá resultado, e sem o segundo limite ficaríamos a perguntar por ele até à
        meia-noite.
        """
        if j["data"] != hoje or not j.get("id") or not j.get("hora") or not escolhido(j):
            return False
        try:
            hora = datetime.strptime(j["hora"][:5], "%H:%M").time()
        except ValueError:
            return False
        inicio_jogo = datetime.combine(agora.date(), hora, tzinfo=agora.tzinfo)
        # dentro da janela já é a ronda normal que trata dele
        if inicio_jogo >= agora - timedelta(hours=args.janela):
            return False
        if agora - inicio_jogo > timedelta(hours=args.atraso_max):
            return False
        # Um jogo que a ficha ainda dá por começar, três horas depois da hora marcada, é um jogo
        # adiado: o ciclo deixou de o pedir quando a janela fechou, e a recolha não o retoma.
        # O resultado, se o houver, vem do calendário na ronda completa, não desta ficha.
        g = guardada(j["id"], j["data"])
        if g is not None and g.get("estado") == SEM_COMECAR:
            return False
        # sem resultado, ou ainda com a marca de "a decorrer" acesa muito depois do fim
        return j.get("gc") is None or bool(j.get("ao_vivo"))

    # Os jogos da janela que esta volta **não** pede — antes do apito com a convocatória já
    # lida, ou atrasados fora da volta de 5 em 5 min — continuam abertos, e contam como a
    # decorrer nas linhas que o ciclo lê. Sem isto, o jogo das 19:00 ainda por começar às
    # 19:20 não estava nem a decorrer nem por vir, e o ciclo desligava (revisão de 06/12/2026).
    acorda: list[dict] = []
    em_espera = 0
    for j in agenda:
        inicio_jogo = na_janela(j)
        if inicio_jogo is None:
            continue
        g = guardada(j["id"], j["data"])
        if args.todos or _vale_a_ficha(g, inicio_jogo, agora, args.ronda):
            acorda.append(j)
        elif g is None or g.get("estado") != "Jogo Terminado":
            em_espera += 1
    atrasados: list[dict] = []
    # `<= 1` para `--cada-atraso 1` querer dizer "em todas as rondas" e não "nunca"
    if args.cada_atraso <= 1 or args.ronda % args.cada_atraso == 1:
        vistos = {j["id"] for j in acorda}
        atrasados = [j for j in agenda if j.get("id") not in vistos and em_atraso(j)]
        acorda += atrasados

    # Jogos de hoje cuja hora ainda não chegou. O ciclo em CI precisa disto para **não**
    # desligar nos intervalos: a 04/10 saiu às 10:51, assim que o jogo das 10:00 acabou, e
    # deixou o das 11:00 sem cobertura nenhuma. "Não há nada a decorrer" não é o mesmo que
    # "o dia acabou".
    por_vir = sum(1 for j in agenda
                  if j["data"] == hoje and j.get("hora") and escolhido(j)
                  and j["hora"][:5] > agora.strftime("%H:%M"))
    seguidos = [j for j in agenda if escolhido(j)]

    if not acorda:
        # linhas lidas pelo ciclo que corre isto em CI: é por elas que sabe quando parar
        print(f"a_decorrer={em_espera}")
        print(f"por_vir={por_vir}")
        print(f"proximo={_proxima_hora(seguidos, hoje, agora) or ''}")
        print(f"nenhum jogo pedido, {em_espera} em espera, {por_vir} ainda por começar hoje",
              file=sys.stderr)
        return 0

    por_id = {j["id"]: j for j in agenda}
    mudou = 0
    por_fechar = em_espera
    provas_tocadas: set[int] = set()
    # **Um pedido por ficha e 10 s de espera, no ao vivo** (19/12/2026). Até aqui eram 30 s e 3
    # tentativas com pausas de 1 e 2 s: ~93 s por jogo com a APL em baixo, ~23 min numa volta de 15
    # jogos. A volta seguinte, 30 s depois, já é a repetição — e é a postura certa com a fonte.
    with Fonte(args.tenant, intervalo=getattr(args, "intervalo", 1.0), tentativas=1,
               timeout=FICHA_AO_VIVO_S) as fonte:
        por_ler: list[int] = []
        for n, j in enumerate(acorda):
            # **Um jogo que falha não leva a volta com ele** (19/12/2026). Até aqui uma ficha que
            # não viesse rebentava o comando inteiro: os jogos seguintes da lista ficavam sem
            # actualização, a agenda não se escrevia, e uma ficha que falhasse sempre parava-os a
            # todos até o ciclo desistir (no `scripts/aovivo.sh`, à primeira: sem `a_decorrer=`
            # na saída, dava o dia por acabado). E o ficheiro de um jogo já escrito antes do
            # rebentar ficava com o resultado novo e a agenda com o velho — ver "o resultado que
            # ficou para trás", mais abaixo.
            try:
                pagina = fonte.jogo(j["id"]).html
            except RuntimeError as e:
                por_ler.append(j["id"])
                por_fechar += 1
                print(f"  #{j['id']} não se leu: {e} — fica para a volta seguinte", file=sys.stderr)
                if a_fonte_esta_mal(e):
                    resto = [x["id"] for x in acorda[n + 1:]]
                    por_ler += resto
                    por_fechar += len(resto)
                    print(f"  a APL não está a responder: {len(resto)} jogos ficam para a volta "
                          "seguinte, sem lhe pedir mais nada nesta", file=sys.stderr)
                    break
                continue
            try:
                fx = ficha(pagina, j["id"])
                if vale_merito(j.get("prova") or ""):
                    # a medição da grelha durante o jogo (S22): a mesma página, zero pedidos, e
                    # nunca pode deitar abaixo uma ronda — ver `resumo_ao_vivo`
                    try:
                        resumo = resumo_ao_vivo(pagina)
                    except Exception as e:  # noqa: BLE001
                        resumo = f"erro={type(e).__name__}"
                    print(f"grelha #{j['id']} {fx.estado or fx.periodo or '?'} "
                          f"{fx.relogio or '-'} {resumo}", file=sys.stderr)
                alvo = destino / "match" / f"{j['id']}.json"
                antigo = json.loads(alvo.read_text()) if alvo.exists() else {}
                if (fx.estado == "Jogo Terminado" and not em_curso(antigo.get("situacao"))
                        and ficha_de_outro_dia(fx.data, j["data"], agora.date())):
                    # A APL ainda serve a ficha de quando o jogo estava marcado (o 10121 a
                    # 11/12/2026: 01/12, "Jogo Terminado" 0–0). Não é deste jogo: nada se escreve,
                    # e ele fica aberto até a mesa abrir a ficha nova, com a data de hoje.
                    #
                    # Só "terminado", e só se não o vimos a decorrer. Não sabemos — não há nenhuma
                    # versão intermédia guardada do 9817 nem do 10121 — se a APL muda a data da
                    # ficha quando a mesa a abre ou só no fim. Se só no fim, um jogo que seguimos a
                    # decorrer acabava com a data velha, e recusar esse "terminado" deixava-o aberto
                    # e pedido em todas as voltas até a janela fechar.
                    por_fechar += 1
                    print(f"  {j['hora'][:5]} #{j['id']} a ficha ainda é a de {fx.data} "
                          f"({fx.estado or 'sem estado'}) — fica por disputar", file=sys.stderr)
                    continue
                if fx.estado != "Jogo Terminado":
                    por_fechar += 1
                if fx.golos_casa is None:
                    continue
                # **Os zeros de uma ficha por começar não são resultado.** O cabeçalho de um jogo
                # por disputar diz "0 - 0", e esta ronda vai buscá-lo 25 minutos antes do apito.
                # Até 07/12/2026 iam para a agenda: a lista mostrava "0 0" num jogo por começar, e
                # o relógio (`precisamDeCobertura` e `emFalta`), que procura quem não tem `gc`,
                # deixava de o ver. A ficha publica-se na mesma, porque é pela convocatória que se
                # vem cá.
                #
                # O `gc` que a agenda já tenha **fica**: vem da página de calendário, e um jogo cuja
                # mesa nunca abriu a ficha pode ter lá o resultado que a ficha não tem.
                comecou = not por_comecar(fx.situacao or fx.estado)
                if (registo := getattr(args, "registo_intervalos", None)):
                    # a medição do intervalo por escalão (14/12/2026): a mesma ficha, 0 pedidos
                    intervalos.registar(pathlib.Path(registo), j, antigo.get("periodo"), fx.periodo,
                                        _agora())
                dados = para_dicionario(fx)
                if not comecou:
                    dados["golos_casa"] = dados["golos_fora"] = None
                dados.update(_contexto_da_ficha(j, antigo, destino))
                _nomes_do_calendario(dados, j.get("casa"), j.get("fora"))
                # O Mérito da Formação não se calcula aqui, e isso é deliberado. O boletim só
                # aparece uns minutos **depois** do apito final, por isso uma ronda ao vivo lê-o
                # sempre vazio — e escrever `merito: null` agora era pior do que não escrever
                # nada: a chave passava a existir, o `_sem_chave` da ronda completa deixava de
                # pedir a página outra vez, e o jogo ficava sem mérito para sempre. Sem a chave,
                # a ronda completa revisita uma vez, já com o jogo fechado, e acerta.
                if "merito" in antigo:
                    dados["merito"] = antigo["merito"]
                # a grelha dos períodos vem do mesmo boletim, e pela mesma razão não se lê aqui
                if "em_pista" in antigo:
                    dados["em_pista"] = antigo["em_pista"]
                novo = json.dumps(dados, ensure_ascii=False, indent=1)
                if alvo.exists() and alvo.read_text() == novo:
                    # A ficha não mudou, mas a marca da agenda pode estar errada — e era só aqui
                    # que ela se corrigia. A 31/10/2026 ficou acesa num jogo acabado, com a ficha
                    # igual ronda após ronda, até à noite. Corrigi-la não custa um pedido: a ficha
                    # já veio.
                    entrada = por_id[j["id"]]
                    antes = entrada.get("ao_vivo")
                    _marcar_em_curso(entrada, dados)
                    # **E o resultado que ficou para trás** (19/12/2026). Uma volta que rebentou depois
                    # de escrever este ficheiro e antes da agenda deixava a lista e o calendário — e
                    # por isso a tabela calculada — com o resultado velho, e esta volta, com a ficha
                    # igual, nunca o corrigia. 0 pedidos: a ficha já veio.
                    if comecou and (entrada.get("gc"), entrada.get("gf")) != (fx.golos_casa, fx.golos_fora):
                        entrada.update(gc=fx.golos_casa, gf=fx.golos_fora)
                        _actualizar_calendario(destino, j, fx.golos_casa, fx.golos_fora,
                                               fx.estado != "Jogo Terminado")
                        if fx.estado == "Jogo Terminado":
                            provas_tocadas.add(j["comp"])
                        mudou += 1
                    elif entrada.get("ao_vivo") != antes:
                        mudou += 1
                    continue
                alvo.write_text(novo)
                # `ao_vivo` é o que a app usa para marcar o jogo em curso. A app só confia nele
                # dentro de uma janela de horas a contar da hora do jogo — se esta ronda parar a
                # meio, a marca expira sozinha em vez de ficar acesa para sempre.
                vivo = fx.estado != "Jogo Terminado"
                entrada = por_id[j["id"]]
                if comecou:
                    entrada.update(gc=fx.golos_casa, gf=fx.golos_fora)
                # Uma só definição de "a decorrer" no scraper, partilhada com a ronda completa:
                # a marca, o período e o relógio saem todos da `situacao` que a ficha trouxe
                # neste mesmo pedido, e por isso custam zero pedidos. O minuto na **lista** é o
                # que diz se o jogo vai no início ou no fim, que é o que decide se se entra.
                _marcar_em_curso(entrada, dados)
                if comecou:
                    _actualizar_calendario(destino, j, fx.golos_casa, fx.golos_fora,
                                           fx.estado != "Jogo Terminado")
                # A classificação da fonte só muda quando o jogo fecha, não a cada golo. Pedi-la
                # em cada ronda eram dois terços dos nossos pedidos a não trazer nada de novo,
                # contra o servidor de uma federação.
                if fx.estado == "Jogo Terminado" and antigo.get("estado") != "Jogo Terminado":
                    provas_tocadas.add(j["comp"])
                mudou += 1
                print(f"  {j['hora'][:5]} #{j['id']} {j['casa']} {fx.golos_casa}-{fx.golos_fora} "
                      f"{j['fora']}  {fx.estado or 'a decorrer'}", file=sys.stderr)
            except Exception as e:  # noqa: BLE001 — uma ficha estranha não pára os outros jogos
                por_ler.append(j["id"])
                por_fechar += 1
                print(f"  #{j['id']} não se tratou: {type(e).__name__}: {e}", file=sys.stderr)

        # A classificação tem de vir atrás do resultado, senão o ficheiro da competição fica
        # a dizer duas coisas diferentes: jogos já com resultado e uma tabela que ainda não
        # os conta. Foi o teste de reprodução (B9.13) que apanhou isto, e tinha razão — é
        # incoerência a sério, e via-se na app.
        if provas_tocadas:
            # A época não muda a meio de uma janela de quatro horas — e agora o código faz o
            # que este comentário já dizia. Lê-se do `competitions.json` em disco, que a
            # ronda completa acabou de publicar, e só se pergunta à fonte quando ele não
            # responde. Ver `_temporada_em_disco`: eram 96 pedidos num sábado.
            id_temp = args.id_temp or _temporada_em_disco(destino) or _temporada_corrente(fonte)
            _fechar_provas(destino, provas_tocadas, agenda, hoje, fonte, id_temp)

    if mudou:
        agenda_f.write_text(json.dumps({"jogos": agenda}, ensure_ascii=False))
        meta_f = destino / "meta.json"
        meta = json.loads(meta_f.read_text())
        meta["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        meta["ao_vivo"] = True
        # o custo desta ronda ao vivo: um pedido por jogo seguido, mais o que a recolha dos
        # atrasados tenha ido buscar
        meta["pedidos_fonte"] = fonte.pedidos
        meta["pedidos_falhados"] = fonte.falhados
        meta["pedidos_por_tipo"] = dict(sorted(fonte.por_tipo.items()))
        meta["pedidos_dia"] = acumular_pedidos(meta, fonte, hoje)
        # o ciclo volta a pedir a tabela quando um jogo fecha, e é aí que uma equipa em falta
        # aparece ou desaparece — ver `tabelas_incompletas.py`
        meta["tabelas_incompletas"] = tabelas_incompletas.no_disco(destino)
        meta_f.write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    # `a_decorrer` conta os que a fonte ainda **não** fechou. O ciclo em CI pára por este
    # número e não por "quantos mudaram": entre dois golos pode não mudar nada durante
    # minutos, e desligar aí era desligar a meio do jogo.
    print(f"a_decorrer={por_fechar}")
    print(f"por_ler={','.join(str(i) for i in por_ler)}")
    # os que esta volta leu e tratou (20/12/2026): com o `por_ler`, o `/estado` diz jogo a jogo
    # quem foi actualizado em cada volta — e o ensaio de avarias mede por aqui o buraco de cada um
    print(f"lidos={','.join(str(j['id']) for j in acorda if j['id'] not in por_ler)}")
    print(f"por_vir={por_vir}")
    print(f"proximo={_proxima_hora(seguidos, hoje, agora) or ''}")
    print(f"{len(acorda)} jogos sondados, {mudou} com novidade, "
          f"{por_fechar} a decorrer, {por_vir} por começar"
          + (f", {len(atrasados)} em atraso" if atrasados else ""), file=sys.stderr)
    return 0


def _marcar_em_curso(entrada: dict | None, ficha: dict) -> None:
    """Põe — ou tira — a marca de "a decorrer" numa entrada da agenda, a partir da ficha.

    Um jogo a decorrer **tem** resultado, e a página de calendário dá-o sem dizer que ainda
    está a contar. Sem esta marca, uma ronda completa apanhada a meio de um jogo publica o
    parcial como se fosse final: a 04/10 às 16:26 a ronda apanhou o Lourinhã–Stuart ao
    minuto 1 e a app mostrou "terminado 0–0" até ao fim do dia — o jogo acabou 9–1.

    A ficha que a mesma ronda grava até trazia `situacao: "1ª Parte (19:00)"`. A informação
    estava lá; a agenda é que a deitava fora.
    """
    if entrada is None:
        return
    if em_curso(ficha.get("situacao")):
        entrada["ao_vivo"] = True
        for chave in ("periodo", "relogio", "situacao"):
            if ficha.get(chave):
                entrada[chave] = ficha[chave]
    else:
        for chave in ("ao_vivo", "periodo", "relogio", "situacao"):
            entrada.pop(chave, None)


def _nomes_do_calendario(dados: dict, casa: str | None, fora: str | None) -> None:
    """Uma ficha sem equipas fica com os nomes do calendário.

    A ficha de um jogo por começar pode vir da fonte **sem equipas nenhumas**: a mesa ainda não
    lançou a convocatória, e o cabeçalho com os nomes também não está lá. Apanhado pelo dono a
    31/10/2026 no Parede FC A – FSE/AJ Salesiana de sub-13 (jogo 9521): a ronda ao vivo foi
    buscá-la aos 20 minutos antes do apito e publicou `casa: ""` e `fora: ""`. A ficha de jogo
    mostrou dois círculos sem emblema, e tocar num deles dava "página não encontrada", porque o
    endereço da equipa sai do nome.

    O calendário já sabe quem joga, e ler os nomes daí não custa nenhum pedido. Só se preenche o
    que vem vazio: quando a ficha traz nomes, são esses que mandam.
    """
    if not dados.get("casa") and casa:
        dados["casa"] = casa
    if not dados.get("fora") and fora:
        dados["fora"] = fora


def _contexto_da_ficha(entrada: dict, antigo: dict, destino: pathlib.Path) -> dict:
    """O escalão, a série e a jornada — que a página da fonte não traz.

    **Preserva o que já lá estava e, quando não há nada, tira-o da agenda.** A segunda metade
    é a correcção de 08/10/2026, e nasceu de o dono abrir a ficha de um jogo a decorrer e não
    encontrar nem o separador da classificação nem o escalão.

    A causa: a ficha de um jogo só nasce quando a mesa lança a convocatória, à hora do jogo —
    ou seja, **é esta ronda que a cria**. Antes, o `antigo` estava vazio, não havia nada a
    preservar, e a ficha ficava sem `competicao_id`. Sem ele a app não sabe que competição
    carregar e o separador da tabela não aparece. Corrige-se na ronda completa seguinte, mas
    essa é a das 00:30 — horas depois de as pessoas terem olhado.

    A agenda sabe tudo isto sem custar um pedido. A `jornada` é a excepção: só vive no
    ficheiro da competição, e lê-se dali, que é disco local.
    """
    contexto = {
        "competicao_id": entrada.get("comp"),
        "categoria": entrada.get("cat"),
        "grupo_id": entrada.get("grupo_id"),
        "grupo_nome": entrada.get("grupo_nome"),
        "serie": entrada.get("serie"),
    }
    # o que já lá estava manda: veio da ronda completa, que viu a prova inteira
    for chave, valor in contexto.items():
        if antigo.get(chave) is not None:
            contexto[chave] = antigo[chave]

    jornada = antigo.get("jornada")
    if jornada is None and entrada.get("comp"):
        comp = destino / "comp" / f"{entrada['comp']}.json"
        try:
            for jogo in json.loads(comp.read_text()).get("jogos") or []:
                if jogo.get("id") == entrada.get("id"):
                    jornada = jogo.get("jornada")
                    break
        except (OSError, json.JSONDecodeError):
            jornada = None
    contexto["jornada"] = jornada
    return contexto


def _sem_resultado_de_outro_dia(cal: Calendario, destino: pathlib.Path, hoje: date) -> list[int]:
    """Tira ao calendário o resultado que vem de uma ficha de outro dia (ver `ficha_de_outro_dia`).

    O calendário da APL dá o resultado da ficha que tem, e no 10121 a 11/12/2026 era a ficha
    velha de quando o jogo estivera marcado: 0–0 com "Jogo Terminado". Sem resultado, o jogo
    volta a ser um jogo por disputar em tudo o que sai do calendário — a agenda, o `comp/<id>.json`,
    a nossa tabela calculada — e a ronda **não pede a ficha** (`jogo.disputado` é falso), por
    isso isto custa zero pedidos.

    Só quando o resultado do calendário **é** o da ficha guardada. Se for outro, o jogo já se
    jogou e a APL actualizou o calendário antes de nós termos a ficha nova: o resultado fica, e a
    ronda pede a ficha porque o resultado conhecido mudou. Devolve os ids tirados, para o registo.
    """
    tirados = []
    for i, jogo in enumerate(cal.jogos):
        if jogo.id is None or not jogo.disputado:
            continue
        try:
            guardada = json.loads((destino / "match" / f"{jogo.id}.json").read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if not ficha_de_outro_dia(guardada.get("data"), jogo.data, hoje):
            continue
        if (guardada.get("golos_casa"), guardada.get("golos_fora")) != (jogo.golos_casa, jogo.golos_fora):
            continue
        cal.jogos[i] = replace(jogo, golos_casa=None, golos_fora=None)
        tirados.append(jogo.id)
        print(f"      jogo {jogo.id}: a ficha é de {guardada.get('data')} e o jogo é a "
              f"{jogo.data.isoformat()} — o {jogo.golos_casa}-{jogo.golos_fora} não conta, "
              "fica por disputar", file=sys.stderr)
    return tirados


def _actualizar_calendario(destino: pathlib.Path, jogo: dict, gc: int, gf: int,
                           ao_vivo: bool) -> None:
    """O resultado também vive no ficheiro da competição, que é o que alimenta a tabela.

    Daí o `ao_vivo`: a tabela tem de saber que este resultado ainda não conta.
    """
    alvo = destino / "comp" / f"{jogo['comp']}.json"
    if not alvo.exists():
        return
    d = json.loads(alvo.read_text())
    for j in d["jogos"]:
        if j.get("id") == jogo["id"]:
            j["golos_casa"], j["golos_fora"] = gc, gf
            if ao_vivo:
                j["ao_vivo"] = True
            else:
                j.pop("ao_vivo", None)
    alvo.write_text(json.dumps(d, ensure_ascii=False, indent=1))


def _buscar_emblema(url: str, intervalo: float = 1.0) -> bytes:
    """Um emblema da fonte, **com o mesmo compasso de um segundo** das outras páginas.

    Até 12/11/2026 isto era um `httpx.get` seco, sem espera: um emblema novo de vez em quando
    na APL não se notava. A primeira ronda do Placard traz 14 de uma vez, e o servidor é o
    mesmo que serve a APL (`docs/11-ligas-nacionais.md`) — 14 pedidos colados uns aos outros
    contra a regra de um por segundo. Os emblemas ficam fora da `Fonte` e da contagem dela
    como antes; só passam a esperar a sua vez.
    """
    import time as relogio
    relogio.sleep(intervalo)
    return httpx.get(url, timeout=30, headers={"User-Agent": UA}).raise_for_status().content


def _marcadores_do_disco(destino: pathlib.Path, comp: int, jogos: list[dict]) -> int | None:
    """Os marcadores de uma competição, refeitos com as fichas que já estão em disco.

    **Existe por causa da sugestão #49 do arquivo privado, de 14/11/2026:** *"Os golos não estão
    actualizados"*, nos marcadores da Sub-13 série B. Estava certa. O quadro só se fazia na ronda
    completa, e nesse sábado ela só correu às 14:47 e às 20:26: o jogo das 14:45 ficou quatro
    horas fora dos marcadores (16 jogos contados às 14:49, 18 às 20:28), com o resultado e a
    ficha já certos na app.

    O ciclo ao vivo acabou de guardar a ficha final, por isso isto custa **zero pedidos**. Contam
    os jogos com resultado e sem a marca `ao_vivo`, que é a mesma regra da tabela: um jogo a
    decorrer ainda não conta. É a mesma conta (`agregar`) da ronda completa, que continua a
    refazer o quadro inteiro a partir da fonte; isto só o adianta.
    """
    fichas = []
    for j in jogos:
        if j.get("id") is None or j.get("golos_casa") is None or j.get("ao_vivo"):
            continue
        try:
            fichas.append(json.loads((destino / "match" / f"{j['id']}.json").read_text()))
        except (OSError, json.JSONDecodeError):
            continue
    if not fichas:
        return None
    quadro = agregar(fichas, comp)
    (destino / "scorers").mkdir(parents=True, exist_ok=True)
    (destino / "scorers" / f"{comp}.json").write_text(
        json.dumps(para_dicionario(quadro), ensure_ascii=False, indent=1))
    return quadro.jogos_considerados


def _ficha_completa(pagina: str, jogo_id: int, *, prova_nome: str, casa: str | None,
                    fora: str | None, alvo: pathlib.Path, reler_merito: bool,
                    hoje: date) -> tuple[dict, bool]:
    """A ficha lida como a ronda completa a lê: com o Mérito e a grelha dos períodos nas provas
    que os têm. Devolve `(dados, o_merito_mudou_na_releitura)`. Partilhada desde 17/12/2026 com a
    ficha depois do jogo (`comando_fichas`), que tem de a ler exactamente da mesma maneira."""
    dados = para_dicionario(ficha(pagina, jogo_id))
    _nomes_do_calendario(dados, casa, fora)
    mudou = False
    if vale_merito(prova_nome):
        antigo = json.loads(alvo.read_text()) if alvo.exists() else {}
        lido = _merito_da_ficha(pagina, dados)
        dados["merito"] = (_merito_a_guardar(lido, antigo.get("merito"))
                           if reler_merito else lido)
        if lido is None and dados["merito"] is not None:
            print(f"Jogo {jogo_id}: o boletim desapareceu na releitura; fica o "
                  "Mérito que já estava", file=sys.stderr)
        if reler_merito:
            # sem a contagem das letras, que as fichas antigas não tinham: senão
            # cada releitura contava como "mudou"
            if _sem_marcas(antigo.get("merito")) != _sem_marcas(dados["merito"]):
                mudou = True
                print(f"Mérito do jogo {jogo_id} mudou na releitura semanal", file=sys.stderr)
            dados["merito_revisto"] = hoje.isoformat()
        elif antigo.get("merito_revisto"):
            # uma ficha relida por outra razão (um resultado corrigido) não volta
            # a contar como por reler
            dados["merito_revisto"] = antigo["merito_revisto"]
        # a grelha dos períodos, na tabela das Equipas: atleta a atleta, do mesmo HTML. Um boletim
        # que desaparece numa releitura não apaga a que já estava — a mesma razão
        # do `_merito_a_guardar`
        pista = em_pista(pagina, dados)
        dados["em_pista"] = (antigo["em_pista"] if pista is None and antigo.get("em_pista")
                             else pista)
    return dados, mudou


def _merito_com_nomes_do_calendario(ficha: dict, jogo: dict | None) -> list[dict]:
    """O Mérito de um jogo, com as equipas escritas como o **calendário** as escreve.

    A tabela do Mérito soma por nome, e o nome vem do boletim; a classificação, as páginas de
    equipa e o aviso de boletim em falta vêm do calendário. Quando a fonte escreve a mesma
    equipa de duas maneiras, a tabela parte-a em duas. Apanhado a 02/01/2027 pelo teste
    `semBoletim` do web, que impediu o site de testes de publicar: nos Benjamins Nível I Série A
    (prova 465) a APL passou a chamar `FSE/AJ SALESIANA A` à `FSE/AJ SALESIANA` a meio da época.
    Os boletins 10025 e 10029, relidos depois disso, traziam o `A`; os dez anteriores não. A
    tabela mostrava a mesma equipa com 11 jogos e com 2, e o aviso do jogo sem boletim deixava
    de nomear o CACO A porque as contas já não batiam.

    **Troca-se por jogo, não por semelhança.** O jogo sabe quem é a casa e quem é a fora nos
    dois sítios, e é isso que liga um nome ao outro — sem adivinhar que `X` e `X A` são o mesmo
    clube, que numa série com `X A` e `X B` estaria errado. Sem o jogo no calendário, ou com as
    duas equipas da ficha com o mesmo nome, fica como a ficha diz.
    """
    merito = ficha.get("merito") or []
    if not jogo:
        return merito
    troca = {}
    if ficha.get("casa") != ficha.get("fora"):
        for lado in ("casa", "fora"):
            antes, depois = ficha.get(lado), jogo.get(lado)
            if antes and depois and antes != depois:
                troca[antes] = depois
    if not troca:
        return merito
    return [{**m, "equipa": troca.get(m.get("equipa"), m.get("equipa"))} for m in merito]


def _escrever_merito(destino: pathlib.Path, prova_id: int, nome: str, fichas: list[dict],
                     agenda_por_id: dict[int, dict]) -> None:
    """O `merito/<id>.json` de uma prova, e o resumo de cada jogo na agenda.

    Ficheiro próprio e não uma chave no `comp/`, por duas razões: o `comp/` já foi escrito antes de
    haver fichas, e um caminho novo não mexe no contrato `/v1` que os telemóveis têm em cache. É a
    mesma escolha do `scorers/`."""
    com_merito = [f for f in fichas if f.get("merito")]
    for f in com_merito:
        resumo = _resumo_do_merito(f)
        if resumo and f.get("id") in agenda_por_id:
            agenda_por_id[f["id"]]["merito"] = resumo
    (destino / "merito").mkdir(parents=True, exist_ok=True)
    (destino / "merito" / f"{prova_id}.json").write_text(json.dumps({
        "competicao_id": prova_id,
        "nome": nome,
        "jogos_lidos": len(com_merito),
        # jogos disputados cujo boletim a fonte não publicou: a tabela está
        # incompleta nessa medida, e quem a lê tem direito a saber quanto
        "jogos_sem_boletim": len(fichas) - len(com_merito),
        "linhas": [para_dicionario(l) for l in escalonar(
            m for f in com_merito
            for m in _merito_com_nomes_do_calendario(f, agenda_por_id.get(f.get("id"))))],
    }, ensure_ascii=False, indent=1))


def comando_publicar(args) -> int:
    """Gera a árvore /v1 completa que a PWA consome.

    O crawl das fichas é incremental (B1.19): só se busca `partido.asp` de um jogo que
    ainda não tenha ficheiro ou cujo resultado tenha mudado. Sem isto seriam milhares de
    páginas de ~80 KB a cada execução do cron, o que é indefensável contra o servidor de
    uma federação.
    """
    destino = pathlib.Path(args.destino)
    hoje = _agora().date()
    for pasta in ("comp", "match", "merito", "scorers"):
        (destino / pasta).mkdir(parents=True, exist_ok=True)

    intervalo = getattr(args, "intervalo", 1.0)
    # **O que esta ronda lê, e o que vem do disco** (17/12/2026, ver `leituras.py`). Sem estas
    # opções é a ronda de sempre: a lista, os calendários todos, as tabelas pela regra.
    do_disco_lista = getattr(args, "competicoes_do_disco", False)
    calendarios = _ids(getattr(args, "calendarios", None))
    sem_tabelas = getattr(args, "tabelas", "regra") == "nenhuma"
    so_reler = getattr(args, "fichas", "todas") == "so-reler"
    #: as provas cujo calendário veio do disco, para o `meta.json` dizer quantos pedidos se pouparam
    do_disco: list[int] = []

    def _do_disco(prova):
        if calendarios is None or prova.id in calendarios:
            return None
        cal = _calendario_do_disco(destino, prova, args.tenant)
        if cal is not None:
            do_disco.append(prova.id)
        return cal

    with Fonte(args.tenant, intervalo=intervalo) as fonte:
        id_temp = (args.id_temp or (_temporada_em_disco(destino) if do_disco_lista else None)
                   or _temporada_corrente(fonte))
        provas_conhecidas = _provas_do_disco(destino) if do_disco_lista else None
        provas, total, buscadas, saltadas, restritas = [], 0, 0, 0, 0
        #: as releituras do Mérito desta ronda, e em quantas ele mudou — ver `_merito_por_rever`
        merito_relido, merito_mudou = 0, 0
        #: id da prova → a razão por que não se pediu a tabela dela. Vai no `meta.json`:
        #: sem isto o gráfico da consola mostrava menos pedidos sem ninguém saber se foi
        #: poupança ou avaria, que é o defeito do B9.31 outra vez.
        tabelas_saltadas: dict[int, str] = {}
        #: o `comp/<id>.json` da última publicação, lido uma vez por prova. É o que se
        #: reutiliza quando se salta a tabela, e é também o que diz se os resultados mudaram.
        publicado_antes: dict[int, dict | None] = {}

        def _anterior(id_prova: int) -> dict | None:
            if id_prova not in publicado_antes:
                try:
                    publicado_antes[id_prova] = json.loads(
                        (destino / "comp" / f"{id_prova}.json").read_text())
                except (OSError, json.JSONDecodeError):
                    publicado_antes[id_prova] = None
            return publicado_antes[id_prova]

        def _quer_tabela(prova, cal) -> bool:
            antes = _anterior(prova.id)
            if sem_tabelas and antes is not None:
                pedir, porque = False, "esta leitura não pede tabelas"
            else:
                pedir, porque = pedir_tabela(
                    jogos_agora=[para_dicionario(j) for j in cal.jogos],
                    jogos_antes=antes.get("jogos") if antes is not None else None,
                    hoje=_agora().date(),
                    lida_depois_do_ultimo_jogo=(antes or {}).get(TABELA_DEPOIS_DO_ULTIMO)
                    == _agora().date().isoformat())
            if not pedir:
                tabelas_saltadas[prova.id] = porque
                print(f"      tabela saltada: {porque}", file=sys.stderr)
            return pedir
        equipas_por_escalao: dict[tuple[str, str], set[int]] = {}
        agenda: list[dict] = []
        #: id do jogo → a sua entrada na agenda, para a ficha poder marcá-lo a decorrer
        agenda_por_id: dict[int, dict] = {}
        logos: dict[str, str] = {}
        emblema_da_equipa: dict[str, str] = {}

        for prova, cal, tabela in _tudo(fonte, id_temp, com_classificacao=True,
                                        quer_tabela=_quer_tabela,
                                        categorias=getattr(args, "categorias", None),
                                        provas=provas_conhecidas,
                                        do_disco=_do_disco if calendarios is not None else None,
                                        corrigir=lambda cal: _sem_resultado_de_outro_dia(
                                            cal, destino, hoje)):
            # emblemas: guardamos o id da fonte e reescrevemos o campo para a nossa origem,
            # o que também resolve a inconsistência de URLs absolutos vs relativos
            for eq in cal.equipas:
                if (idl := id_do_logo(eq.logo)):
                    chave = chave_do_emblema(idl, args.tenant)
                    logos.setdefault(chave, f"https://{args.tenant}.assyssoftware.es/intranet/logos/{idl}.png")
                    emblema_da_equipa[eq.nome] = caminho_publico(chave)

            provas.append({**para_dicionario(prova), **identificar(prova.categoria, prova.nome)})
            # **Saltar a tabela não é publicar uma tabela vazia.** Reutiliza-se a da última
            # publicação; um `[]` aqui fazia o `vale_calcular` concluir que a fonte não
            # publica tabela nenhuma e punha a nossa calculada no lugar dela — uma tabela
            # diferente por causa de uma poupança de pedidos, que é inaceitável.
            if tabela is not None:
                classif = para_dicionario(tabela)["grupos"]
            else:
                classif = ((_anterior(prova.id) or {}).get("classificacao") or []
                           if prova.id in tabelas_saltadas else [])
            conteudo = _com_tabela_calculada(
                {"competicao": para_dicionario(prova), **para_dicionario(cal),
                 "classificacao": classif},
                prova.nome, cal.jogos)
            # a marca de "a tabela já se leu depois do último jogo de hoje" (ver
            # `TABELA_DEPOIS_DO_ULTIMO`) só sobrevive enquanto a tabela for a mesma
            if tabela is None and (marca := (_anterior(prova.id) or {}).get(TABELA_DEPOIS_DO_ULTIMO)):
                conteudo[TABELA_DEPOIS_DO_ULTIMO] = marca
            # aponta os emblemas para a nossa origem; resolve de caminho a inconsistência
            # entre os URLs absolutos do calendário e os relativos da classificação
            for eq in conteudo["equipas"]:
                idl = id_do_logo(eq.get("logo"))
                eq["logo"] = caminho_publico(chave_do_emblema(idl, args.tenant)) if idl else None
            (destino / "comp" / f"{prova.id}.json").write_text(
                json.dumps(conteudo, ensure_ascii=False, indent=1))
            total += len(cal.jogos)

            # Decisão do dono do projecto (30/09/2026): publicar nomes em todos os escalões,
            # por a fonte já os expor publicamente. O filtro fica disponível em --anonimizar-formacao
            # para poder ser reactivado sem alterar código — por exemplo se a federação o pedir.
            # a equipa pode aparecer na lista de equipas da prova ou só nos jogos
            for nome_eq in {e.nome for e in cal.equipas} | {j.casa for j in cal.jogos} | {j.fora for j in cal.jogos}:
                if nome_eq and nome_eq not in ("-", "--"):
                    equipas_por_escalao.setdefault((prova.categoria, nome_eq), set()).add(prova.id)

            # Agenda transversal: o ecrã "próximos jogos" tem de cruzar as 37 competições,
            # e fazê-lo no browser seriam 37 pedidos. Campos ao mínimo de propósito.
            for j in cal.jogos:
                if not j.data or not j.equipas_definidas:
                    continue
                agenda.append({
                    "id": j.id, "data": j.data.isoformat(),
                    "hora": j.hora.strftime("%H:%M") if j.hora else None,
                    "casa": j.casa, "fora": j.fora,
                    "gc": j.golos_casa, "gf": j.golos_fora,
                    "recinto": j.recinto, "comp": prova.id,
                    "prova": prova.nome, "cat": prova.categoria,
                    # Desde 04/11/2026, para as listas de jogos dizerem a jornada (S6). Zero
                    # pedidos: vem no calendário que já se leu. Medido nesse dia: +21 KB nos
                    # 296 KB da agenda, e +1,2 KB comprimida (15,8 para 17,0 KB).
                    "jornada": j.jornada or None,
                    **{k: v for k, v in identificar(prova.categoria, prova.nome).items()
                       if k in ("grupo_id", "grupo_nome", "serie")},
                })
                if j.id is not None:
                    agenda_por_id[j.id] = agenda[-1]

            publica_nomes = not args.anonimizar_formacao or escalao_permite_individual(prova.categoria)
            if not publica_nomes:
                restritas += 1
            fichas_da_prova: list[dict] = []
            for jogo in cal.jogos:
                # Os jogos por disputar ficam de fora, e **medi-o antes de desistir**: das
                # seis fichas de jogos "sem começar" que fui ver a 04/10, todas tinham zero
                # jogadores. A fonte só preenche a convocatória quando a mesa a lança, que
                # é à hora do jogo. Ir buscar 16 fichas por corrida para publicar ficheiros
                # vazios era desperdício contra o servidor de uma federação.
                #
                # Quem apanha a convocatória é a ronda ao vivo, que começa a seguir cada
                # jogo `--antes` minutos antes da hora marcada.
                if jogo.id is None or not jogo.disputado:
                    continue
                alvo = destino / "match" / f"{jogo.id}.json"
                # Um campo novo que venha da **página** — e não do que já temos aqui — obriga
                # a revisitar a ficha uma vez. A chave ausente é o sinal; depois de revisitada
                # fica lá, mesmo que a null (a formação nunca tem boletim), e não se repete.
                # Uma revisita por jogo, e só nas provas com Mérito — medido a 10/10/2026:
                # 27 jogos disputados nos oito Encontros Distritais, logo 27 pedidos uma vez
                # só. Pedir o campo em todas as provas custaria 260, para nada: o Artigo 92.º
                # não se aplica aos outros escalões.
                #
                # E um boletim que faltava pode ter chegado entretanto — ver `_boletim_por_chegar`.
                reler_merito = (args.rever_merito and vale_merito(prova.nome)
                                and _merito_por_rever(alvo, hoje) and not so_reler)
                falta_campo_novo = _sem_chave(alvo, "boletim") or (
                    vale_merito(prova.nome) and (_sem_chave(alvo, "merito")
                                                 or _j_por_explicar(alvo))) or (
                    args.rever_boletins and _boletim_por_chegar(alvo, hoje)) or reler_merito or (
                    vale_merito(prova.nome) and _em_pista_por_preencher(alvo, hoje)) or (
                    _pedido_a_reler(args.reler, jogo.id, vale_merito(prova.nome)))
                # `so_reler`: a leitura depois do jogo (A6, ver `leituras.py`) pede só as fichas
                # que lhe pediram, e as outras ficam como estão
                if so_reler:
                    pedir_ficha = _pedido_a_reler(args.reler, jogo.id, vale_merito(prova.nome))
                else:
                    pedir_ficha = falta_campo_novo or _resultado_conhecido(alvo) != (
                        jogo.golos_casa, jogo.golos_fora, "Jogo Terminado")
                if not pedir_ficha:
                    if not alvo.exists():
                        continue
                    saltadas += 1
                    # O contexto (escalão, jornada, série) é derivado do que já temos aqui,
                    # não da página da fonte. Quando o esquema ganha campos novos, actualiza-se
                    # no sítio — uma mudança de esquema não justifica voltar a buscar 188 páginas.
                    existente = json.loads(alvo.read_text())
                    contexto = {"competicao_id": prova.id, "categoria": prova.categoria,
                                "jornada": jogo.jornada, **identificar(prova.categoria, prova.nome)}
                    if any(existente.get(k) != v for k, v in contexto.items()):
                        existente.update(contexto)
                        alvo.write_text(json.dumps(existente, ensure_ascii=False, indent=1))
                    fichas_da_prova.append(existente)
                    continue
                dados, mudou_merito = _ficha_completa(
                    fonte.jogo(jogo.id).html, jogo.id, prova_nome=prova.nome, casa=jogo.casa,
                    fora=jogo.fora, alvo=alvo, reler_merito=reler_merito, hoje=hoje)
                if reler_merito:
                    merito_relido += 1
                    merito_mudou += mudou_merito
                # contexto para as migalhas no detalhe de jogo (W7.3): a ficha da fonte
                # não sabe em que jornada nem em que série o jogo está
                dados["competicao_id"] = prova.id
                dados["categoria"] = prova.categoria
                dados["jornada"] = jogo.jornada
                dados.update(identificar(prova.categoria, prova.nome))
                if not publica_nomes:
                    dados = anonimizar_ficha(dados)
                _marcar_em_curso(agenda_por_id.get(jogo.id), dados)
                alvo.write_text(json.dumps(dados, ensure_ascii=False, indent=1))
                fichas_da_prova.append(dados)
                buscadas += 1

            quadro = agregar(fichas_da_prova, prova.id)
            (destino / "scorers" / f"{prova.id}.json").write_text(
                json.dumps(para_dicionario(quadro), ensure_ascii=False, indent=1))

            if vale_merito(prova.nome):
                _escrever_merito(destino, prova.id, prova.nome, fichas_da_prova, agenda_por_id)

    (destino / "competitions.json").write_text(json.dumps(
        {"temporada": id_temp, "competicoes": provas}, ensure_ascii=False, indent=1))

    # Índice equipa+escalão → competições. É o que permite seguir "Paço de Arcos sub-15"
    # e ver tudo o que essa equipa joga, sem o cliente abrir as 37 competições.
    novos_emb, emb_existentes = garantir(
        logos, pathlib.Path(args.emblemas or (destino / ".." / ".." / ".." / "emblemas")).resolve(),
        lambda url: _buscar_emblema(url, intervalo))
    # **Os emblemas também são idas à fonte, e não contavam.** São pedidos fora da `Fonte`, por
    # isso o `__exit__` dela nunca os via, e a consola não os mostrava. Na APL não se notava — um
    # emblema novo de vez em quando —; a primeira leitura das ligas nacionais, a 17/11/2026,
    # pediu ~90 ao servidor partilhado e a consola deu só as 188 páginas. Conta-se cada
    # tentativa, porque um emblema que falhou também foi pedido.
    if (emb_pedidos := len(logos) - emb_existentes):
        # com outro nome: o `registar` deste ficheiro é o do diário das contagens (`rondas.py`)
        from . import registo
        registo.registar({"emblema": emb_pedidos}, len(logos) - emb_existentes - novos_emb,
                         tenant=args.tenant)

    # mapa nome→emblema: a agenda e a classificação precisam do emblema sem carregar
    # o ficheiro de cada competição
    (destino / "emblemas.json").write_text(
        json.dumps(corrigir_emblemas(emblema_da_equipa, args.tenant), ensure_ascii=False, indent=1))

    agenda.sort(key=lambda j: (j["data"], j["hora"] or "99:99"))
    # Um jogo por disputar só é clicável na app se houver ficha para mostrar. A app não
    # pode adivinhar — tentar e apanhar um 404 dava um ecrã de erro a quem só queria ver
    # os convocados.
    com_ficha = {int(f.stem) for f in (destino / "match").glob("*.json")}
    for j in agenda:
        if j["gc"] is None and j["id"] in com_ficha:
            j["tem_ficha"] = True
    (destino / "agenda.json").write_text(json.dumps({"jogos": agenda}, ensure_ascii=False))

    # #11 — o que se sabe de cada jogo por disputar, a partir do que acabou de se escrever.
    # Zero pedidos: lê a agenda e o `match/` do disco. Ver `prejogo.py`.
    pre_escritos, pre_apagados = prejogo.escrever(destino)

    # B4.11 — um feed de calendário por equipa+escalão, com os jogos que a agenda já tem.
    # Subscreve-se uma vez e corrige-se sozinho quando a federação adia um jogo.
    pasta_ics = destino / "team"
    pasta_ics.mkdir(exist_ok=True)
    escritos = set()
    # **o "de hoje em diante" do calendário é o relógio da ronda**, e não o do sistema. Até
    # 17/12/2026 o `feed` lia a data sozinho, e o resto da ronda o `_agora()`: medido com o
    # relógio adiantado, o `test_os_calendarios_das_equipas_tem_uid_proprio` passava a falhar a
    # 23/05/2027, o dia a seguir ao último jogo das amostras da FPP — os ficheiros saíam vazios.
    hoje_ics = _agora().date().isoformat()
    for (cat, eq) in equipas_por_escalao:
        seus = [j for j in agenda if j["cat"] == cat and eq in (j["casa"], j["fora"])]
        if not seus:
            continue
        nome = nome_ficheiro(eq, cat)
        escritos.add(nome)
        alvo = pasta_ics / nome
        novo = feed(eq, cat, seus, hoje=hoje_ics, tenant=args.tenant)
        # só escreve quando muda: o ficheiro é determinista de propósito, e reescrevê-lo
        # igual faria o git ver alterações e a app republicar a cada corrida do cron
        if not alvo.exists() or alvo.read_text(encoding="utf-8") != novo:
            alvo.write_text(novo, encoding="utf-8")
    for velho in pasta_ics.glob("*.ics"):       # equipas que desapareceram da época
        if velho.name not in escritos:
            velho.unlink()

    # as moradas vão para a app porque os links de "adicionar ao calendário" são montados
    # no browser; sem isto levavam o nome do recinto, que não geocodifica
    (destino / "recintos.json").write_text(
        json.dumps({"recintos": conhecidas()}, ensure_ascii=False, indent=1))

    (destino / "teams.json").write_text(json.dumps(
        {"equipas": [{"equipa": eq, "categoria": cat, "competicoes": sorted(ids)}
                     for (cat, eq), ids in sorted(equipas_por_escalao.items())]},
        ensure_ascii=False, indent=1))
    meta_anterior = {}
    if (destino / "meta.json").exists():
        try:
            meta_anterior = json.loads((destino / "meta.json").read_text())
        except json.JSONDecodeError:
            meta_anterior = {}
    (destino / "meta.json").write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tenant": args.tenant,
        "temporada_id": id_temp,
        "competicoes": len(provas),
        "jogos": total,
        "fichas_publicadas": len(list((destino / "match").glob("*.json"))),
        "fonte": f"https://{args.tenant}.assyssoftware.es/intranet/web/",
        "feeds_ics": len(escritos),
        # O custo desta ronda para a fonte, medido e não estimado. Vai no `meta.json` porque
        # é o ficheiro que o observador já lê de minuto a minuto, logo a consola fica com o
        # número de graça. **Fora das `contagens`** de propósito: aquelas só crescem ao longo
        # da época e a guarda do B9.6 trata uma queda como suspeita — os pedidos sobem e
        # descem com o trabalho de cada ronda.
        # Quantas tabelas se saltaram e porquê — ver `provas_a_pedir.py`, para uma queda nos
        # pedidos se distinguir de uma avaria.
        "tabelas_saltadas": len(tabelas_saltadas),
        "tabelas_saltadas_porque": resumir(list(tabelas_saltadas.values())),
        # as tabelas da fonte a que falta uma equipa que já jogou, para a consola o dizer no
        # próprio dia — ver `tabelas_incompletas.py` e o caso do SC TOMAR de 01/12 a 08/12/2026
        "tabelas_incompletas": tabelas_incompletas.no_disco(destino),
        # quantos calendários vieram do disco em vez da fonte — ver `leituras.py`; sem isto, a
        # queda de 65 para 1 pedido à noite não se distinguia de uma ronda que não leu nada
        "calendarios_do_disco": len(do_disco),
        **({"leitura": args.porque} if getattr(args, "porque", None) else {}),
        "pedidos_fonte": fonte.pedidos,
        "pedidos_falhados": fonte.falhados,
        "pedidos_por_tipo": dict(sorted(fonte.por_tipo.items())),
        "pedidos_dia": acumular_pedidos(meta_anterior, fonte, _agora().date().isoformat()),
        # quantas fichas se releram e em quantas o Mérito mudou — ver `_merito_por_rever`;
        # o `meta.json` vai para o git a cada ronda, por isso o histórico conta-se depois
        "merito_relido": merito_relido,
        "merito_mudou": merito_mudou,
        # os jogos cuja grelha tem letras que não são o `X` — a pergunta do dono a 29/10/2026,
        # contada sobre todas as fichas em disco e não só as desta ronda
        "merito_marcas_fora_do_x": sorted(
            d["id"] for d in (json.loads(f.read_text()) for f in (destino / "match").glob("*.json"))
            if any(m.get("marcas_fora_do_x") for m in d.get("merito") or [])),
    }, ensure_ascii=False, indent=1))

    # B9.2 + B9.6 — a guarda contra uma perda silenciosa. Corre **depois** de escrever:
    # as contagens saem dos ficheiros, e no CI o runner é descartável, por isso dados
    # suspeitos ficam lá sem nunca serem comitados nem publicados.
    diario = (pathlib.Path(args.rondas).resolve() if args.rondas
              else diario_de(destino, args.tenant))
    agora_cont = contar(destino)
    antes = ultima(diario)
    suspeitas = quedas(antes, agora_cont, args.tolerancia) if antes else []

    if suspeitas and not args.sem_guarda:
        print("\n*** RONDA SUSPEITA — nada foi registado ***", file=sys.stderr)
        for s in suspeitas:
            print(f"    {s}", file=sys.stderr)
        print("\nAs contagens desta fonte só crescem ao longo da época. Uma queda é quase",
              file=sys.stderr)
        print("sempre um parser a devolver menos sem se queixar — foi o que aconteceu em",
              file=sys.stderr)
        print("Setembro, 256 linhas a menos durante 11 dias. Verificar antes de publicar.",
              file=sys.stderr)
        print("Se a queda for real, repetir com --sem-guarda.", file=sys.stderr)
        return 2

    if registar(diario, agora_cont, args.tenant):
        print(f"ronda registada em {diario.name}", file=sys.stderr)

    nota = f"{restritas} sem dados individuais" if args.anonimizar_formacao else "nomes em todos os escalões"
    print(f"\nemblemas: {novos_emb} convertidos, {emb_existentes} já existentes")
    print(f"feeds de calendário: {len(escritos)}")
    print(f"antes do jogo: {pre_escritos} escritos, {pre_apagados} apagados")
    print(f"{len(provas)} competições ({nota}), {total} jogos"
          f"\nfichas: {buscadas} buscadas, {saltadas} já actuais → {destino}")
    return 0


def comando_fichas(args) -> int:
    """**A ficha depois do jogo, à espera do boletim** (17/12/2026, A6 em `docs/03-backlog.md`).

    O boletim, de onde saem o Mérito, a grelha dos períodos e os árbitros, chega uns minutos depois
    do apito, e a última ficha do ciclo ao vivo vem quase sempre sem ele. Até esta data ia buscá-lo
    uma ronda completa 40 min depois do fim de cada bloco: ~60 a 77 pedidos para ler uma ficha. Isto
    lê **só as fichas pedidas** (`--ids`), uma por jogo, e reescreve só o que elas tocam — a ficha, o
    Mérito e os marcadores da prova, e a agenda. É o contentor que decide quando
    (`leituras.fichas_devidas`): de 10 em 10 min, quatro vezes no máximo.

    **Porque não um `publicar` com o `--reler`**, que faria o mesmo com o código que já existe:
    medido a 17/12/2026 na árvore publicada, um `publicar` a partir do disco gasta 1,5 a 4,5 s de CPU
    no portátil, e o contentor do ao vivo tem 1/16 de vCPU — seriam dezenas de segundos de ciclo
    parado por cada ficha, num sábado com vinte jogos a acabar.
    """
    destino = pathlib.Path(args.destino)
    ids = sorted(_ids(args.ids) or ())
    agenda_f = destino / "agenda.json"
    agenda = json.loads(agenda_f.read_text())["jogos"]
    por_id = {j.get("id"): j for j in agenda}
    hoje = _agora().date()
    tocadas: dict[int, str] = {}
    lidas = 0
    with Fonte(args.tenant, intervalo=getattr(args, "intervalo", 1.0)) as fonte:
        for i in ids:
            j = por_id.get(i)
            if j is None or not j.get("comp"):
                print(f"  ficha {i}: não está na agenda — fica para a ronda da noite", file=sys.stderr)
                continue
            alvo = destino / "match" / f"{i}.json"
            antigo = json.loads(alvo.read_text()) if alvo.exists() else {}
            try:
                nome = json.loads((destino / "comp" / f"{j['comp']}.json").read_text())["competicao"]["nome"]
            except (OSError, json.JSONDecodeError, KeyError, TypeError):
                nome = j.get("prova") or ""
            dados, _ = _ficha_completa(fonte.jogo(i).html, i, prova_nome=nome, casa=j.get("casa"),
                                       fora=j.get("fora"), alvo=alvo, reler_merito=False, hoje=hoje)
            dados.update(_contexto_da_ficha(j, antigo, destino))
            if antigo.get("merito_revisto"):
                dados["merito_revisto"] = antigo["merito_revisto"]
            _marcar_em_curso(j, dados)
            alvo.write_text(json.dumps(dados, ensure_ascii=False, indent=1))
            tocadas[j["comp"]] = nome
            lidas += 1
            print(f"  ficha {i}: boletim {'sim' if dados.get('boletim') else 'ainda não'}"
                  + (f", Mérito {'sim' if dados.get('merito') else 'não'}" if vale_merito(nome) else ""),
                  file=sys.stderr)

    for comp, nome in tocadas.items():
        try:
            jogos = json.loads((destino / "comp" / f"{comp}.json").read_text()).get("jogos") or []
        except (OSError, json.JSONDecodeError):
            continue
        _marcadores_do_disco(destino, comp, jogos)
        if vale_merito(nome):
            fichas = []
            for x in jogos:
                if x.get("id") is None or x.get("golos_casa") is None:
                    continue
                try:
                    fichas.append(json.loads((destino / "match" / f"{x['id']}.json").read_text()))
                except (OSError, json.JSONDecodeError):
                    continue
            _escrever_merito(destino, comp, nome, fichas, por_id)

    if lidas:
        agenda_f.write_text(json.dumps({"jogos": agenda}, ensure_ascii=False))
        meta_f = destino / "meta.json"
        meta = json.loads(meta_f.read_text())
        meta["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        meta["pedidos_fonte"] = fonte.pedidos
        meta["pedidos_falhados"] = fonte.falhados
        meta["pedidos_por_tipo"] = dict(sorted(fonte.por_tipo.items()))
        meta["pedidos_dia"] = acumular_pedidos(meta, fonte, hoje.isoformat())
        meta_f.write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(f"{lidas} fichas depois do jogo lidas", file=sys.stderr)
    return 0


def comando_fechar(args) -> int:
    """**O fecho das provas, sem a volta** (20/12/2026, passo 2b.3 da Decisão 9). Quando as voltas
    correm no objecto do Worker, é ele que diz que jogos acabaram, e o contentor arranca só para isto:
    a tabela da fonte se foi o último jogo da prova hoje, a nossa tabela e os marcadores
    (`_fechar_provas`, o mesmo código do `comando_aovivo`).

    Custo: **um pedido por prova no máximo**, e só depois do último jogo dela hoje e onde a fonte
    publica tabela — o mesmo que o ciclo ao vivo já fazia. A época lê-se do disco.
    """
    destino = pathlib.Path(args.destino)
    agenda = json.loads((destino / "agenda.json").read_text())["jogos"]
    comps = sorted(_ids(args.provas) or ())
    if not comps:
        return 0
    with Fonte(args.tenant, intervalo=getattr(args, "intervalo", 1.0)) as fonte:
        id_temp = args.id_temp or _temporada_em_disco(destino) or _temporada_corrente(fonte)
        _fechar_provas(destino, comps, agenda, _agora().date().isoformat(), fonte, id_temp)
    return 0


def comando_prejogo(args) -> int:
    """Só o `prejogo/`, a partir do que está em disco — **sem abrir a fonte**.

    Existe para o botão do site de testes com "só publicar o código" e para a publicação de um
    `push` no `main`: nenhum dos dois corre o `publicar`, e os dois levam ao ar dados que não
    foram escritos por este código. Sem isto, o site de testes mostrava a página do jogo sem a
    secção nova até alguém ler a APL, e a primeira publicação depois de uma entrega mostrava-a
    com os jogos da semana anterior.
    """
    escritos, apagados = prejogo.escrever(pathlib.Path(args.destino))
    print(f"antes do jogo: {escritos} escritos, {apagados} apagados — 0 pedidos à fonte")
    return 0


def main(argv=None) -> int:
    # num parser-pai partilhado, para que --tenant funcione antes OU depois do subcomando
    comum = argparse.ArgumentParser(add_help=False)
    comum.add_argument("--tenant", default="aplisboa")
    comum.add_argument("--id-temp", type=int, default=None, help="default: época corrente")

    p = argparse.ArgumentParser(prog="hoquei", parents=[comum])
    sub = p.add_subparsers(dest="comando", required=True)

    j = sub.add_parser("jogos", parents=[comum], help="jogos num intervalo de datas")
    j.add_argument("--de", required=True)
    j.add_argument("--ate", required=True)
    j.set_defaults(func=comando_jogos)

    g = sub.add_parser("jogo", parents=[comum], help="ficha completa de um jogo")
    g.add_argument("--id", type=int, required=True)
    g.add_argument("--destino", default=None, help="escrever JSON em vez de imprimir")
    g.set_defaults(func=comando_jogo)

    b = sub.add_parser("publicar", parents=[comum], help="gerar a árvore /v1 que a PWA consome")
    b.add_argument("--destino", required=True)
    b.add_argument("--emblemas", default=None,
                   help="pasta dos emblemas (default: <destino>/../../../emblemas)")
    b.add_argument("--rondas", default=None,
                   help="diário das contagens (default: data-samples/rondas/<tenant>.jsonl)")
    b.add_argument("--tolerancia", type=float, default=TOLERANCIA,
                   help=f"queda relativa aceitável numa contagem (default {TOLERANCIA})")
    b.add_argument("--sem-guarda", action="store_true",
                   help="publicar mesmo com contagens a cair — usar quando a queda é real")
    b.add_argument("--rever-boletins", action="store_true",
                   help="voltar a pedir os jogos terminados que guardámos sem boletim, até "
                        f"{DIAS_DO_BOLETIM} dias depois do jogo — uma vez por dia, na ronda das 00:30")
    b.add_argument("--rever-merito", action="store_true",
                   help=f"reler as fichas com Mérito de {DIAS_ENTRE_RELEITURAS} em "
                        f"{DIAS_ENTRE_RELEITURAS} dias, até {DIAS_DE_VIGIA} dias depois do "
                        "jogo, para apanhar uma correcção da APL — na ronda das 00:30")
    b.add_argument("--reler", default=None, metavar="merito|ID,ID",
                   help="voltar a pedir estas fichas mesmo sem mudanças: `merito` para as das provas "
                        "com Mérito, ou ids separados por vírgulas — só no site de testes")
    b.add_argument("--calendarios", default=None, metavar="IDS|nenhum",
                   help="ler só os calendários destas provas; os outros vêm do disco (ver leituras.py)")
    b.add_argument("--competicoes-do-disco", action="store_true",
                   help="usar a lista de provas e a época do competitions.json em vez de as pedir")
    b.add_argument("--tabelas", choices=["regra", "nenhuma"], default="regra",
                   help="'nenhuma': não pedir classificações nesta ronda")
    b.add_argument("--fichas", choices=["todas", "so-reler"], default="todas",
                   help="'so-reler': pedir só as fichas do --reler")
    b.add_argument("--porque", default=None, help="a razão desta leitura, para o meta.json")
    b.add_argument("--intervalo", type=float, default=1.0, metavar="SEGUNDOS",
                   help="espera entre pedidos; 2 na FPP, que partilha o servidor com a APL, e 2 "
                        "na APL quando o ciclo ao vivo está a pedir ao mesmo servidor, para os dois "
                        "juntos não passarem de um pedido por segundo")
    b.add_argument("--categorias", action="append", default=None, metavar="CATEGORIA",
                   help="só as provas desta categoria da fonte (repetível); sem ele, todas")
    b.add_argument("--anonimizar-formacao", action="store_true",
                   help="omitir nomes de atletas, árbitros e equipa técnica abaixo de sub-17")
    b.set_defaults(func=comando_publicar)

    v = sub.add_parser("aovivo", parents=[comum],
                       help="actualizar só os jogos a decorrer, sem percorrer tudo")
    v.add_argument("--destino", required=True)
    v.add_argument("--antes", type=float, default=25.0, metavar="MIN",
                   help="começar a seguir um jogo N minutos antes da hora marcada, para "
                        "apanhar a convocatória quando a mesa a lança (default 25)")
    v.add_argument("--janela", type=float, default=3.0,
                   help="há quantas horas um jogo pode ter começado e ainda contar (default 3)")
    v.add_argument("--todos", action="store_true",
                   help="rever também os que já têm resultado (apanha correcções)")
    v.add_argument("--ronda", type=int, default=1, metavar="N",
                   help="número da ronda dentro do ciclo; decide quando se faz a recolha "
                        "dos jogos em atraso (default 1)")
    v.add_argument("--cada-atraso", type=int, default=10, metavar="N",
                   help="de quantas em quantas rondas se vai buscar os jogos de hoje que "
                        "ficaram sem resultado (default 10, ou 5 min a 30 s por ronda)")
    v.add_argument("--registo-intervalos", default=None, metavar="FICHEIRO",
                   help="escrever aqui a hora a que cada jogo entra e sai do intervalo — ver "
                        "`hoquei.intervalos`; sem isto não se regista nada")
    v.add_argument("--so-jogos", default=None, metavar="IDS",
                   help="seguir só estes jogos, ids separados por vírgulas (o piloto do site de "
                        "testes, 05/12/2026); sem isto, todos")
    v.add_argument("--intervalo", type=float, default=1.0, metavar="SEGUNDOS",
                   help="espera mínima entre pedidos (default 1). O piloto do site de testes usa "
                        "2, para caber ao lado do ciclo de produção: meio pedido por segundo de cada")
    v.add_argument("--atraso-max", type=float, default=8.0, metavar="H",
                   help="até quantas horas depois da hora marcada ainda se insiste num "
                        "jogo sem resultado (default 8)")
    v.set_defaults(func=comando_aovivo)

    fx = sub.add_parser("fichas", parents=[comum],
                        help="a ficha depois do jogo, à espera do boletim (ver leituras.py)")
    fx.add_argument("--destino", required=True)
    fx.add_argument("--ids", required=True, metavar="IDS")
    fx.add_argument("--intervalo", type=float, default=1.0, metavar="SEGUNDOS")
    fx.set_defaults(func=comando_fichas)

    fe = sub.add_parser("fechar", parents=[comum],
                        help="o fecho das provas dadas: tabelas e marcadores (ver comando_fechar)")
    fe.add_argument("--destino", required=True)
    fe.add_argument("--provas", required=True, metavar="IDS")
    fe.add_argument("--intervalo", type=float, default=1.0, metavar="SEGUNDOS")
    fe.set_defaults(func=comando_fechar)

    a = sub.add_parser("prejogo", parents=[comum],
                       help="escrever só o prejogo/ a partir do que está em disco, sem pedir nada à fonte")
    a.add_argument("--destino", required=True)
    a.set_defaults(func=comando_prejogo)

    d = sub.add_parser("despejar", parents=[comum], help="escrever todas as competições em JSON")
    d.add_argument("--destino", required=True)
    d.set_defaults(func=comando_despejar)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
