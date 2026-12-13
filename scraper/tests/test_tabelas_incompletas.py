"""As tabelas da fonte a que falta uma equipa que já jogou — ver `tabelas_incompletas.py`."""
from __future__ import annotations

import json

from hoquei.tabelas_incompletas import em_falta, no_disco


def _jogo(casa, fora, gc=None, gf=None, grupo=None, ao_vivo=False):
    return {"casa": casa, "fora": fora, "golos_casa": gc, "golos_fora": gf,
            "grupo": grupo, "ao_vivo": ao_vivo}


def _linhas(*equipas):
    return [{"posicao": i, "equipa": e} for i, e in enumerate(equipas, 1)]


def _serie_h(*na_tabela):
    """A série H da 2.ª fase de sub-17 como estava a 08/12/2026, com os resultados reais."""
    return {
        "competicao_id": 475,
        "competicao": {"id": 475, "nome": "CAMP. REG. SUB-17 - 2ª FASE - SERIE H"},
        "classificacao": [{"nome": None, "linhas": _linhas(*na_tabela)}],
        "jogos": [
            _jogo("AD OEIRAS A", "SL BENFICA A", 2, 3),
            _jogo("SC TOMAR", "AE FISICA D A", 2, 1),
            _jogo("SL BENFICA A", "SC TOMAR", 3, 1),
            _jogo("AE FISICA D A", "AD OEIRAS A", 2, 4),
            _jogo("AD OEIRAS A", "SC TOMAR"),
        ],
    }


def test_o_caso_do_tomar():
    """O que a APL publicou de 01/12 a 08/12: três equipas, e o Tomar com dois jogos."""
    comp = _serie_h("SL BENFICA A", "AD OEIRAS A", "AE FISICA D A")
    assert em_falta(comp) == ["SC TOMAR"]


def test_a_tabela_certa_nao_avisa():
    comp = _serie_h("SL BENFICA A", "AD OEIRAS A", "SC TOMAR", "AE FISICA D A")
    assert em_falta(comp) == []


def test_um_jogo_por_jogar_nao_conta():
    """Uma equipa só com jogos sem resultado ainda não tem de estar na tabela."""
    comp = _serie_h("SL BENFICA A", "AD OEIRAS A", "SC TOMAR", "AE FISICA D A")
    comp["jogos"].append(_jogo("SC NOVO", "SL BENFICA A"))
    assert em_falta(comp) == []


def test_um_jogo_a_decorrer_nao_conta():
    """No primeiro jogo de uma equipa a fonte pode ainda não a ter na tabela."""
    comp = _serie_h("SL BENFICA A", "AD OEIRAS A", "SC TOMAR", "AE FISICA D A")
    comp["jogos"].append(_jogo("SC NOVO", "SL BENFICA A", 1, 0, ao_vivo=True))
    assert em_falta(comp) == []


def test_sem_tabela_da_fonte_nao_ha_nada_a_comparar():
    """Escolares e Benjamins: a tabela é a nossa, e a da fonte vem vazia."""
    comp = _serie_h()
    comp["classificacao"] = []
    assert em_falta(comp) == []


def test_quem_so_joga_eliminatorias_nao_e_falta():
    """Os quatro avisos falsos da primeira versão, medidos a 09/12/2026: no Torneio de
    Abertura de sub-17 o SL BENFICA entra nos quartos, sem série, e não está em tabela
    nenhuma — e não devia estar."""
    comp = {
        "classificacao": [{"nome": "SERIE A", "linhas": _linhas("S ALENQUER BENFICA", "APAC TOJAL")}],
        "jogos": [
            _jogo("S ALENQUER BENFICA", "APAC TOJAL", 4, 3, grupo="A"),
            _jogo("SL BENFICA", "S ALENQUER BENFICA", 5, 1),
        ],
    }
    assert em_falta(comp) == []


def test_numa_prova_com_series_a_falta_numa_serie_ve_se():
    comp = {
        "classificacao": [{"nome": "SERIE A", "linhas": _linhas("APAC TOJAL")}],
        "jogos": [
            _jogo("S ALENQUER BENFICA", "APAC TOJAL", 4, 3, grupo="A"),
            _jogo("SL BENFICA", "S ALENQUER BENFICA", 5, 1),
        ],
    }
    assert em_falta(comp) == ["S ALENQUER BENFICA"]


def test_no_disco_so_lista_as_que_tem_falta(tmp_path):
    (tmp_path / "comp").mkdir()
    (tmp_path / "comp" / "475.json").write_text(json.dumps(
        _serie_h("SL BENFICA A", "AD OEIRAS A", "AE FISICA D A")))
    (tmp_path / "comp" / "476.json").write_text(json.dumps(
        {**_serie_h("SL BENFICA A", "AD OEIRAS A", "SC TOMAR", "AE FISICA D A"),
         "competicao_id": 476}))
    (tmp_path / "comp" / "partido.json").write_text("{não é json")
    assert no_disco(tmp_path) == [{
        "id": 475, "nome": "CAMP. REG. SUB-17 - 2ª FASE - SERIE H", "faltam": ["SC TOMAR"]}]
