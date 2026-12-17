"""O planeador das leituras à APL (A8 em `docs/03-backlog.md`) — ver `hoquei.leituras`."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from hoquei import leituras
from hoquei.agenda_da_fonte import comparar
from hoquei.leituras import Leitura, da_noite, do_bloco, fichas_devidas, fichas_por_fazer, tabela_agora
from hoquei.parsers.agenda import agenda

from conftest import _ler

QUARTA = date(2026, 12, 16)
SEGUNDA = date(2026, 12, 14)
LISBOA = ZoneInfo("Europe/Lisbon")


@pytest.fixture(scope="module")
def lidos():
    jogos, ignoradas = agenda(_ler("apl-agenda-2026-12-16.html"))
    assert ignoradas == 0
    return jogos


@pytest.fixture(scope="module")
def ids(lidos):
    return {nome: 500 + i for i, nome in enumerate(sorted({x.prova for x in lidos}))}


def _nossa(lidos):
    return [{"id": x.jogo.id, "prova": x.prova, "data": x.jogo.data.isoformat(),
             "hora": x.jogo.hora.strftime("%H:%M"), "casa": x.jogo.casa, "fora": x.jogo.fora,
             "gc": x.jogo.golos_casa, "gf": x.jogo.golos_fora}
            for x in lidos if x.jogo.casa != "-"]


class TestANoite:
    def test_com_a_agenda_igual_nao_se_le_calendario_nenhum(self, lidos, ids):
        """O caso de todos os dias: **1 pedido**, em vez dos 65 calendários e da lista."""
        c = comparar(lidos, _nossa(lidos), QUARTA)
        l = da_noite(c, True, QUARTA, ids)
        assert l == Leitura(frozenset(), False, "a agenda da fonte bate com a nossa")
        assert l.argumentos() == ["--calendarios", "nenhum", "--competicoes-do-disco",
                                  "--porque", "a agenda da fonte bate com a nossa"]

    def test_le_so_as_provas_que_a_agenda_aponta(self, lidos, ids):
        nossa = [j for j in _nossa(lidos) if j["id"] != 10345]
        l = da_noite(comparar(lidos, nossa, QUARTA), True, QUARTA, ids)
        assert l.calendarios == {ids["CAMP. REG. SUB-19 - 2ª FASE - SERIE E"]}
        assert not l.competicoes
        assert l.argumentos()[:2] == ["--calendarios", str(ids["CAMP. REG. SUB-19 - 2ª FASE - SERIE E"])]

    def test_uma_prova_que_nao_conhecemos_pede_a_lista(self, lidos, ids):
        nossa = [j for j in _nossa(lidos) if j["id"] != 10345]
        sem_ela = {n: i for n, i in ids.items() if n != "CAMP. REG. SUB-19 - 2ª FASE - SERIE E"}
        l = da_noite(comparar(lidos, nossa, QUARTA), True, QUARTA, sem_ela)
        assert l.competicoes and l.desconhecidas == ("CAMP. REG. SUB-19 - 2ª FASE - SERIE E",)
        assert "--competicoes-do-disco" not in l.argumentos()

    def test_na_segunda_feira_le_se_tudo(self, lidos, ids):
        l = da_noite(comparar(lidos, _nossa(lidos), SEGUNDA), True, SEGUNDA, ids)
        assert l.calendarios is None and l.competicoes
        assert l.argumentos()[:1] == ["--porque"], "sem --calendarios é a ronda de sempre"

    @pytest.mark.parametrize("comparacao,confiavel", [(None, False), ({"provas_a_confirmar": []}, False)])
    def test_em_duvida_le_se_tudo(self, ids, comparacao, confiavel):
        """A agenda que falhou ou veio estranha — o 18/09/2026, "No existen partidos próximos" com
        jogos no dia seguinte."""
        l = da_noite(comparacao, confiavel, QUARTA, ids)
        assert l.calendarios is None and l.competicoes


class TestOInicioDoBloco:
    def test_o_que_nao_e_de_hoje_espera_pela_noite(self, lidos, ids):
        nossa = [j for j in _nossa(lidos) if j["id"] != 10345]          # de 16/12
        c = comparar(lidos, nossa, QUARTA)
        assert do_bloco(c, True, date(2026, 12, 15), ids) is None
        l = do_bloco(c, True, QUARTA, ids)
        assert l.calendarios == {ids["CAMP. REG. SUB-19 - 2ª FASE - SERIE E"]}

    def test_um_jogo_que_hoje_mudou_de_hora_ou_saiu_de_hoje_conta(self, ids):
        nome = next(iter(ids))
        mudou = {"mudaram": [{"prova": nome, "antes": ["2026-12-16", "20:00"], "depois": ["2026-12-20", "15:00"]}]}
        assert do_bloco(mudou, True, QUARTA, ids).calendarios == {ids[nome]}
        assert do_bloco(mudou, True, date(2026, 12, 20), ids).calendarios == {ids[nome]}
        assert do_bloco(mudou, True, date(2026, 12, 18), ids) is None

    def test_sem_mudancas_so_custa_a_agenda(self, lidos, ids):
        assert do_bloco(comparar(lidos, _nossa(lidos), QUARTA), True, QUARTA, ids) is None

    def test_uma_agenda_estranha_a_meio_do_dia_nao_le_tudo(self, ids):
        """De dia fica a agenda da noite: uma ronda inteira à tarde era o que se quis tirar."""
        assert do_bloco(None, False, QUARTA, ids) is None
        assert do_bloco({"provas_a_confirmar": ["X"]}, False, QUARTA, ids) is None


class TestATabelaDepoisDoUltimoJogo:
    def test_so_quando_todos_os_jogos_da_prova_hoje_fecharam(self):
        assert tabela_agora(["Jogo Terminado"])
        assert tabela_agora(["Jogo Terminado", "Jogo Terminado"])
        assert not tabela_agora(["Jogo Terminado", "2ª Parte"])
        assert not tabela_agora(["Jogo Terminado", None]), "um jogo das 18:00 ainda sem ficha"

    def test_um_jogo_adiado_nao_prende_a_tabela_dos_outros(self):
        assert tabela_agora(["Jogo Terminado", "Jogo Adiado"])
        assert tabela_agora(["Jogo Terminado", "Jogo Suspendido"])


class TestAFichaDepoisDoJogo:
    def test_de_dez_em_dez_minutos_no_maximo_quatro(self):
        fins, tent, feitos = {7: 0.0}, {}, []
        for t in range(0, 3600, 30):
            for i in fichas_devidas(fins, tent, set(), t):
                tent[i] = tent.get(i, 0) + 1
                feitos.append(t)
        assert feitos == [600, 1200, 1800, 2400]
        assert not fichas_por_fazer(fins, tent, set())

    def test_com_o_boletim_para(self):
        fins, tent = {7: 0.0}, {7: 1}
        assert fichas_por_fazer(fins, tent, set())
        assert fichas_devidas(fins, tent, {7}, 9999) == []
        assert not fichas_por_fazer(fins, tent, {7})

    def test_dois_jogos_contam_cada_um_o_seu(self):
        fins, tent = {7: 0.0, 8: 300.0}, {}
        assert fichas_devidas(fins, tent, set(), 600) == [7]
        assert fichas_devidas(fins, tent, set(), 900) == [7, 8]


def _as(hora: str, dia=QUARTA) -> datetime:
    h, m = map(int, hora.split(":"))
    return datetime(dia.year, dia.month, dia.day, h, m, tzinfo=LISBOA)


class TestOsCenarios:
    """**Os quatro cenários de 16/12/2026, a contar pedidos** — e o que custavam antes.

    | cenário | antes (16/12) | agora |
    |---|---|---|
    | dia sem jogos | ~70 | **1** |
    | 1 jogo | ~300 | **100** |
    | 4 jogos a horas diferentes | ~930 | **397** |
    | domingo com 27 jogos | ~3 800 | **2 638** |

    O "antes" é a análise desse dia (a ronda da noite com os 65 calendários, e uma ronda completa
    40 min depois de cada bloco). O ao vivo é o valor medido (`VIVO_POR_JOGO`) e é ~95% do total
    — por isso o domingo cheio quase não desce, e o dia sem jogos desce 70 vezes.
    """

    @pytest.fixture
    def noite(self, lidos, ids):
        return da_noite(comparar(lidos, _nossa(lidos), QUARTA), True, QUARTA, ids)

    def test_dia_sem_jogos_um_pedido(self, noite):
        assert leituras.custo_do_dia([], noite)["total"] == 1

    def test_um_jogo(self, noite):
        c = leituras.custo_do_dia([(_as("21:00"), 1)], noite)
        assert c == {"noite": 1, "agenda_dos_blocos": 1, "ao_vivo": 95, "fichas_depois": 2,
                     "tabelas": 1, "total": 100}

    def test_quatro_jogos_a_horas_diferentes(self, noite):
        jogos = [(_as(h), p) for h, p in (("10:00", 1), ("14:00", 2), ("18:00", 3), ("21:30", 4))]
        c = leituras.custo_do_dia(jogos, noite)
        assert c["agenda_dos_blocos"] == 4 and c["tabelas"] == 4
        assert c["total"] == 397

    def test_domingo_com_27_jogos(self, noite):
        """De 9:00 às 20:42, um a cada 27 min, de 17 provas — um domingo de dezembro cheio."""
        jogos = [(_as("09:00") + timedelta(minutes=27 * i), 100 + i % 17) for i in range(27)]
        c = leituras.custo_do_dia(jogos, noite)
        assert c["agenda_dos_blocos"] == 1, "os jogos encadeiam-se: uma corrida só"
        assert c["tabelas"] == 17
        assert c["total"] == 2638

    def test_dois_jogos_separados_por_mais_de_uma_hora_sao_dois_blocos(self):
        # o primeiro acaba às 11:40 com as fichas, o segundo arranca às 12:30 - 0:30 = 12:00
        assert leituras.blocos([_as("10:00"), _as("12:30")]) == 1
        assert leituras.blocos([_as("10:00"), _as("13:30")]) == 2
