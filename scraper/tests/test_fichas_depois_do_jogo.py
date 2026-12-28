"""A ficha depois do jogo, à espera do boletim (A6) — ver `cli.comando_fichas`."""
import collections
import json
import types
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from hoquei import cli

from conftest import _ler_ficha

PROVA = "ENCONTROS DISTRITAIS ESCOLARES - 1ª FASE NIVEL I - SERIE B"
COMP, ID = 470, 9988


class FonteDeFichas:
    """Serve a ficha gravada de um jogo de Escolares com boletim, e conta os pedidos."""
    pagina = "apl-ficha-escolares-boletim.html"

    def __init__(self, *a, **k):
        self.pedidos, self.falhados, self.por_tipo = 0, 0, collections.Counter()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def jogo(self, i):
        self.pedidos += 1
        self.por_tipo["ficha"] += 1
        return types.SimpleNamespace(html=_ler_ficha(self.pagina))

    def seccao(self, *a, **k):
        pytest.fail("a ficha depois do jogo não pede mais nada")


@pytest.fixture
def destino(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_agora", lambda: datetime(2026, 12, 13, 12, 0, tzinfo=ZoneInfo("Europe/Lisbon")))
    for p in ("match", "comp"):
        (tmp_path / p).mkdir()
    jogo = {"id": ID, "data": "2026-12-13", "hora": "10:00", "casa": "A", "fora": "B", "gc": 4, "gf": 2,
            "comp": COMP, "prova": PROVA, "cat": "ESCOLARES"}
    (tmp_path / "agenda.json").write_text(json.dumps({"jogos": [jogo]}))
    (tmp_path / "meta.json").write_text(json.dumps({"pedidos_dia": {}}))
    (tmp_path / "comp" / f"{COMP}.json").write_text(json.dumps({
        "competicao": {"id": COMP, "nome": PROVA, "categoria": "ESCOLARES"},
        "jogos": [{"id": ID, "golos_casa": 4, "golos_fora": 2, "jornada": "1ª JORNADA"}]}))
    # a última ficha do ciclo ao vivo: terminada, sem boletim, e sem a chave do Mérito
    (tmp_path / "match" / f"{ID}.json").write_text(json.dumps(
        {"id": ID, "estado": "Jogo Terminado", "boletim": None, "competicao_id": COMP}))
    return tmp_path


def _correr(destino, monkeypatch, ids=str(ID)):
    fonte = FonteDeFichas()
    monkeypatch.setattr(cli, "Fonte", lambda *a, **k: fonte)
    assert cli.main(["fichas", "--destino", str(destino), "--ids", ids]) == 0
    return fonte


def test_um_pedido_traz_o_boletim_e_o_merito(destino, monkeypatch):
    fonte = _correr(destino, monkeypatch)
    assert dict(fonte.por_tipo) == {"ficha": 1}
    f = json.loads((destino / "match" / f"{ID}.json").read_text())
    assert f["boletim"], "o boletim da página não chegou à ficha"
    assert f["merito"], "nos Escolares o Mérito sai do mesmo boletim"
    assert "em_pista" in f
    assert f["competicao_id"] == COMP and f["jornada"] == "1ª JORNADA"
    merito = json.loads((destino / "merito" / f"{COMP}.json").read_text())
    assert merito["jogos_lidos"] == 1 and merito["linhas"]
    agenda = json.loads((destino / "agenda.json").read_text())["jogos"]
    assert agenda[0]["merito"], "as listas da app mostram o Mérito do jogo"
    meta = json.loads((destino / "meta.json").read_text())
    assert meta["pedidos_por_tipo"] == {"ficha": 1}, "a consola conta este pedido"


def test_um_jogo_que_nao_esta_na_agenda_nao_pede_nada(destino, monkeypatch):
    fonte = _correr(destino, monkeypatch, ids="1234")
    assert fonte.pedidos == 0
