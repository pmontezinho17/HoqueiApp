"""Uma ficha de outro dia não é o resultado do jogo — o caso do 10121, a 11/12/2026.

O CRIAR-T GD–SC TORRES estava marcado para as 21:00 de 11/12 e tinha na APL a ficha de quando
estivera marcado, 01/12 às 11:00: "Jogo Terminado" 0–0. O calendário da APL dava o mesmo 0–0.
A agenda mostrou 0–0 antes do apito, o ciclo ao vivo não o seguiu e o planeador do modo
automático deixou-o fora do plano. Estes testes reproduzem os três sítios com os números desse
dia, e o caso de controlo de cada um: uma ficha do dia certo continua a valer.
"""

import json
import pathlib
import types
from argparse import Namespace
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from hoquei import cli, contentor
from hoquei.modelos import Calendario, FichaJogo, Jogo, ficha_de_outro_dia

LISBOA = ZoneInfo("Europe/Lisbon")
ID = 10121
COMP = 470
DIA_DO_JOGO = date(2026, 12, 11)
DIA_DA_FICHA = date(2026, 12, 1)


class TestARegra:
    def test_o_10121_no_dia_do_jogo_e_antes(self):
        assert ficha_de_outro_dia("2026-12-01", "2026-12-11", DIA_DO_JOGO)
        assert ficha_de_outro_dia(DIA_DA_FICHA, DIA_DO_JOGO, date(2026, 12, 8))

    def test_passado_o_dia_a_ficha_volta_a_contar(self):
        """Uma APL que nunca actualize a ficha não esconde o resultado para sempre."""
        assert not ficha_de_outro_dia(DIA_DA_FICHA, DIA_DO_JOGO, date(2026, 12, 12))

    def test_uma_ficha_posterior_ao_calendario_e_um_calendario_corrigido(self):
        assert not ficha_de_outro_dia("2026-12-11", "2026-12-01", date(2026, 12, 1))

    def test_o_mesmo_dia_e_os_dados_em_falta(self):
        assert not ficha_de_outro_dia("2026-12-11", "2026-12-11", DIA_DO_JOGO)
        assert not ficha_de_outro_dia(None, "2026-12-11", DIA_DO_JOGO)
        assert not ficha_de_outro_dia("2026-12-01", None, DIA_DO_JOGO)
        assert not ficha_de_outro_dia("lixo", "2026-12-11", DIA_DO_JOGO)


def _guardar(destino: pathlib.Path, dia: date, gc=0, gf=0, estado="Jogo Terminado") -> None:
    (destino / "match").mkdir(parents=True, exist_ok=True)
    (destino / "match" / f"{ID}.json").write_text(json.dumps({
        "id": ID, "estado": estado, "data": dia.isoformat(), "hora": "11:00:00",
        "golos_casa": gc, "golos_fora": gf, "situacao": estado,
        "equipas": [{"jogadores": [{"nome": str(i)} for i in range(5)]}] * 2}))


def _calendario(gc, gf) -> Calendario:
    return Calendario(competicao_id=COMP, temporada_id=5, jogos=[Jogo(
        id=ID, numero=None, grupo=None, jornada="2ª JORNADA", data=DIA_DO_JOGO, hora=time(21, 0), casa="CRIAR-T GD",
        fora="SC TORRES", golos_casa=gc, golos_fora=gf, recinto=None)])


class TestARonda:
    """O calendário perde o 0–0 velho antes de chegar à agenda, ao `comp/` e à tabela."""

    def test_o_0_0_da_ficha_velha_nao_conta(self, tmp_path):
        _guardar(tmp_path, DIA_DA_FICHA)
        cal = _calendario(0, 0)
        assert cli._sem_resultado_de_outro_dia(cal, tmp_path, date(2026, 12, 10)) == [ID]
        assert not cal.jogos[0].disputado          # e por isso a ronda não pede a ficha

    def test_um_resultado_que_nao_e_o_da_ficha_e_o_jogo_ja_jogado(self, tmp_path):
        """A APL actualizou o calendário antes de termos a ficha nova: fica, e a ronda pede-a."""
        _guardar(tmp_path, DIA_DA_FICHA)
        cal = _calendario(3, 2)
        assert cli._sem_resultado_de_outro_dia(cal, tmp_path, DIA_DO_JOGO) == []
        assert (cal.jogos[0].golos_casa, cal.jogos[0].golos_fora) == (3, 2)

    def test_uma_ficha_do_dia_certo_fica(self, tmp_path):
        _guardar(tmp_path, DIA_DO_JOGO)
        cal = _calendario(0, 0)
        assert cli._sem_resultado_de_outro_dia(cal, tmp_path, DIA_DO_JOGO) == []
        assert cal.jogos[0].disputado

    def test_corrige_antes_de_a_tabela_decidir(self, tmp_path):
        """Se o `quer_tabela` visse o 0–0, contra o `None` publicado, pedia a tabela em todas as
        rondas enquanto a APL não mudasse a ficha."""
        _guardar(tmp_path, DIA_DA_FICHA)
        vistos = []

        class Fonte:
            tenant = "aplisboa"

        provas = [types.SimpleNamespace(id=COMP, categoria="SUB-13", nome="P")]
        gerador = cli._tudo(Fonte(), 5, com_classificacao=True, provas=provas,
                            do_disco=lambda _p: _calendario(0, 0),
                            quer_tabela=lambda _p, cal: vistos.append(cal.jogos[0].disputado) or False,
                            corrigir=lambda cal: cli._sem_resultado_de_outro_dia(
                                cal, tmp_path, date(2026, 12, 10)))
        _prova, cal, tabela = next(gerador)
        assert vistos == [False] and not cal.jogos[0].disputado and tabela is None


#: as 21:05 de 11/12/2026, cinco minutos depois da hora marcada
AS_21_05 = datetime(2026, 12, 11, 21, 5, tzinfo=LISBOA)


class _FonteFalsa:
    def __init__(self, *_, **__):
        self.pedidos, self.falhados, self.por_tipo = 0, 0, {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def jogo(self, _id):
        self.pedidos += 1
        return types.SimpleNamespace(html="")


def _arvore_do_dia(tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "meta.json").write_text(json.dumps({"generated_at": "2026-12-11T00:00:00+00:00"}))
    (tmp_path / "agenda.json").write_text(json.dumps({"jogos": [{
        "id": ID, "data": DIA_DO_JOGO.isoformat(), "hora": "21:00", "casa": "CRIAR-T GD",
        "fora": "SC TORRES", "gc": None, "gf": None, "recinto": None, "comp": COMP,
        "prova": "CAMP. REG. SUB-13 - 2ª FASE - SERIE G", "cat": "SUB-13"}]}))
    return tmp_path


def _args(tmp_path) -> Namespace:
    return Namespace(destino=str(tmp_path), tenant="aplisboa", janela=3, antes=25, todos=False,
                     id_temp=5, ronda=1, cada_atraso=10, atraso_max=8.0)


def _fx(dia: date, estado, gc, gf, situacao=None) -> FichaJogo:
    return FichaJogo(id=ID, competicao="P", casa="CRIAR-T GD", fora="SC TORRES", golos_casa=gc,
                     golos_fora=gf, estado=estado, data=dia, hora=time(21, 0), recinto=None,
                     situacao=situacao or estado)


class TestOAoVivo:
    @pytest.fixture(autouse=True)
    def _relogio(self, monkeypatch):
        monkeypatch.setattr(cli, "_agora", lambda: AS_21_05)
        monkeypatch.setattr(cli, "Fonte", _FonteFalsa)

    def test_a_ficha_velha_guardada_nao_impede_de_seguir_o_jogo(self, tmp_path, monkeypatch, capsys):
        """O defeito de 11/12: com a ficha de 01/12 guardada, o jogo das 21:00 nunca se pedia.
        E a APL ainda serve a velha: nada se escreve, e o jogo conta como aberto."""
        _guardar(_arvore_do_dia(tmp_path), DIA_DA_FICHA)
        pedidas = []
        monkeypatch.setattr(cli, "ficha", lambda _h, i: pedidas.append(i) or _fx(
            DIA_DA_FICHA, "Jogo Terminado", 0, 0))
        assert cli.comando_aovivo(_args(tmp_path)) == 0
        assert pedidas == [ID]
        j = json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]
        assert (j["gc"], j["gf"]) == (None, None)
        assert json.loads((tmp_path / "match" / f"{ID}.json").read_text())["data"] == "2026-12-01"
        assert "a ficha ainda é a de 2026-12-01" in capsys.readouterr().err

    def test_a_ficha_nova_entra_como_qualquer_outra(self, tmp_path, monkeypatch):
        _guardar(_arvore_do_dia(tmp_path), DIA_DA_FICHA)
        monkeypatch.setattr(cli, "ficha", lambda _h, _i: _fx(
            DIA_DO_JOGO, None, 1, 0, situacao="1ª Parte (14:10)"))
        assert cli.comando_aovivo(_args(tmp_path)) == 0
        j = json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]
        assert (j["gc"], j["gf"], j.get("ao_vivo")) == (1, 0, True)
        assert json.loads((tmp_path / "match" / f"{ID}.json").read_text())["data"] == "2026-12-11"

    def test_um_jogo_visto_a_decorrer_fecha_mesmo_com_a_data_velha(self, tmp_path, monkeypatch):
        """Não sabemos se a APL muda a data quando a mesa abre a ficha ou só no fim. Se só no fim,
        recusar o "terminado" deixava o jogo aberto e pedido em todas as voltas."""
        _arvore_do_dia(tmp_path)
        _guardar(tmp_path, DIA_DA_FICHA, gc=2, gf=2, estado=None)
        a_decorrer = json.loads((tmp_path / "match" / f"{ID}.json").read_text())
        a_decorrer["situacao"] = "2ª Parte (03:10)"
        (tmp_path / "match" / f"{ID}.json").write_text(json.dumps(a_decorrer))
        monkeypatch.setattr(cli, "ficha", lambda _h, _i: _fx(DIA_DA_FICHA, "Jogo Terminado", 3, 2))
        assert cli.comando_aovivo(_args(tmp_path)) == 0
        j = json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]
        assert (j["gc"], j["gf"]) == (3, 2)

    def test_controlo_uma_ficha_terminada_do_dia_nao_se_volta_a_pedir(self, tmp_path, monkeypatch):
        _guardar(_arvore_do_dia(tmp_path), DIA_DO_JOGO, gc=3, gf=2)
        monkeypatch.setattr(cli, "ficha", lambda _h, _i: pytest.fail("não devia ter sido pedido"))
        assert cli.comando_aovivo(_args(tmp_path)) == 0


class TestOPlaneador:
    """O modo automático tira o plano da agenda sem os que a ficha já dá por terminados."""

    def test_o_10121_entra_no_plano(self, tmp_path):
        _guardar(_arvore_do_dia(tmp_path), DIA_DA_FICHA)
        agora = datetime(2026, 12, 10, 23, 30, tzinfo=LISBOA)
        assert contentor.plano_da_agenda(tmp_path, agora) == [
            {"id": ID, "inicio": "2026-12-11T21:00:00+00:00"}]
        assert contentor._terminados(tmp_path, [ID], agora.date()) == []

    def test_controlo_um_jogo_terminado_no_dia_fica_fora(self, tmp_path):
        _guardar(_arvore_do_dia(tmp_path), DIA_DO_JOGO, gc=3, gf=2)
        agora = datetime(2026, 12, 11, 22, 30, tzinfo=LISBOA)
        assert contentor.plano_da_agenda(tmp_path, agora) == []
        assert contentor._terminados(tmp_path, [ID], agora.date()) == [ID]
