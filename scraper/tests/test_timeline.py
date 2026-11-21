"""A "Timeline" do `hp.fpp.pt`, sobre as páginas reais de 21/11/2026 — ver `timeline.py`."""
from __future__ import annotations

import json
import pathlib

import httpx
import pytest

from hoquei import direto
from hoquei.timeline import (eventos, ficha_com_eventos, parte_do_estado, pedido_da_timeline)

PAGINAS = pathlib.Path(__file__).resolve().parents[2] / "data-samples" / "paginas"
BRAGA = (PAGINAS / "fpp-hp-timeline-18747-ao-vivo.html").read_text(encoding="utf-8")
OLIVEIRENSE = (PAGINAS / "fpp-hp-timeline-18743-penalti-cartoes.html").read_text(encoding="utf-8")
MURCHES = (PAGINAS / "fpp-hp-timeline-18397-primeira-parte.html").read_text(encoding="utf-8")


def _golos(evs):
    return [(e.parte, e.relogio, e.equipa, e.jogador) for e in evs if e.tipo == "golo"]


def test_os_golos_batem_com_o_resultado_e_com_a_parte():
    """Braga – Barcelos às 16:27, na 2.ª parte: a "Jogos do Dia" dava 2–3 um minuto depois."""
    evs = eventos(BRAGA, "HC BRAGA SAD", "OC BARCELOS SAD", parte_actual=2)
    assert (evs[-1].golos_casa, evs[-1].golos_fora) == (2, 3)
    assert _golos(evs) == [
        (1, "17:42", "OC BARCELOS SAD", "Carlos Ramos"),
        (1, "11:35", "OC BARCELOS SAD", "Lucas Santos"),
        (1, "4:20", "OC BARCELOS SAD", "Lucas Santos"),
        (2, "24:28", "HC BRAGA SAD", "Pedro Mendes"),
        (2, "22:33", "HC BRAGA SAD", "Tomás Santos"),
    ]


def test_cada_parte_abre_com_o_seu_inicio_e_a_ordem_e_a_do_jogo():
    evs = eventos(BRAGA, "C", "F", parte_actual=2)
    inicios = [e for e in evs if e.tipo == "inicio_parte"]
    assert [e.parte for e in inicios] == [1, 2]
    assert [e.ordem for e in evs] == list(range(len(evs)))
    # o relógio desce dentro da parte
    primeira = [e for e in evs if e.parte == 1 and e.relogio]
    assert primeira[0].relogio == "21:36" and primeira[-1].relogio == "0:23"


def test_penaltis_cartoes_e_o_lado_de_cada_falta():
    """Oliveirense – Valongo às 16:31: as faltas máximas de cada lado são as da ficha ao
    intervalo, [4, 3], e mais uma de cada na 2.ª parte."""
    evs = eventos(OLIVEIRENSE, "OLIVEIRENSE", "VALONGO", parte_actual=2)
    assert ("golo", "penalti", "Pósito") in [(e.tipo, e.variante, e.jogador) for e in evs]
    cartoes = [(e.variante, e.equipa, e.jogador) for e in evs if e.tipo == "cartao"]
    assert ("amarelo", "VALONGO", "Horácio Ferreira") in cartoes
    assert ("azul", "OLIVEIRENSE", "Souto") in cartoes
    faltas_1p = {lado: max(e.numero for e in evs if e.tipo == "falta_equipa" and e.parte == 1
                           and e.equipa == lado) for lado in ("OLIVEIRENSE", "VALONGO")}
    assert faltas_1p == {"OLIVEIRENSE": 4, "VALONGO": 3}


def test_na_primeira_parte_nao_ha_titulo():
    evs = eventos(MURCHES, "GRF MURCHES", "CD PACO ARCOS", parte_actual=1)
    assert {e.parte for e in evs} == {1}
    assert (evs[-1].golos_casa, evs[-1].golos_fora) == (1, 1)
    assert ("penalti_falhado", "Afonso Sousa") in [(e.tipo, e.jogador) for e in evs]
    assert not [e for e in evs if e.tipo == "desconhecido"]


def test_nenhuma_amostra_tem_eventos_que_nao_se_saibam_ler():
    for html in (BRAGA, OLIVEIRENSE, MURCHES):
        assert not [e.texto for e in eventos(html, "C", "F", 2) if e.tipo == "desconhecido"]


def test_o_pedido_da_timeline_le_se_da_pagina_do_jogo():
    pagina = (PAGINAS / "fpp-hp-jogo-18747-ao-vivo.html").read_text(encoding="utf-8")
    pedido = pedido_da_timeline(pagina)
    assert pedido.startswith("epoca=136&jogoNumero=23&") and "token=" in pedido


def test_a_parte_sai_do_estado_da_jogos_do_dia():
    assert parte_do_estado("2ª P - 19:51") == 2
    assert parte_do_estado("1ª P - 5:42") == 1
    assert parte_do_estado("Intervalo") == 1
    assert parte_do_estado(None) == 1


JOGO = {"id": 18282, "data": "2026-11-21", "hora": "15:30", "casa": "HC BRAGA SAD",
        "fora": "OC BARCELOS SAD", "gc": 2, "gf": 3, "recinto": "PAV. DAS GOLADAS", "comp": 348,
        "prova": "CAMPEONATO NACIONAL PLACARD", "cat": "1.ª DIVISÃO", "ao_vivo": True}


def test_sem_ficha_monta_se_uma_com_os_eventos():
    evs = eventos(BRAGA, JOGO["casa"], JOGO["fora"], 2)
    f = ficha_com_eventos(None, JOGO, evs, "2ª P - 19:51")
    assert (f["golos_casa"], f["golos_fora"]) == (2, 3)
    assert f["situacao"] == "2ª P - 19:51" and f["estado"] is None
    assert f["equipas"] == [] and len(f["cronologia"]) == len(evs)
    assert f["hora"] == "15:30:00" and f["competicao_id"] == 348
    # as faltas de equipa, as mais altas de cada lado
    assert f["faltas"] == [3, 4]


def test_com_ficha_ficam_os_jogadores_e_sai_o_relogio_antigo():
    existente = {"id": 18282, "casa": "HC BRAGA SAD", "fora": "OC BARCELOS SAD", "estado": None,
                 "situacao": "Intervalo", "periodo": "Intervalo", "relogio": "0:00",
                 "equipas": [{"nome": "HC BRAGA SAD", "jogadores": [{"nome": "X"}]}],
                 "cronologia": [], "faltas": [3, 4]}
    f = ficha_com_eventos(existente, JOGO, eventos(BRAGA, "HC BRAGA SAD", "OC BARCELOS SAD", 2),
                          "2ª P - 19:51")
    assert f["equipas"] == existente["equipas"]
    assert (f["periodo"], f["relogio"], f["situacao"]) == (None, None, "2ª P - 19:51")
    assert any(e["tipo"] == "golo" for e in f["cronologia"])


def test_uma_ficha_terminada_nunca_se_reescreve():
    terminada = {"estado": "Jogo Terminado", "situacao": "Jogo Terminado", "cronologia": [1]}
    assert ficha_com_eventos(terminada, JOGO, [], "2ª P - 0:10") is None


# --- o ciclo, sem rede -------------------------------------------------------------------

PAGINA_DO_JOGO = (PAGINAS / "fpp-hp-jogo-18747-ao-vivo.html").read_text(encoding="utf-8")


@pytest.fixture
def rede(monkeypatch):
    """O `hp.fpp.pt` a fingir: conta os pedidos e serve as amostras."""
    pedidos: list[str] = []
    estado = {"chave_valida": True}

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido.url.path)
        if pedido.url.path.startswith("/jogo/"):
            estado["chave_valida"] = True
            return httpx.Response(200, text=PAGINA_DO_JOGO)
        if not estado["chave_valida"]:
            return httpx.Response(200, text="<p>sessão expirada</p>")
        return httpx.Response(200, text=BRAGA)

    cliente_real = httpx.Client
    monkeypatch.setattr(httpx, "Client",
                        lambda **kw: cliente_real(transport=httpx.MockTransport(responder), **kw))
    monkeypatch.setattr("time.sleep", lambda s: None)
    return pedidos, estado


def test_o_ciclo_le_a_pagina_uma_vez_e_depois_so_a_timeline(tmp_path, rede):
    pedidos, _ = rede
    vivos = [(dict(JOGO), {"id_hp": 18747, "estado": "2ª P - 19:51"})]
    chaves = tmp_path / "chaves.json"
    por_tipo: dict = {}
    assert direto.eventos_ao_vivo(tmp_path, vivos, chaves, por_tipo) == (1, 2)
    # o que vai para a consola, à parte das idas ao servidor da APL
    assert por_tipo == {"pagina_jogo": 1, "timeline": 1}
    ficha = json.loads((tmp_path / "match" / "18282.json").read_text())
    assert sum(e["tipo"] == "golo" for e in ficha["cronologia"]) == 5
    # a ronda seguinte já não lê a página do jogo; e a ficha não mudou, não se escreve
    pedidos.clear()
    assert direto.eventos_ao_vivo(tmp_path, vivos, chaves) == (0, 1)
    assert pedidos == ["/Views/ajax_jogo.php"]


def test_uma_chave_caducada_le_a_pagina_outra_vez(tmp_path, rede):
    pedidos, estado = rede
    vivos = [(dict(JOGO), {"id_hp": 18747, "estado": "2ª P - 19:51"})]
    chaves = tmp_path / "chaves.json"
    direto.eventos_ao_vivo(tmp_path, vivos, chaves)
    pedidos.clear()
    estado["chave_valida"] = False
    (tmp_path / "match" / "18282.json").unlink()
    assert direto.eventos_ao_vivo(tmp_path, vivos, chaves) == (1, 3)
    assert pedidos == ["/Views/ajax_jogo.php", "/jogo/18747", "/Views/ajax_jogo.php"]


def test_o_ciclo_nao_toca_numa_ficha_terminada(tmp_path, rede):
    (tmp_path / "match").mkdir()
    alvo = tmp_path / "match" / "18282.json"
    alvo.write_text(json.dumps({"id": 18282, "casa": "HC BRAGA SAD", "fora": "OC BARCELOS SAD",
                                "estado": "Jogo Terminado", "cronologia": []}))
    antes = alvo.read_text()
    vivos = [(dict(JOGO), {"id_hp": 18747, "estado": "2ª P - 0:10"})]
    assert direto.eventos_ao_vivo(tmp_path, vivos, None)[0] == 0
    assert alvo.read_text() == antes


def test_so_os_jogos_a_decorrer_vao_buscar_a_timeline():
    agenda = [dict(JOGO, gc=None, gf=None, ao_vivo=False),
              dict(JOGO, id=1, casa="AD VALONGO", fora="UD OLIVEIRENSE", gc=None, gf=None)]
    diretos = [
        {"id_hp": 18747, "competicao": "Campeonato Placard HP - Fase Regular",
         "casa": "HC Braga SAD/SPORMEX", "fora": "OC Barcelos SAD", "resultado": "2-3",
         "estado": "2ª P - 19:51"},
        {"id_hp": 9, "competicao": "Campeonato Placard HP - Fase Regular",
         "casa": "AD Valongo", "fora": "UD Oliveirense", "resultado": "1-0", "estado": "Final"},
    ]
    vivos: list = []
    direto.aplicar(agenda, diretos, "2026-11-21", vivos=vivos)
    assert [d["id_hp"] for _, d in vivos] == [18747]
