"""O botão "DEV · Seguir jogos no contentor": dos números aos jogos com hora — ver o script."""
from __future__ import annotations

import importlib.util
import pathlib
from datetime import datetime, timezone

import pytest

CAMINHO = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "plano_do_contentor.py"
_spec = importlib.util.spec_from_file_location("plano_do_contentor", CAMINHO)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

#: o piloto de 08/12/2026, com as horas que a agenda tinha nesse dia
AGENDA = [
    {"id": 10191, "data": "2026-12-08", "hora": "15:00", "casa": "C", "fora": "D", "prova": "P"},
    {"id": 10033, "data": "2026-12-08", "hora": "14:30", "casa": "A", "fora": "B", "prova": "P"},
    {"id": 10285, "data": "2026-12-08", "hora": "14:45", "casa": "E", "fora": "F", "prova": "P"},
    {"id": 1, "data": "2026-12-08", "hora": None, "casa": "G", "fora": "H", "prova": "P"},
]
MEIO_DIA = datetime(2026, 12, 8, 12, 47, tzinfo=timezone.utc)


def test_o_plano_do_piloto_de_8_12():
    """Os três jogos que tive de escrever à mão nesse dia, e o plano que o Worker aceitou."""
    p = mod.plano(AGENDA, mod.ler_ids("10033 10285, 10191"), MEIO_DIA)
    assert [(j["id"], j["inicio"]) for j in p] == [
        (10033, "2026-12-08T14:30:00+00:00"),
        (10285, "2026-12-08T14:45:00+00:00"),
        (10191, "2026-12-08T15:00:00+00:00"),
    ]


def test_no_verao_lisboa_esta_uma_hora_a_frente():
    """Em dezembro Lisboa é UTC e o erro não se via; em outubro um plano em hora local
    acordava o contentor uma hora tarde."""
    agenda = [{"id": 7, "data": "2026-10-10", "hora": "15:00", "casa": "A", "fora": "B"}]
    p = mod.plano(agenda, [7], datetime(2026, 10, 10, 9, tzinfo=timezone.utc))
    assert p[0]["inicio"] == "2026-10-10T14:00:00+00:00"


@pytest.mark.parametrize("texto", ["10033,10285", " 10033  10285 ", "10033;10285", "10033, 10285, 10033"])
def test_separadores_e_repetidos(texto):
    assert mod.ler_ids(texto) == [10033, 10285]


@pytest.mark.parametrize("texto, razao", [
    ("", "não vieram"),
    ("10033 abc", "abc"),
    ("10033 -1", "-1"),
    (" ".join(str(i) for i in range(1, 22)), "até 20"),
])
def test_numeros_mal_escritos_recusam(texto, razao):
    with pytest.raises(mod.Recusado, match=razao):
        mod.ler_ids(texto)


def test_um_numero_errado_recusa_o_plano_inteiro():
    """Dois de três a seguir, sem ninguém dar pelo terceiro, é pior do que nenhum."""
    with pytest.raises(mod.Recusado, match="99999: não está na agenda"):
        mod.plano(AGENDA, [10033, 99999], MEIO_DIA)


def test_sem_hora_recusa():
    with pytest.raises(mod.Recusado, match="1: a agenda não tem a hora"):
        mod.plano(AGENDA, [1], MEIO_DIA)


def test_um_jogo_que_ja_passou_recusa():
    noite = datetime(2026, 12, 8, 23, tzinfo=timezone.utc)
    with pytest.raises(mod.Recusado, match="10033: começou a 2026-12-08 às 14:30, já passou"):
        mod.plano(AGENDA, [10033], noite)


def test_um_jogo_a_decorrer_ainda_se_segue():
    """A janela do ciclo ao vivo: três horas depois do início."""
    p = mod.plano(AGENDA, [10033], datetime(2026, 12, 8, 16, tzinfo=timezone.utc))
    assert p[0]["id"] == 10033


def test_o_corpo_e_o_que_o_worker_aceita(monkeypatch, capsys):
    monkeypatch.setattr(mod, "_ler_agenda", lambda _url: AGENDA)
    monkeypatch.setattr(mod, "datetime", type("D", (mod.datetime,), {"now": staticmethod(lambda tz=None: MEIO_DIA)}))
    assert mod.main(["10285 10033"]) == 0
    saida = capsys.readouterr()
    import json
    corpo = json.loads(saida.out)
    assert corpo == {"jogos": [{"id": 10033, "inicio": "2026-12-08T14:30:00+00:00"},
                               {"id": 10285, "inicio": "2026-12-08T14:45:00+00:00"}]}
    assert "10033 · 2026-12-08 14:30 · A – B · P" in saida.err


def test_recusado_sai_com_2_e_sem_corpo(monkeypatch, capsys):
    monkeypatch.setattr(mod, "_ler_agenda", lambda _url: AGENDA)
    assert mod.main(["abc"]) == 2
    saida = capsys.readouterr()
    assert saida.out == ""
    assert "recusado:" in saida.err


def test_o_resumo_do_estado():
    """A forma do `GET /estado` medida a 08/12/2026, depois do piloto."""
    texto = mod.resumo_do_estado({
        "estado": "acabou", "tarefa": "aovivo", "automatico": False,
        "plano": {"jogos": [{"id": 10033, "inicio": "x"}, {"id": 10285, "inicio": "y"}]},
        "acorda": None,
    })
    assert "**acabou** (aovivo)" in texto
    assert "modo automático: **desligado**" in texto
    assert "jogos no plano: 10033, 10285" in texto
    assert "acorda: — (UTC)" in texto


def test_o_resumo_de_um_contentor_que_nunca_correu():
    assert "jogos no plano: nenhum" in mod.resumo_do_estado({"estado": "nunca correu"})
