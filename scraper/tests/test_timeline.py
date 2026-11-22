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


# --- 21/11/2026: o resultado grande atrás da lista de eventos ------------------------------

def _golo(lado: int, relogio: str, quem: str) -> str:
    fim = " justify-content-end time-team2" if lado == 2 else " time-team1"
    return (f"<div class='time d-flex align-items-center{fim}'><div class='ms-3'>"
            f"<p><strong>Golo</strong></p><p>{relogio} {quem}</p></div></div>")


#: A 2.ª parte do AA Espinho – HA Cambra como a mesa a deixou: o golo dos 20:42 lançado duas
#: vezes, com dois marcadores. Do mais recente para o mais antigo, como a página escreve.
ESPINHO = ('<div id="atualizar"></div><h3>2ª Parte</h3>'
           + _golo(1, "01:05", "Rafael Duarte") + _golo(1, "07:20", "Bruno Moreno")
           + _golo(2, "20:42", "Tiago Oliveira") + _golo(2, "20:42", "Maia")
           + "<h3>1ª Parte</h3>" + _golo(2, "01:37", "Migas") + _golo(2, "02:03", "Migas"))


def test_o_mesmo_golo_lancado_duas_vezes_conta_uma():
    evs = eventos(ESPINHO, "AA ESPINHO", "HA CAMBRA", parte_actual=2)
    golos = [(e.relogio, e.jogador) for e in evs if e.tipo == "golo"]
    assert ("20:42", "Maia") not in golos and ("20:42", "Tiago Oliveira") in golos
    assert (evs[-1].golos_casa, evs[-1].golos_fora) == (2, 3)
    assert [e.ordem for e in evs] == list(range(len(evs)))


def test_dois_golos_no_mesmo_segundo_de_equipas_diferentes_contam_os_dois():
    html = '<div id="atualizar"></div>' + _golo(1, "10:00", "A") + _golo(2, "10:00", "B")
    evs = eventos(html, "C", "F", 1)
    assert (evs[-1].golos_casa, evs[-1].golos_fora) == (1, 1)


def test_o_placar_e_a_lista_de_eventos_dizem_o_mesmo():
    """A timeline à frente da "Jogos do Dia": fica o maior, também na agenda."""
    from hoquei.direto import _placar_com_timeline
    jogo = dict(JOGO, gc=2, gf=2)
    mudados: list = []
    _placar_com_timeline(jogo, eventos(BRAGA, JOGO["casa"], JOGO["fora"], 2), mudados)
    assert (jogo["gc"], jogo["gf"]) == (2, 3) and mudados == [jogo]
    # a "Jogos do Dia" à frente: fica a dela, e a agenda não muda
    jogo = dict(JOGO, gc=3, gf=3)
    mudados = []
    _placar_com_timeline(jogo, eventos(BRAGA, JOGO["casa"], JOGO["fora"], 2), mudados)
    assert (jogo["gc"], jogo["gf"]) == (3, 3) and mudados == []


def test_um_servidor_que_falha_duas_vezes_para_a_volta_e_o_placar_segue(tmp_path, monkeypatch):
    pedidos: list[str] = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(pedido.url.path)
        raise httpx.ReadTimeout("The read operation timed out")

    cliente_real = httpx.Client
    monkeypatch.setattr(httpx, "Client",
                        lambda **kw: cliente_real(transport=httpx.MockTransport(responder), **kw))
    monkeypatch.setattr("time.sleep", lambda s: None)
    (tmp_path / "match").mkdir()
    chaves = tmp_path / "chaves.json"
    chaves.write_text(json.dumps({str(n): "epoca=136&token=x" for n in range(1, 6)}))
    vivos = []
    for n in range(1, 6):
        j = dict(JOGO, id=n, gc=n, gf=0)
        (tmp_path / "match" / f"{n}.json").write_text(json.dumps(
            {"id": n, "casa": j["casa"], "fora": j["fora"], "estado": None, "golos_casa": 0,
             "golos_fora": 0, "situacao": "1ª P - 20:00", "cronologia": [{"tipo": "golo"}]}))
        vivos.append((j, {"id_hp": n, "estado": "2ª P - 5:00"}))
    escritas, n_pedidos = direto.eventos_ao_vivo(tmp_path, vivos, chaves)
    # dois pedidos sem resposta, e os outros três jogos não se pedem nesta volta
    assert n_pedidos == 2 and len(pedidos) == 2
    # mas as cinco fichas ficam com o resultado e o estado da "Jogos do Dia", e com os eventos
    assert escritas == 5
    f = json.loads((tmp_path / "match" / "5.json").read_text())
    assert (f["golos_casa"], f["situacao"], f["cronologia"]) == (5, "2ª P - 5:00", [{"tipo": "golo"}])


# --- 22/11/2026: as formações dos jogos a decorrer ------------------------------------------

def test_as_formacoes_leem_se_da_pagina_do_jogo():
    from hoquei.timeline import formacoes
    casa, fora = formacoes(PAGINA_DO_JOGO)
    nomes = {j["nome"]: j for j in casa["jogadores"]}
    assert len(casa["jogadores"]) == 10 and len(fora["jogadores"]) == 10
    # o (5i) é o titular: a ficha da mesa dava o Afonso Ribeiro titular e o António Trabulo não
    assert nomes["Afonso Ribeiro"]["titular"] and not nomes["António Trabulo"]["titular"]
    assert nomes["Pedro Mendes"]["numero"] == "49"
    assert {"nome": "Jorge Silva", "papel": "T"} in casa["tecnicos"]
    assert {"nome": "Bruno Abreu", "papel": "T2"} in casa["tecnicos"]
    # o "Outro" não se sabe se é massagista ou mecânico: fica de fora
    assert all(t["papel"] in ("D", "T", "T2") for t in casa["tecnicos"] + fora["tecnicos"])


def test_os_golos_de_cada_jogador_saem_da_timeline():
    from hoquei.timeline import equipas_com_eventos, formacoes
    evs = eventos(BRAGA, JOGO["casa"], JOGO["fora"], 2)
    casa, fora = equipas_com_eventos(formacoes(PAGINA_DO_JOGO), JOGO["casa"], JOGO["fora"], evs)
    assert casa["nome"] == "HC BRAGA SAD" and fora["nome"] == "OC BARCELOS SAD"
    golos = {j["nome"]: j["golos"] for e in (casa, fora) for j in e["jogadores"] if j["golos"]}
    assert golos == {"Pedro Mendes": 1, "Tomás Santos": 1, "Lucas Santos": 2, "Carlos Ramos": 1}
    treinador = next(j for j in casa["jogadores"] if j["papel"] == "T")
    assert treinador["golos"] is None and treinador["numero"] is None
    assert all(j["assistencias"] is None for j in casa["jogadores"])


def test_sem_ficha_a_ficha_ao_vivo_ganha_as_formacoes(tmp_path, rede):
    pedidos, _ = rede
    vivos = [(dict(JOGO), {"id_hp": 18747, "estado": "2ª P - 19:51"})]
    chaves = tmp_path / "chaves.json"
    direto.eventos_ao_vivo(tmp_path, vivos, chaves)
    f = json.loads((tmp_path / "match" / "18282.json").read_text())
    assert f["equipas_do_hp"] and [e["nome"] for e in f["equipas"]] == ["HC BRAGA SAD", "OC BARCELOS SAD"]
    assert sum(j["papel"] is None for j in f["equipas"][0]["jogadores"]) == 10
    # e sem pedido nenhum a mais: a página do jogo leu-se uma vez, para a timeline
    assert pedidos.count("/jogo/18747") == 1
    # na volta seguinte as formações vêm do que ficou guardado, sem voltar à página
    pedidos.clear()
    (tmp_path / "match" / "18282.json").unlink()
    direto.eventos_ao_vivo(tmp_path, vivos, chaves)
    assert pedidos == ["/Views/ajax_jogo.php"]
    assert json.loads((tmp_path / "match" / "18282.json").read_text())["equipas_do_hp"]


def test_os_jogadores_do_servidor_partilhado_nao_se_trocam():
    from hoquei.timeline import formacoes
    existente = {"id": 18282, "casa": "HC BRAGA SAD", "fora": "OC BARCELOS SAD", "estado": None,
                 "equipas": [{"nome": "HC BRAGA SAD", "jogadores": [{"nome": "X", "papel": None}]}],
                 "cronologia": []}
    f = ficha_com_eventos(existente, JOGO, eventos(BRAGA, JOGO["casa"], JOGO["fora"], 2),
                          "2ª P - 19:51", formacoes(PAGINA_DO_JOGO))
    assert f["equipas"] == existente["equipas"] and "equipas_do_hp" not in f


# --- 22/11/2026: a ronda normal apagava os eventos dos jogos a decorrer ----------------------

@pytest.fixture
def servidor_em_baixo(monkeypatch):
    """O `hp.fpp.pt` sem responder a nada: guarda o pedido de cada vez."""
    pedidos: list[str] = []

    def responder(pedido: httpx.Request) -> httpx.Response:
        pedidos.append(str(pedido.url))
        raise httpx.ReadTimeout("The read operation timed out")

    cliente_real = httpx.Client
    monkeypatch.setattr(httpx, "Client",
                        lambda **kw: cliente_real(transport=httpx.MockTransport(responder), **kw))
    monkeypatch.setattr("time.sleep", lambda s: None)
    return pedidos


def test_a_lista_da_timeline_volta_depois_da_ronda_normal(tmp_path, servidor_em_baixo):
    # às 19:08 de 22/11/2026 a ronda normal escreveu as fichas da mesa por cima, sem incidências, e
    # os 16 jogos a decorrer ficaram com 0 eventos e o placar certo
    (tmp_path / "match").mkdir()
    chaves = tmp_path / "chaves.json"
    lista = [{"tipo": "golo", "golos_casa": 1, "golos_fora": 0}]
    (tmp_path / "hp-cronologias.json").write_text(json.dumps({"18282": lista}))
    alvo = tmp_path / "match" / "18282.json"
    alvo.write_text(json.dumps({"id": 18282, "casa": JOGO["casa"], "fora": JOGO["fora"],
                                "estado": None, "cronologia": [{"tipo": "inicio_parte"}]}))
    vivos = [(dict(JOGO, gc=2, gf=0), {"id_hp": 18747, "estado": "2ª P - 5:00"})]
    direto.eventos_ao_vivo(tmp_path, vivos, chaves)
    f = json.loads(alvo.read_text())
    assert f["cronologia"] == lista and f["golos_casa"] == 2


def test_uma_lista_da_mesa_com_eventos_nao_se_troca_pela_guardada(tmp_path, servidor_em_baixo):
    (tmp_path / "match").mkdir()
    chaves = tmp_path / "chaves.json"
    (tmp_path / "hp-cronologias.json").write_text(json.dumps({"18282": [{"tipo": "golo"}]}))
    da_mesa = [{"tipo": "golo"}, {"tipo": "cartao_azul"}]
    alvo = tmp_path / "match" / "18282.json"
    alvo.write_text(json.dumps({"id": 18282, "casa": JOGO["casa"], "fora": JOGO["fora"],
                                "estado": None, "cronologia": da_mesa}))
    direto.eventos_ao_vivo(tmp_path, [(dict(JOGO), {"id_hp": 18747, "estado": "2ª P - 5:00"})],
                           chaves)
    assert json.loads(alvo.read_text())["cronologia"] == da_mesa


def test_um_jogo_a_decorrer_sem_timeline_ganha_ficha_da_agenda(tmp_path, servidor_em_baixo):
    # os jogos das 18:30 e das 19:00 de 22/11/2026 passaram meia hora sem página de jogo
    vivos = [(dict(JOGO, gc=1, gf=1), {"id_hp": 18747, "estado": "1ª P - 10:00"})]
    direto.eventos_ao_vivo(tmp_path, vivos, tmp_path / "chaves.json")
    f = json.loads((tmp_path / "match" / "18282.json").read_text())
    assert (f["golos_casa"], f["golos_fora"], f["situacao"]) == (1, 1, "1ª P - 10:00")
    assert f["cronologia"] == [] and f["casa"] == JOGO["casa"]


def test_cada_volta_comeca_num_jogo_diferente(tmp_path, servidor_em_baixo, monkeypatch):
    # com o travão das duas falhas e a ordem fixa, eram sempre os mesmos jogos a ficar sem timeline
    chaves = tmp_path / "chaves.json"
    chaves.write_text(json.dumps({str(n): f"epoca=136&token={n}" for n in range(1, 6)}))
    vivos = [(dict(JOGO, id=n), {"id_hp": n, "estado": "2ª P - 5:00"}) for n in range(1, 6)]
    primeiros = set()
    for volta in range(5):
        servidor_em_baixo.clear()
        monkeypatch.setattr("time.time", lambda v=volta: 1_000_000_020 + 30 * v)
        direto.eventos_ao_vivo(tmp_path, vivos, chaves)
        primeiros.add(servidor_em_baixo[0].rsplit("token=", 1)[1])
    assert primeiros == {"1", "2", "3", "4", "5"}
