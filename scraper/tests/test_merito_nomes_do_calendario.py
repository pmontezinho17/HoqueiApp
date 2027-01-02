"""A tabela do Mérito usa os nomes do calendário, jogo a jogo.

Apanhado a 02/01/2027 pelo teste `semBoletim` do web, que travou o site de testes: na prova 465
(Benjamins Nível I, Série A) a APL passou a escrever `FSE/AJ SALESIANA A` nos boletins relidos
depois de uma data, e `FSE/AJ SALESIANA` nos outros. A tabela partia a equipa em duas linhas — 11
jogos e 2 — e o aviso do jogo sem boletim deixava de nomear o CACO A. Ver o
`_merito_com_nomes_do_calendario` no `cli.py`.
"""
from __future__ import annotations

import json

from hoquei.cli import _escrever_merito, _merito_com_nomes_do_calendario


def _m(equipa: str, pontos: int = 10) -> dict:
    return {"equipa": equipa, "bonificacao": pontos, "penalizacao": 0, "total": pontos,
            "participantes": 10, "avisos": []}


def _ficha(id_: int, casa: str, fora: str) -> dict:
    return {"id": id_, "casa": casa, "fora": fora, "merito": [_m(casa), _m(fora)]}


def test_o_caso_da_salesiana_fica_numa_linha_so(tmp_path):
    # o calendário escreve sempre o mesmo nome; os boletins mudaram a meio
    agenda = {
        9985: {"id": 9985, "casa": "AD OEIRAS A", "fora": "FSE/AJ SALESIANA"},
        10025: {"id": 10025, "casa": "CD PAÇO ARCOS A", "fora": "FSE/AJ SALESIANA"},
        10029: {"id": 10029, "casa": "FSE/AJ SALESIANA", "fora": "AE FISICA D A"},
    }
    fichas = [
        _ficha(9985, "AD OEIRAS A", "FSE/AJ SALESIANA"),
        _ficha(10025, "CD PAÇO ARCOS A", "FSE/AJ SALESIANA A"),
        _ficha(10029, "FSE/AJ SALESIANA A", "AE FISICA D A"),
    ]
    _escrever_merito(tmp_path, 465, "ENCONTROS DISTRITAIS BENJAMINS", fichas, agenda)
    linhas = json.loads((tmp_path / "merito" / "465.json").read_text())["linhas"]
    por_equipa = {l["equipa"]: l["jogos"] for l in linhas}
    assert por_equipa["FSE/AJ SALESIANA"] == 3
    assert "FSE/AJ SALESIANA A" not in por_equipa


def test_o_nome_que_manda_e_o_do_calendario_nos_dois_sentidos():
    # em produção, a 02/01/2027, era ao contrário: o calendário com o `A`, os boletins sem ele
    ficha = _ficha(9985, "AD OEIRAS A", "FSE/AJ SALESIANA")
    jogo = {"id": 9985, "casa": "AD OEIRAS A", "fora": "FSE/AJ SALESIANA A"}
    assert [m["equipa"] for m in _merito_com_nomes_do_calendario(ficha, jogo)] == [
        "AD OEIRAS A", "FSE/AJ SALESIANA A"]


def test_sem_o_jogo_no_calendario_fica_como_a_ficha_diz():
    ficha = _ficha(1, "X", "Y")
    assert _merito_com_nomes_do_calendario(ficha, None) == ficha["merito"]
    # um calendário sem nomes (um apuramento por definir) não apaga os da ficha
    assert _merito_com_nomes_do_calendario(ficha, {"id": 1, "casa": None, "fora": ""}) == ficha["merito"]


def test_nao_adivinha_por_semelhanca():
    # `X A` e `X B` na mesma série são equipas diferentes; só o jogo liga um nome ao outro
    ficha = _ficha(1, "CACO A", "CACO B")
    jogo = {"id": 1, "casa": "CACO A", "fora": "CACO B"}
    assert [m["equipa"] for m in _merito_com_nomes_do_calendario(ficha, jogo)] == ["CACO A", "CACO B"]


def test_uma_ficha_com_as_duas_equipas_com_o_mesmo_nome_nao_se_troca():
    # não há como saber qual das duas linhas é a casa
    ficha = _ficha(1, "X", "X")
    jogo = {"id": 1, "casa": "X A", "fora": "X B"}
    assert [m["equipa"] for m in _merito_com_nomes_do_calendario(ficha, jogo)] == ["X", "X"]
