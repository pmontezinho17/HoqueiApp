"""A agenda da fonte contra a nossa: o que mudou nos próximos dias, num pedido.

É a peça que deixa o início de cada bloco de jogos perguntar "entrou, saiu ou mudou de hora algum
jogo?" por **1 pedido**, em vez de uma ronda a meio do dia. Pedido do dono a 16/12/2026 ("e se
colocássemos uma ronda ao meio-dia para tentar mitigar algum jogo da tarde?"), e medido antes de
decidir: nas 200 versões da agenda de 01/10 a 13/12 (1 264 jogos), depois da ronda da noite,
**1** jogo entrou no próprio dia, **2** saíram, e **0** mudaram de hora. Uma ronda ao meio-dia
custava 26 a 65 pedidos por dia de jogos para um caso em dez semanas; a agenda custa 1.

**Em dúvida, pede-se.** A 18/09/2026 esta página respondeu "No existen partidos próximos" com
jogos no dia seguinte (`docs/01`). Por isso `confiavel` recusa uma agenda vazia quando nós
esperamos jogos, e uma com linhas que não se perceberam — aí lêem-se os calendários, como antes.
E um jogo que **sumiu** não se apaga por a agenda o dizer: pede-se o calendário dessa prova.
"""
from __future__ import annotations

from datetime import date

from .parsers.agenda import JogoDaAgenda

_POR_DEFINIR = {"", "-", "--"}


def _hhmm(hora) -> str | None:
    if hora is None:
        return None
    return hora.strftime("%H:%M") if hasattr(hora, "strftime") else str(hora)[:5]


def _definido(casa: str | None, fora: str | None) -> bool:
    """Um jogo de equipas por definir não se segue, e a nossa agenda não o mostra (16/12/2026:
    os dois "jogos novos" do Challenge de Natal estavam no ficheiro da prova, com `-` por equipas)."""
    return (casa or "") not in _POR_DEFINIR and (fora or "") not in _POR_DEFINIR


def comparar(lidos: list[JogoDaAgenda], nossos: list[dict], hoje: date) -> dict:
    """`nossos` são os jogos da nossa `agenda.json`. A janela vai de `hoje` ao último dia que a
    agenda da fonte mostra — fora dela, a ausência de um jogo não quer dizer nada."""
    deles = {x.jogo.id: x for x in lidos
             if x.jogo.id is not None and _definido(x.jogo.casa, x.jogo.fora)}
    ate = max((x.jogo.data for x in deles.values() if x.jogo.data), default=hoje)
    nossos_na_janela = {j["id"]: j for j in nossos
                        if j.get("data") and hoje.isoformat() <= j["data"] <= ate.isoformat()
                        and _definido(j.get("casa"), j.get("fora"))}
    todos_nossos = {j["id"]: j for j in nossos}
    novos, mudaram, resultados, iguais = [], [], [], 0
    for i, x in deles.items():
        quando = (x.jogo.data.isoformat() if x.jogo.data else None, _hhmm(x.jogo.hora))
        meu = todos_nossos.get(i)
        if meu is None:
            novos.append({"id": i, "prova": x.prova, "data": quando[0], "hora": quando[1]})
        elif (meu.get("data"), _hhmm(meu.get("hora"))) != quando:
            mudaram.append({"id": i, "prova": x.prova, "antes": [meu.get("data"), _hhmm(meu.get("hora"))],
                            "depois": list(quando)})
        elif x.jogo.golos_casa is not None and (meu.get("gc"), meu.get("gf")) != (x.jogo.golos_casa, x.jogo.golos_fora):
            # **Um resultado que a fonte tem e nós não** (17/12/2026). A agenda da fonte traz o
            # resultado dos jogos de hoje; um jogo que o ciclo ao vivo perdeu — uma corrida que
            # caiu, uma mesa que fechou a ficha tarde — aparece aqui, e a prova dele lê-se.
            resultados.append({"id": i, "prova": x.prova, "data": quando[0],
                               "nosso": [meu.get("gc"), meu.get("gf")],
                               "deles": [x.jogo.golos_casa, x.jogo.golos_fora]})
        else:
            iguais += 1
    sumiram = [{"id": i, "prova": j.get("prova"), "data": j.get("data"), "hora": _hhmm(j.get("hora"))}
               for i, j in nossos_na_janela.items() if i not in deles]
    provas = sorted({d["prova"] for d in novos + mudaram + sumiram + resultados if d.get("prova")})
    return {"janela": [hoje.isoformat(), ate.isoformat()], "iguais": iguais,
            "novos": sorted(novos, key=lambda d: d["id"]), "mudaram": sorted(mudaram, key=lambda d: d["id"]),
            "sumiram": sorted(sumiram, key=lambda d: d["id"]),
            "resultados": sorted(resultados, key=lambda d: d["id"]), "provas_a_confirmar": provas}


def confiavel(vazia: bool, lidos: list[JogoDaAgenda], ignoradas: int, esperados: int) -> bool:
    """Se a agenda da fonte se pode usar em vez dos calendários. `esperados`: quantos jogos a nossa
    agenda tem na mesma janela."""
    if ignoradas:
        return False                    # a página mudou de forma: não se adivinha
    if esperados and (vazia or not lidos):
        return False                    # o 18/09/2026
    return True
