"""A agenda da fonte (`?seccion=agenda`), lida da página real de 16/12/2026 às 23:45."""
from datetime import date

import pytest

from hoquei.agenda_da_fonte import comparar, confiavel
from hoquei.parsers.agenda import agenda, vazia

from conftest import _ler


@pytest.fixture(scope="module")
def pagina():
    return _ler("apl-agenda-2026-12-16.html")


@pytest.fixture(scope="module")
def lidos(pagina):
    jogos, ignoradas = agenda(pagina)
    assert ignoradas == 0
    return jogos


def _como_a_nossa(lidos):
    """A nossa agenda tal como a ronda a escreve: sem os jogos por definir, hora em HH:MM, e o
    resultado em `gc`/`gf`."""
    return [{"id": x.jogo.id, "prova": x.prova, "data": x.jogo.data.isoformat(),
             "hora": x.jogo.hora.strftime("%H:%M"), "casa": x.jogo.casa, "fora": x.jogo.fora,
             "gc": x.jogo.golos_casa, "gf": x.jogo.golos_fora}
            for x in lidos if x.jogo.casa != "-"]


class TestOParser:
    def test_um_pedido_traz_os_jogos_de_sete_dias_de_todas_as_provas(self, lidos):
        assert len(lidos) == 50
        assert len({x.prova for x in lidos}) == 17
        assert {x.jogo.data for x in lidos} == {date(2026, 12, d) for d in range(16, 23)}

    def test_as_duas_formas_de_linha_leem_se_pelo_cabecalho(self, lidos):
        # 10 colunas, com "Jor."
        a = next(x for x in lidos if x.jogo.id == 10345)
        assert a.prova == "CAMP. REG. SUB-19 - 2ª FASE - SERIE E"
        assert (a.jogo.casa, a.jogo.fora, a.jogo.golos_casa, a.jogo.golos_fora) == ("SL BENFICA", "AD OEIRAS", 10, 2)
        assert a.jogo.hora.strftime("%H:%M") == "22:00" and a.jogo.recinto == "PAV. MURCHES"
        # 11 colunas, com "Gr." e "Jor." — o parser do calendário, por posição, lia-as tortas
        b = next(x for x in lidos if x.jogo.id == 10554)
        assert b.prova == "CHALLENGE NATAL APL 26"
        assert (b.jogo.casa, b.jogo.golos_casa, b.jogo.golos_fora, b.jogo.recinto) == (
            "SEL ZONA CENTRO (F)", 2, 1, "PAV. PAÇO DE ARCOS")

    def test_os_jogos_por_definir_leem_se_com_as_equipas_a_traco(self, lidos):
        x = next(x for x in lidos if x.jogo.id == 10571)
        assert (x.jogo.casa, x.jogo.fora, x.jogo.data) == ("-", "-", date(2026, 12, 20))

    def test_a_resposta_vazia_de_18_09_reconhece_se(self, pagina):
        assert not vazia(pagina)
        assert vazia("<div>No existen partidos próximos</div>")
        assert agenda("<div>No existen partidos próximos</div>") == ([], 0)

    def test_uma_coluna_que_desaparece_conta_se_e_nao_se_deita_fora_em_silencio(self, pagina):
        torta = pagina.replace("<b>Visitante</b>", "<b>Fora</b>")
        jogos, ignoradas = agenda(torta)
        assert ignoradas > 0 and len(jogos) < 50


class TestAComparacao:
    def test_igual_a_nossa_nao_ha_nada_a_confirmar(self, lidos):
        r = comparar(lidos, _como_a_nossa(lidos), date(2026, 12, 16))
        assert r["iguais"] == 48 and not r["novos"] and not r["mudaram"] and not r["sumiram"]
        assert r["janela"] == ["2026-12-16", "2026-12-22"]
        # os dois jogos por definir do Challenge não contam como novos (16/12/2026)
        assert r["provas_a_confirmar"] == []

    def test_um_jogo_novo_um_remarcado_e_um_que_sumiu(self, lidos):
        nossa = [j for j in _como_a_nossa(lidos) if j["id"] != 10345]          # entrou
        for j in nossa:
            if j["id"] == 10554:
                j["hora"] = "20:00"                                            # mudou de hora
        nossa.append({"id": 1, "prova": "CAMP. X", "data": "2026-12-20", "hora": "15:00",
                      "casa": "A", "fora": "B"})                                # sumiu
        nossa.append({"id": 2, "prova": "CAMP. Y", "data": "2027-01-09", "hora": "15:00",
                      "casa": "A", "fora": "B"})                                # fora da janela
        r = comparar(lidos, nossa, date(2026, 12, 16))
        assert [d["id"] for d in r["novos"]] == [10345]
        assert r["mudaram"] == [{"id": 10554, "prova": "CHALLENGE NATAL APL 26",
                                 "antes": ["2026-12-16", "20:00"], "depois": ["2026-12-16", "21:00"]}]
        assert [d["id"] for d in r["sumiram"]] == [1]
        # cada prova tocada é um calendário a pedir: 3, e não 65
        assert r["provas_a_confirmar"] == ["CAMP. REG. SUB-19 - 2ª FASE - SERIE E", "CAMP. X",
                                           "CHALLENGE NATAL APL 26"]

    def test_um_resultado_que_a_fonte_tem_e_nos_nao_aponta_a_prova(self, lidos):
        """O jogo que o ciclo ao vivo perdeu (17/12/2026): a agenda da fonte traz o resultado dos
        jogos de hoje, e a nossa ficou sem ele."""
        nossa = _como_a_nossa(lidos)
        for j in nossa:
            if j["id"] == 10345:
                j["gc"] = j["gf"] = None
        r = comparar(lidos, nossa, date(2026, 12, 16))
        assert r["resultados"] == [{"id": 10345, "prova": "CAMP. REG. SUB-19 - 2ª FASE - SERIE E",
                                    "data": "2026-12-16", "nosso": [None, None], "deles": [10, 2]}]
        assert r["provas_a_confirmar"] == ["CAMP. REG. SUB-19 - 2ª FASE - SERIE E"]
        assert r["iguais"] == 47

    def test_um_jogo_por_jogar_sem_resultado_dos_dois_lados_e_igual(self, lidos):
        nossa = _como_a_nossa(lidos)
        assert any(j["gc"] is None for j in nossa), "a página tem jogos por jogar"
        assert comparar(lidos, nossa, date(2026, 12, 16))["resultados"] == []

    def test_a_hora_com_segundos_dos_ficheiros_das_provas_conta_igual(self, lidos):
        nossa = _como_a_nossa(lidos)
        for j in nossa:
            j["hora"] += ":00"
        assert comparar(lidos, nossa, date(2026, 12, 16))["mudaram"] == []


class TestEmDuvidaPedeSe:
    def test_vazia_com_jogos_esperados_nao_se_usa(self):
        assert not confiavel(True, [], 0, esperados=12)
        assert not confiavel(False, [], 0, esperados=12)

    def test_vazia_sem_jogos_esperados_e_um_dia_calmo(self):
        assert confiavel(True, [], 0, esperados=0)

    def test_com_linhas_que_nao_se_perceberam_nao_se_usa(self, lidos):
        assert not confiavel(False, lidos, 3, esperados=50)
        assert confiavel(False, lidos, 0, esperados=50)
