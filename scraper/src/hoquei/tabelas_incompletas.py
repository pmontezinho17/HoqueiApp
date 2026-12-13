"""As tabelas da fonte a que falta uma equipa que já jogou.

## Porque é que isto existe

De 01/12 a 08/12/2026 a APL publicou as séries H e L da 2.ª fase de sub-17 com **três**
equipas em vez de quatro: o SC TOMAR e o CD BOLIQUEIME jogavam, tinham resultados no
calendário, e não estavam nem na tabela nem na lista de equipas da prova. Nós publicámos o
que a fonte publicava — a regra é essa, e continua a ser.

O que estava mal era ninguém dar por isso. A sugestão chegou pela caixa da app a 01/12 às
22:37, e o `test_reproduz_as_tabelas_publicadas` falhou **em todas as rondas** pelo menos
desde 07/12 (*"SERIE H AE FISICA D A: posicao fonte=3 nosso=4"*) — mas esse teste não trava
a ronda, e eu próprio o li como ruído de dados locais. Quem o resolveu foi um email ao dono a
08/12 e uma correcção da APL nessa tarde, e não nós.

Isto põe o caso no `meta.json`, que o observador já lê, para a consola o mostrar no próprio
dia. **Não substitui a tabela da fonte pela nossa**: uma equipa que a APL tire de propósito —
uma desistência — voltava a aparecer, e aí éramos nós a mentir.

## A regra

Uma equipa "já jogou" quando tem um jogo com os dois resultados e que não está a decorrer. Um
jogo a decorrer fica de fora porque a fonte pode ainda não ter a equipa na tabela no primeiro
jogo dela, e isso não é defeito nenhum. Uma prova sem tabela publicada também fica de fora: aí
a tabela é a nossa (`vale_calcular`), e não há nada da fonte a comparar. E numa prova com
séries contam só os jogos das séries — ver `em_falta`.
"""
from __future__ import annotations

import json
import pathlib


def _disputado(j: dict) -> bool:
    return (j.get("golos_casa") is not None and j.get("golos_fora") is not None
            and not j.get("ao_vivo"))


def em_falta(comp: dict) -> list[str]:
    """As equipas com jogos disputados que não estão em linha nenhuma da tabela da fonte."""
    grupos = comp.get("classificacao") or []
    na_tabela = {l.get("equipa") for g in grupos for l in g.get("linhas") or []}
    if not na_tabela:
        return []
    jogos = comp.get("jogos") or []
    # **Numa prova com séries, só contam os jogos das séries.** A primeira versão contava
    # todos e, medida a 09/12/2026 contra as 64 provas publicadas da APL, deu quatro avisos
    # falsos, todos nos Torneios de Abertura: equipas que entram directamente nos quartos de
    # final, inscritas pela APL com o nome do clube sem sufixo (AD OEIRAS, SL BENFICA,
    # SPORTING CP…), e que por isso não estão em tabela nenhuma — e não deviam estar. Os
    # jogos das eliminatórias são os que não têm `grupo`.
    if any(j.get("grupo") for j in jogos):
        jogos = [j for j in jogos if j.get("grupo")]
    jogaram = {nome for j in jogos if _disputado(j)
               for nome in (j.get("casa"), j.get("fora")) if nome}
    return sorted(jogaram - na_tabela)


def no_disco(destino: pathlib.Path) -> list[dict]:
    """`[{id, nome, faltam}]` para cada `comp/<id>.json` em disco, só os que têm falta.

    Lê os ficheiros e não a memória da ronda porque há dois escritores destes ficheiros — a
    ronda completa e o ciclo ao vivo, que volta a pedir a tabela quando um jogo fecha — e os
    dois têm de escrever no `meta.json` a mesma coisa. Medido a 09/12/2026: 64 ficheiros,
    poucos milissegundos.
    """
    saida = []
    for f in sorted((destino / "comp").glob("*.json"), key=lambda p: int(p.stem)
                    if p.stem.isdigit() else 0):
        try:
            comp = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if faltam := em_falta(comp):
            saida.append({"id": comp.get("competicao_id"),
                          "nome": (comp.get("competicao") or {}).get("nome"),
                          "faltam": faltam})
    return saida
