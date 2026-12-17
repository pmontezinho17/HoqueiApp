"""Parser da agenda da fonte (`?seccion=agenda`): os jogos de hoje e dos próximos dias, de todas
as provas, numa só página.

**Um pedido em vez de ~65.** Medido a 16/12/2026 às 23:45: a página trouxe 50 jogos de 16 a 22/12,
de 17 provas, com data, hora, equipas, recinto e — nos de hoje — o resultado. A ronda da noite lia
os 65 calendários para saber o mesmo. Ver `docs/01-fonte-de-dados.md`, "5. Agenda".

Os blocos são os mesmos `div.boxJornada` do calendário, com duas diferenças que o parser do
calendário não aguentaria: o cabeçalho de cada bloco é o **nome da prova** (no calendário é a
jornada), e as colunas mudam de prova para prova — 10 com "Jor.", 11 com "Gr." e "Jor.", medido na
mesma página. Por isso as colunas lêem-se pelo nome do cabeçalho da tabela, e não pela posição.
"""
from __future__ import annotations

from dataclasses import dataclass

from selectolax.parser import HTMLParser

from ..modelos import Jogo
from ..nomes import canonico
from .calendario import _ID_JOGO, _RESULTADO, _data, _hora

#: o nome que a fonte põe no cabeçalho → o nosso campo; as colunas sem nome são os logótipos
_COLUNAS = {"Jogo": "numero", "Gr.": "grupo", "Jor.": "jornada", "Data": "data", "Hora": "hora",
            "Visitado": "casa", "Visitante": "fora", "Res.": "resultado", "Recinto": "recinto"}
#: sem estas não é uma linha de jogo que se possa usar
_PRECISAS = {"data", "hora", "casa", "fora"}


@dataclass(frozen=True)
class JogoDaAgenda:
    #: o nome da prova tal como a fonte o escreve no bloco — o mesmo do campo `prova` da nossa
    #: agenda (17 em 17 a 16/12/2026); a página não traz o `id_comp`
    prova: str
    jogo: Jogo


def _mapa(cabecalho: list[str]) -> dict[int, str] | None:
    mapa = {i: _COLUNAS[nome] for i, nome in enumerate(cabecalho) if nome in _COLUNAS}
    return mapa if _PRECISAS <= set(mapa.values()) else None


def agenda(html: str) -> tuple[list[JogoDaAgenda], int]:
    """Devolve (jogos, linhas_ignoradas). Como no calendário, uma linha que não se percebe conta-se
    em vez de se deitar fora em silêncio: é assim que se dá pela fonte a mudar."""
    arvore = HTMLParser(html)
    encontrados: list[JogoDaAgenda] = []
    ignoradas = 0
    for bloco in arvore.css("div.boxJornada"):
        cabeca = bloco.css_first("div.boxHead")
        prova = cabeca.text(strip=True) if cabeca else ""
        linhas = bloco.css("table.jornada tr")
        if not linhas:
            continue
        mapa = _mapa([c.text(strip=True) for c in linhas[0].css("td")])
        for linha in linhas[1:]:
            celulas = [c.text(strip=True) for c in linha.css("td")]
            if mapa is None or len(celulas) <= max(mapa):
                ignoradas += 1
                continue
            campos = {campo: celulas[i] for i, campo in mapa.items()}
            m = _ID_JOGO.search(linha.attributes.get("onclick") or "")
            mr = _RESULTADO.match(campos.get("resultado", ""))
            encontrados.append(JogoDaAgenda(prova=prova, jogo=Jogo(
                id=int(m.group(1)) if m else None,
                numero=campos.get("numero") or None,
                grupo=campos.get("grupo") or None,
                jornada=campos.get("jornada", ""),
                data=_data(campos["data"]),
                hora=_hora(campos["hora"]),
                casa=canonico(campos["casa"]),
                fora=canonico(campos["fora"]),
                golos_casa=int(mr.group(1)) if mr else None,
                golos_fora=int(mr.group(2)) if mr else None,
                recinto=campos.get("recinto") or None,
            )))
    return encontrados, ignoradas


def vazia(html: str) -> bool:
    """A resposta de 18/09/2026: "No existen partidos próximos", com jogos no dia seguinte."""
    return "No existen partidos" in html
