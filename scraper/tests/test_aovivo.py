"""A ronda ao vivo escreve o minuto do jogo na agenda — e apaga-o quando o jogo fecha.

A lista de jogos dizia só "AO VIVO", e saber se o jogo ia no início ou no fim é o que
decide se vale a pena entrar. A ficha já vem no mesmo pedido, portanto não há pedidos
extra: o que há é o risco de a marca ficar lá depois do apito, e é isso que estes testes
guardam. A fonte é falsa de propósito — o que está em teste é o que se escreve na agenda,
não o parser, que tem os seus testes em `test_jogo.py`.
"""

import json
import pathlib
import types
from argparse import Namespace
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from hoquei import cli
from hoquei.modelos import FichaJogo

ID = 9999
COMP = 450

#: O instante em que estes testes vivem — uma quinta-feira às 19:30 em Lisboa.
#:
#: **Fixo, e não `datetime.now()`.** As corridas agendadas das 23:38 e 00:06 UTC falharam
#: duas noites seguidas, 06/10 e 07/10/2026, e nenhuma delas por culpa do código: o `_jogo`
#: abaixo datava o jogo de **hoje** e dava-lhe a hora de `agora - N horas`, o que depois da
#: meia-noite punha o jogo vinte horas no futuro em vez de quatro no passado. Com a hora
#: fixa, o que o teste constrói e o que o código lê concordam a qualquer hora do dia.
AGORA = datetime(2026, 10, 8, 19, 30, tzinfo=ZoneInfo("Europe/Lisbon"))


@pytest.fixture(autouse=True)
def _relogio_parado(monkeypatch):
    """Todos os testes deste ficheiro correm no mesmo instante."""
    monkeypatch.setattr(cli, "_agora", lambda: AGORA)


class _FonteFalsa:
    """Devolve sempre a mesma página; o `cli.ficha` está trocado por um duplo."""

    def __init__(self, *_, **__):
        # os mesmos contadores da `Fonte` a sério: o comando publica-os no `meta.json`, e um
        # duplo que não os tenha faz o comando rebentar em vez de o teste falhar com sentido
        self.pedidos = 0
        self.falhados = 0
        self.por_tipo = {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def jogo(self, id_jogo: int):
        self.pedidos += 1
        return types.SimpleNamespace(html="")

    def seccion(self, *_, **__):
        # a classificação não interessa aqui; o comando apanha a excepção e segue
        raise RuntimeError("sem classificação no teste")


def _agenda(tmp_path: pathlib.Path) -> pathlib.Path:
    """Um jogo que começou há dez minutos, para cair na janela da ronda."""
    agora = AGORA
    inicio = (agora - timedelta(minutes=10)).strftime("%H:%M")
    (tmp_path / "match").mkdir(parents=True, exist_ok=True)
    (tmp_path / "meta.json").write_text(json.dumps({"generated_at": "2026-10-04T00:00:00+00:00"}))
    (tmp_path / "agenda.json").write_text(
        json.dumps({"jogos": [{
            "id": ID, "data": agora.date().isoformat(), "hora": inicio,
            "casa": "A", "fora": "B", "gc": None, "gf": None,
            "recinto": None, "comp": COMP, "prova": "P", "cat": "SUB-15",
        }]})
    )
    return tmp_path


def _args(tmp_path: pathlib.Path, **extra) -> Namespace:
    base = dict(destino=str(tmp_path), tenant="aplisboa", janela=3, antes=25,
                todos=False, id_temp=5, ronda=1, cada_atraso=10, atraso_max=8.0)
    return Namespace(**{**base, **extra})


def _ficha(estado: str | None, periodo: str | None, relogio: str | None,
           situacao: str | None, gc: int, gf: int) -> FichaJogo:
    return FichaJogo(
        id=ID, competicao="P", casa="A", fora="B", golos_casa=gc, golos_fora=gf,
        estado=estado, data=AGORA.date(), hora=time(11, 0), recinto=None,
        situacao=situacao, periodo=periodo, relogio=relogio,
    )


def _correr(tmp_path: pathlib.Path, fx: FichaJogo, monkeypatch) -> dict:
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha", lambda _html, _id: fx)
    args = _args(tmp_path)
    assert cli.comando_aovivo(args) == 0
    return json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]


def test_jogo_a_decorrer_leva_fase_e_relogio_para_a_agenda(tmp_path, monkeypatch):
    j = _correr(tmp_path, _ficha(None, "2ª Parte", "7:42", "2ª Parte (7:42)", 2, 1),
                monkeypatch)
    assert j["ao_vivo"] is True
    assert (j["periodo"], j["relogio"]) == ("2ª Parte", "7:42")
    assert j["situacao"] == "2ª Parte (7:42)"
    assert (j["gc"], j["gf"]) == (2, 1)


def test_ao_intervalo_nao_ha_relogio_mas_ha_situacao(tmp_path, monkeypatch):
    """Ao intervalo a fonte não dá relógio — e era aí que a app não dizia nada."""
    j = _correr(tmp_path, _ficha(None, "Intervalo", None, "Intervalo", 2, 1), monkeypatch)
    assert j["situacao"] == "Intervalo"
    assert "relogio" not in j


def test_o_apito_final_apaga_a_marca_e_o_minuto(tmp_path, monkeypatch):
    """O pior resultado possível é um jogo acabado que fica com o relógio a correr."""
    _correr(tmp_path, _ficha(None, "2ª Parte", "7:42", "2ª Parte (7:42)", 2, 1), monkeypatch)
    j = _correr(tmp_path, _ficha("Jogo Terminado", None, None, "Jogo Terminado", 3, 1),
                monkeypatch)
    for chave in ("ao_vivo", "periodo", "relogio", "situacao"):
        assert chave not in j, f"{chave} ficou na agenda depois do apito final"
    assert (j["gc"], j["gf"]) == (3, 1)


def test_uma_ronda_e_um_pedido_por_jogo(tmp_path, monkeypatch):
    """Isto corre contra o servidor de uma federação: um jogo, um pedido."""
    fontes: list[_FonteFalsa] = []

    class Espia(_FonteFalsa):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            fontes.append(self)

    monkeypatch.setattr(cli, "Fonte", Espia)
    monkeypatch.setattr(cli, "ficha",
                        lambda _h, _i: _ficha(None, "1ª Parte", "3:10", "1ª Parte (3:10)", 0, 0))
    args = _args(tmp_path)
    assert cli.comando_aovivo(args) == 0
    assert [f.pedidos for f in fontes] == [1]


@pytest.fixture(autouse=True)
def arvore(tmp_path):
    """A árvore publicada que a ronda lê e reescreve."""
    _agenda(tmp_path)


def test_ronda_completa_nao_publica_parcial_como_final():
    """O bug de 04/10 às 16:26, fixado onde ele nasceu.

    A ronda completa monta a agenda a partir da página de **calendário**, que durante um
    jogo mostra o resultado corrente sem dizer que ainda está a contar. Apanhou o
    Lourinhã–Stuart ao minuto 1, leu 0–0, e a app mostrou "terminado 0–0" o resto do dia.
    O jogo acabou 9–1.
    """
    from hoquei.cli import _marcar_em_curso

    entrada = {"id": 9616, "gc": 0, "gf": 0}
    _marcar_em_curso(entrada, {"situacao": "1ª Parte (19:00)", "periodo": "1ª Parte",
                               "relogio": "19:00"})
    assert entrada["ao_vivo"] is True
    assert entrada["relogio"] == "19:00"

    _marcar_em_curso(entrada, {"situacao": "Jogo Terminado"})
    for chave in ("ao_vivo", "periodo", "relogio", "situacao"):
        assert chave not in entrada


def test_um_jogo_por_comecar_nao_e_marcado_a_decorrer():
    """A ronda ao vivo vai buscar a ficha 25 min antes, e aí ainda não há jogo nenhum."""
    from hoquei.cli import _marcar_em_curso

    entrada = {"id": 1}
    for situacao in (None, "Jogo sem começar", "Jogo não iniciado", "Jogo Adiado"):
        _marcar_em_curso(entrada, {"situacao": situacao})
        assert "ao_vivo" not in entrada, situacao


def test_proxima_hora_ignora_ontem_e_o_que_ja_passou():
    from hoquei.cli import _proxima_hora
    from datetime import datetime

    agenda = [
        {"data": "2026-10-05", "hora": "09:00"},
        {"data": "2026-10-04", "hora": "10:00"},
        {"data": "2026-10-04", "hora": "16:30"},
        {"data": "2026-10-04", "hora": "18:00"},
    ]
    agora = datetime(2026, 10, 4, 11, 0)
    assert _proxima_hora(agenda, "2026-10-04", agora) == "16:30"
    assert _proxima_hora(agenda, "2026-10-04", datetime(2026, 10, 4, 19, 0)) is None


def test_a_janela_nao_se_parte_a_meia_noite(tmp_path, monkeypatch):
    """Um jogo a decorrer às 23:41 não pode desaparecer da ronda.

    A janela era comparada como texto `"HH:MM"`: às 23:41 o limite de cima — hora mais 25
    minutos — dava `"00:06"`, e `"23:31" <= "00:06"` é falso. O jogo caía fora da ronda no
    momento em que ainda estava a ser jogado. Só se via entre as 23:35 e a meia-noite, que
    é precisamente quando ninguém está a olhar.
    """
    # 23:41 do dia 9, que é o instante em que o defeito aparecia. Fixa-se pelo `_agora`,
    # como todos os outros: a subclasse de `datetime` que estava aqui deixou de ter efeito
    # quando o relógio passou a ser injectável, e um teste que já não testa nada é pior do
    # que não haver teste.
    quase_meia_noite = datetime(2026, 10, 9, 23, 41, tzinfo=ZoneInfo("Europe/Lisbon"))
    monkeypatch.setattr(cli, "_agora", lambda: quase_meia_noite)
    (tmp_path / "match").mkdir(parents=True, exist_ok=True)
    (tmp_path / "meta.json").write_text(json.dumps({"generated_at": "2026-10-09T00:00:00+00:00"}))
    (tmp_path / "agenda.json").write_text(json.dumps({"jogos": [{
        "id": ID, "data": "2026-10-09", "hora": "23:31",
        "casa": "A", "fora": "B", "gc": None, "gf": None,
        "recinto": None, "comp": COMP, "prova": "P", "cat": "SUB-15",
    }]}))

    j = _correr(tmp_path, _ficha(None, "1ª Parte", "4:12", "1ª Parte (4:12)", 1, 0), monkeypatch)
    assert j["ao_vivo"] is True, "o jogo das 23:31 saiu da ronda às 23:41"
    assert j["relogio"] == "4:12"


# ─── a recolha dos que escaparam ────────────────────────────────────────────────────────
#
# A 05/10 o `dados.yml` perdeu as corridas das 14h e das 16h e este ciclo não esteve de pé
# entre as 12h30 e as 17h50. O A STUART HCM–PAREDE FC A das 15h30 ficou sem resultado na app
# até à noite — a fonte tinha-o, e tinha-o na página de calendário. A janela de três horas
# serve para decidir quem seguir ao vivo; não pode ser também quem desistimos de ir buscar.


def _agenda_com(tmp_path: pathlib.Path, *jogos: dict) -> None:
    (tmp_path / "match").mkdir(parents=True, exist_ok=True)
    (tmp_path / "meta.json").write_text(json.dumps({"generated_at": "2026-10-04T00:00:00+00:00"}))
    (tmp_path / "agenda.json").write_text(json.dumps({"jogos": list(jogos)}))


def _jogo(horas_atras: float, **extra) -> dict:
    """Um jogo que começou há `horas_atras`, com a data e a hora a concordarem entre si."""
    quando = AGORA - timedelta(hours=horas_atras)
    return {
        "id": extra.pop("id", ID),
        "data": quando.date().isoformat(),
        "hora": quando.strftime("%H:%M"),
        "casa": "A", "fora": "B", "gc": None, "gf": None,
        "recinto": None, "comp": COMP, "prova": "P", "cat": "SUB-13",
        **extra,
    }


def test_um_jogo_de_ha_quatro_horas_sem_resultado_e_ido_buscar(tmp_path, monkeypatch):
    """Fora da janela de três horas, mas sem resultado: escapou-nos, não é irrelevante."""
    _agenda_com(tmp_path, _jogo(4))
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha",
                        lambda _h, _i: _ficha("Jogo Terminado", None, None, "Jogo Terminado", 0, 3))
    assert cli.comando_aovivo(_args(tmp_path)) == 0
    j = json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]
    assert (j["gc"], j["gf"]) == (0, 3)


def test_um_jogo_de_ha_quatro_horas_com_resultado_fica_em_paz(tmp_path, monkeypatch):
    """A recolha é para quem ficou sem resultado. O resto não se volta a pedir."""
    _agenda_com(tmp_path, _jogo(4, gc=2, gf=2))
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: pytest.fail("não devia ter sido pedido"))
    assert cli.comando_aovivo(_args(tmp_path)) == 0


def test_a_marca_de_ao_vivo_presa_horas_depois_e_reconciliada(tmp_path, monkeypatch):
    """O HC VASCO GAMA das 12h estava "2ª Parte (3:41)" às 19h37, sete horas depois.

    Tem resultado, logo a regra do "sem resultado" não o apanha — mas um jogo que diz estar
    a decorrer muito depois da janela é, ele próprio, o sinal de que alguém perdeu o apito
    final.
    """
    _agenda_com(tmp_path, _jogo(7, gc=3, gf=2, ao_vivo=True, periodo="2ª Parte",
                                relogio="3:41", situacao="2ª Parte (3:41)"))
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha",
                        lambda _h, _i: _ficha("Jogo Terminado", None, None, "Jogo Terminado", 5, 2))
    assert cli.comando_aovivo(_args(tmp_path)) == 0
    j = json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]
    assert (j["gc"], j["gf"]) == (5, 2)
    for chave in ("ao_vivo", "periodo", "relogio", "situacao"):
        assert chave not in j, f"{chave} ficou preso na agenda"


def test_um_jogo_adiado_nao_se_pergunta_para_sempre(tmp_path, monkeypatch):
    """Sem este limite, um jogo que nunca teve resultado era um pedido de 5 em 5 minutos
    contra o servidor da associação até à meia-noite."""
    _agenda_com(tmp_path, _jogo(9))
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: pytest.fail("não devia ter sido pedido"))
    assert cli.comando_aovivo(_args(tmp_path)) == 0


def test_a_recolha_nao_acontece_em_todas_as_rondas(tmp_path, monkeypatch):
    """De 30 em 30 segundos seria um pedido por ronda por jogo em atraso. De 5 em 5 minutos."""
    _agenda_com(tmp_path, _jogo(4))
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: pytest.fail("não devia ter sido pedido"))
    assert cli.comando_aovivo(_args(tmp_path, ronda=4)) == 0


def test_um_jogo_dentro_da_janela_nao_e_pedido_duas_vezes(tmp_path, monkeypatch):
    """A ronda normal e a recolha não se podem sobrepor: um jogo, um pedido."""
    fontes: list[_FonteFalsa] = []

    class Espia(_FonteFalsa):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            fontes.append(self)

    _agenda_com(tmp_path, _jogo(0.2))
    monkeypatch.setattr(cli, "Fonte", Espia)
    monkeypatch.setattr(cli, "ficha",
                        lambda _h, _i: _ficha(None, "1ª Parte", "3:10", "1ª Parte (3:10)", 1, 0))
    assert cli.comando_aovivo(_args(tmp_path)) == 0
    assert [f.pedidos for f in fontes] == [1]


def test_a_recolha_nao_se_confunde_depois_da_meia_noite(tmp_path, monkeypatch):
    """A hora exacta a que a CI falhou duas noites seguidas: 00:38 em Lisboa.

    Este teste existe por causa de um erro **no teste** e não no código. O `_jogo` datava o
    jogo de hoje e dava-lhe a hora de `agora - N horas`; depois da meia-noite isso construía
    um jogo marcado para hoje às 20:38, vinte horas no futuro, e o `em_atraso` ignorava-o com
    razão. As corridas agendadas das 23:38 e 00:06 UTC falharam a 06/10 e a 07/10/2026, e o
    dono recebeu um email de cada vez a dizer que a Action tinha falhado.

    O que se guarda aqui são as duas metades da verdade:

    1. um jogo de **ontem** às 20:38, sem resultado, **não** é perseguido por este ciclo —
       quem fecha o dia é a ronda das 00:30 do `dados.yml`, que raspa tudo de novo;
    2. um jogo de **hoje** que já começou continua a ser apanhado, mesmo às 00:38.
    """
    meia_noite_passada = datetime(2026, 10, 8, 0, 38, tzinfo=ZoneInfo("Europe/Lisbon"))
    monkeypatch.setattr(cli, "_agora", lambda: meia_noite_passada)

    # 1. ontem às 20:38, sem resultado: fica para a ronda que fecha o dia
    _agenda_com(tmp_path, {
        "id": ID, "data": "2026-10-07", "hora": "20:38",
        "casa": "A", "fora": "B", "gc": None, "gf": None,
        "recinto": None, "comp": COMP, "prova": "P", "cat": "SUB-13",
    })
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: pytest.fail("não devia pedir jogos de ontem"))
    assert cli.comando_aovivo(_args(tmp_path)) == 0

    # 2. hoje às 00:10, meia hora antes: esse é da ronda de agora
    _agenda_com(tmp_path, {
        "id": ID, "data": "2026-10-08", "hora": "00:10",
        "casa": "A", "fora": "B", "gc": None, "gf": None,
        "recinto": None, "comp": COMP, "prova": "P", "cat": "SUB-13",
    })
    monkeypatch.setattr(cli, "ficha",
                        lambda _h, _i: _ficha("Jogo Terminado", None, None, "Jogo Terminado", 4, 1))
    assert cli.comando_aovivo(_args(tmp_path)) == 0
    j = json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]
    assert (j["gc"], j["gf"]) == (4, 1)


# ─── a tabela calculada durante uma jornada ─────────────────────────────────────────────
#
# A 10/10 são 36 jogos num sábado, cinco escalões, e dois deles — Escolares e Benjamins — não
# têm tabela publicada pela fonte: a que a app mostra é a nossa. Estes testes guardam o que
# acontece a essa tabela enquanto os jogos fecham, que é o caminho novo desta semana.


class _FonteContadora(_FonteFalsa):
    """Conta os pedidos à página de classificação, e falha-os como a fonte falharia."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        type(self).tabelas_pedidas = 0

    def seccao(self, *_, **__):
        type(self).tabelas_pedidas += 1
        raise RuntimeError("a fonte não respondeu")


def _comp(tmp_path: pathlib.Path, nome: str, publicada: list, jogos: list) -> pathlib.Path:
    (tmp_path / "comp").mkdir(parents=True, exist_ok=True)
    alvo = tmp_path / "comp" / f"{COMP}.json"
    alvo.write_text(json.dumps({
        "competicao": {"id": COMP, "nome": nome, "categoria": "BENJAMINS"},
        "equipas": [], "jogos": jogos, "classificacao": publicada,
    }))
    return alvo


def test_a_tabela_calculada_acompanha_o_jogo_que_fecha(tmp_path, monkeypatch):
    """Sem isto, os jogos mostram 3-1 e a tabela fica na jornada anterior.

    E **não se pede a tabela à fonte** quando é nossa: o pedido era um pedido inútil ao
    servidor da federação por cada jogo que fecha.

    A prova aqui é um campeonato regional e não um Encontro Distrital, e isso mudou a
    10/10/2026: os Escolares e os Benjamins deixaram de ter tabela de pontos — a deles é a do
    Mérito. Ver `vale_calcular`.
    """
    jogo = _jogo(0.2)
    _agenda_com(tmp_path, jogo)
    alvo = _comp(
        tmp_path,
        "CAMP. REG. SUB-13 - 1ª FASE - SERIE A",
        [],
        [{"id": ID, "casa": "A", "fora": "B", "golos_casa": None, "golos_fora": None,
          "grupo": None, "data": jogo["data"], "hora": jogo["hora"]},
         {"id": 1, "casa": "A", "fora": "C", "golos_casa": 2, "golos_fora": 2,
          "grupo": None, "data": "2026-10-01", "hora": "10:00"}],
    )
    monkeypatch.setattr(cli, "Fonte", _FonteContadora)
    monkeypatch.setattr(cli, "ficha",
                        lambda _h, _i: _ficha("Jogo Terminado", None, None, "Jogo Terminado", 7, 1))
    assert cli.comando_aovivo(_args(tmp_path)) == 0

    d = json.loads(alvo.read_text())
    linhas = {l["equipa"]: l for l in d["classificacao_calculada"][0]["linhas"]}
    assert linhas["A"]["pontos"] == 4, "a vitória de agora não entrou na tabela"
    assert linhas["A"]["golos_marcados"] == 9
    assert linhas["B"]["jogos"] == 1
    assert _FonteContadora.tabelas_pedidas == 0, "pediu à fonte uma tabela que ela não tem"


def test_a_tabela_da_fonte_falhar_nao_salta_a_competicao(tmp_path, monkeypatch):
    """O `continue` que estava aqui deixava a tabela calculada presa na jornada anterior.

    E a tabela publicada que já tínhamos **não** se perde quando o pedido falha: ficar sem
    tabela é pior do que ficar com a da ronda anterior.
    """
    jogo = _jogo(0.2)
    _agenda_com(tmp_path, jogo)
    publicada = [{"nome": None, "linhas": [{"equipa": "A", "pontos": 3}]}]
    alvo = _comp(
        tmp_path, "CAMP. REG. SUB-13 - 1ª FASE - SERIE A", publicada,
        [{"id": ID, "casa": "A", "fora": "B", "golos_casa": None, "golos_fora": None,
          "grupo": None, "data": jogo["data"], "hora": jogo["hora"]}],
    )
    monkeypatch.setattr(cli, "Fonte", _FonteContadora)
    monkeypatch.setattr(cli, "ficha",
                        lambda _h, _i: _ficha("Jogo Terminado", None, None, "Jogo Terminado", 1, 0))
    assert cli.comando_aovivo(_args(tmp_path)) == 0

    d = json.loads(alvo.read_text())
    assert _FonteContadora.tabelas_pedidas == 1, "aqui a tabela é da fonte e tem de ser pedida"
    assert d["classificacao"] == publicada, "perdeu a tabela publicada por o pedido ter falhado"
    # o resultado do jogo chegou ao ficheiro da competição, que é o que alimenta a tabela
    assert [(j["golos_casa"], j["golos_fora"]) for j in d["jogos"]] == [(1, 0)]


class _FonteComTabela(_FonteContadora):
    """Conta os pedidos à classificação e responde com a página gravada."""

    def seccao(self, *_, **__):
        from conftest import _ler
        type(self).tabelas_pedidas += 1
        return types.SimpleNamespace(html=_ler("apl-classificacao-432.html"))


class TestATabelaSoDepoisDoUltimoJogoDaProva:
    """**A5** (17/12/2026): a tabela da fonte pede-se quando acaba o último jogo da prova nesse dia,
    e não a cada jogo que fecha — ver `leituras.tabela_agora`."""

    NOME = "CAMP. REG. SUB-13 - 1ª FASE - SERIE A"
    PUBLICADA = [{"nome": None, "linhas": [{"equipa": "A", "pontos": 3}]}]

    def _preparar(self, tmp_path, outro_estado):
        jogo, outro = _jogo(0.2), _jogo(-2.0, id=8888)            # o outro é daqui a duas horas
        _agenda_com(tmp_path, jogo, outro)
        if outro_estado:
            (tmp_path / "match" / "8888.json").write_text(json.dumps({"estado": outro_estado}))
        return _comp(tmp_path, self.NOME, self.PUBLICADA, [
            {"id": ID, "casa": "A", "fora": "B", "golos_casa": None, "golos_fora": None,
             "grupo": None, "data": jogo["data"], "hora": jogo["hora"]},
            {"id": 8888, "casa": "C", "fora": "D", "golos_casa": None, "golos_fora": None,
             "grupo": None, "data": outro["data"], "hora": outro["hora"]}])

    def _fechar(self, tmp_path, monkeypatch):
        monkeypatch.setattr(cli, "Fonte", _FonteComTabela)
        monkeypatch.setattr(cli, "ficha",
                            lambda _h, _i: _ficha("Jogo Terminado", None, None, "Jogo Terminado", 2, 1))
        assert cli.comando_aovivo(_args(tmp_path)) == 0

    def test_com_outro_jogo_da_prova_por_jogar_hoje_espera(self, tmp_path, monkeypatch):
        alvo = self._preparar(tmp_path, None)
        self._fechar(tmp_path, monkeypatch)
        d = json.loads(alvo.read_text())
        assert _FonteComTabela.tabelas_pedidas == 0
        assert d["classificacao"] == self.PUBLICADA
        assert cli.TABELA_DEPOIS_DO_ULTIMO not in d, "sem tabela nova não há marca"
        assert d["jogos"][0]["golos_casa"] == 2, "o resultado entra na mesma"

    def test_o_ultimo_jogo_da_prova_pede_a_tabela_uma_vez_e_marca(self, tmp_path, monkeypatch):
        alvo = self._preparar(tmp_path, "Jogo Terminado")
        self._fechar(tmp_path, monkeypatch)
        d = json.loads(alvo.read_text())
        assert _FonteComTabela.tabelas_pedidas == 1
        assert d["classificacao"] != self.PUBLICADA
        assert d[cli.TABELA_DEPOIS_DO_ULTIMO] == AGORA.date().isoformat()

    def test_um_jogo_adiado_da_mesma_prova_nao_prende_a_tabela(self, tmp_path, monkeypatch):
        self._preparar(tmp_path, "Jogo Adiado")
        self._fechar(tmp_path, monkeypatch)
        assert _FonteComTabela.tabelas_pedidas == 1

    def test_uma_tabela_que_falha_nao_marca(self, tmp_path, monkeypatch):
        """Sem a marca, a ronda da noite pede-a — é a rede desta regra."""
        alvo = self._preparar(tmp_path, "Jogo Terminado")
        monkeypatch.setattr(cli, "Fonte", _FonteContadora)
        monkeypatch.setattr(cli, "ficha",
                            lambda _h, _i: _ficha("Jogo Terminado", None, None, "Jogo Terminado", 2, 1))
        assert cli.comando_aovivo(_args(tmp_path)) == 0
        assert _FonteContadora.tabelas_pedidas == 1
        assert cli.TABELA_DEPOIS_DO_ULTIMO not in json.loads(alvo.read_text())


class TestContextoDaFicha:
    """
    O escalão, a série e a jornada numa ficha criada **por esta ronda** (08/10/2026).

    O dono abriu a ficha de um jogo a decorrer e não encontrou o separador da classificação
    nem o escalão. A causa não era a app: a ficha de um jogo só nasce quando a mesa lança a
    convocatória, à hora do jogo, logo é a ronda ao vivo que a cria — e ela não tinha nada
    para preservar. Sem `competicao_id` a app não sabe que competição carregar.
    """

    def _entrada(self, **extra):
        return {"id": ID, "comp": COMP, "cat": "SUB-17", "grupo_id": "sub-17--camp-reg",
                "grupo_nome": "CAMP. REG. SUB-17 - 1ª FASE", "serie": "E", **extra}

    def test_uma_ficha_nova_recebe_o_contexto_da_agenda(self, tmp_path):
        c = cli._contexto_da_ficha(self._entrada(), {}, tmp_path)
        assert c["competicao_id"] == COMP
        assert c["categoria"] == "SUB-17"
        assert c["serie"] == "E"
        assert c["grupo_nome"].startswith("CAMP. REG.")

    def test_o_que_a_ronda_completa_escreveu_manda(self, tmp_path):
        """Ela viu a prova inteira; a agenda é um resumo."""
        antigo = {"competicao_id": 999, "categoria": "SUB-19", "serie": "A",
                  "grupo_id": "x", "grupo_nome": "y", "jornada": "3ª JORNADA"}
        c = cli._contexto_da_ficha(self._entrada(), antigo, tmp_path)
        assert c["competicao_id"] == 999
        assert c["categoria"] == "SUB-19"
        assert c["jornada"] == "3ª JORNADA"

    def test_a_jornada_vem_do_ficheiro_da_competicao(self, tmp_path):
        (tmp_path / "comp").mkdir()
        (tmp_path / "comp" / f"{COMP}.json").write_text(json.dumps(
            {"jogos": [{"id": ID, "jornada": "5ª JORNADA"}, {"id": 1, "jornada": "1ª"}]}))
        c = cli._contexto_da_ficha(self._entrada(), {}, tmp_path)
        assert c["jornada"] == "5ª JORNADA"

    def test_sem_ficheiro_da_competicao_nao_estoura(self, tmp_path):
        assert cli._contexto_da_ficha(self._entrada(), {}, tmp_path)["jornada"] is None

    def test_uma_agenda_sem_contexto_da_null_e_nao_rebenta(self, tmp_path):
        c = cli._contexto_da_ficha({"id": ID}, {}, tmp_path)
        assert c["competicao_id"] is None and c["categoria"] is None


# ─── o id da época não se vai perguntar à fonte ─────────────────────────────────

def test_a_epoca_le_se_do_disco_e_nao_custa_um_pedido(tmp_path):
    """96 pedidos num sábado só para confirmar um número que muda uma vez por ano.

    Medido a 10/10/2026, com 36 jogos: a ronda ao vivo pedia a lista de competições sempre
    que um jogo fechava. O comentário ao lado da linha já dizia que não devia.
    """
    (tmp_path / "competitions.json").write_text(
        json.dumps({"temporada": 5, "competicoes": []}), encoding="utf-8")
    assert cli._temporada_em_disco(tmp_path) == 5


def test_sem_ficheiro_devolve_none_para_quem_chama_perguntar_a_fonte(tmp_path):
    """**Nunca adivinhar.** Uma época errada raspa a época errada, e isso é muito pior do
    que um pedido a mais — por isso o caminho de recurso continua a ser perguntar."""
    assert cli._temporada_em_disco(tmp_path) is None


def test_um_ficheiro_estragado_tambem_devolve_none(tmp_path):
    (tmp_path / "competitions.json").write_text("{ isto não é json", encoding="utf-8")
    assert cli._temporada_em_disco(tmp_path) is None


def test_um_campo_que_nao_e_numero_nao_passa(tmp_path):
    """A fonte já devolveu 200 com a página errada; um `temporada` em texto não entra."""
    for valor in ('"5"', "null", "[]"):
        (tmp_path / "competitions.json").write_text(
            '{"temporada": %s}' % valor, encoding="utf-8")
        assert cli._temporada_em_disco(tmp_path) is None, valor


def test_a_ronda_ao_vivo_fecha_um_jogo_sem_pedir_a_lista_de_competicoes(tmp_path, monkeypatch):
    """A prova do fim ao fim: um jogo que fecha e **zero** pedidos à lista de competições."""
    jogo = _jogo(0.2)
    _agenda_com(tmp_path, jogo)
    (tmp_path / "competitions.json").write_text(
        json.dumps({"temporada": 5, "competicoes": []}), encoding="utf-8")
    _comp(
        tmp_path,
        "CAMP. REG. SUB-13 - 1ª FASE - SERIE A",
        [],
        [{"id": ID, "casa": "A", "fora": "B", "golos_casa": None, "golos_fora": None,
          "grupo": None, "data": jogo["data"], "hora": jogo["hora"]}],
    )
    monkeypatch.setattr(cli, "Fonte", _FonteContadora)
    monkeypatch.setattr(cli, "ficha",
                        lambda _h, _i: _ficha("Jogo Terminado", None, None, "Jogo Terminado", 3, 1))
    monkeypatch.setattr(cli, "_temporada_corrente",
                        lambda _f: pytest.fail("foi pedir a época à fonte, com ela em disco"))

    # **`id_temp=None` de propósito.** O `_args` põe lá 5 por omissão, e com ele a linha que
    # este teste existe para cobrir nunca é executada — foi assim que escrevi um teste vazio
    # à primeira. É também o que acontece a sério: o `aovivo.sh` não passa `--id-temp`.
    assert cli.comando_aovivo(_args(tmp_path, id_temp=None)) == 0


def test_uma_ficha_sem_equipas_fica_com_os_nomes_do_calendario(tmp_path, monkeypatch):
    """O jogo 9521, a 31/10/2026: a fonte serviu a convocatória sem equipas nenhumas.

    Publicada assim, a ficha de jogo mostrava dois círculos sem nome, e tocar num deles dava
    "página não encontrada" — o endereço da equipa sai do nome.
    """
    fx = _ficha("Jogo sem começar", None, None, "Jogo sem começar", 0, 0)
    fx.casa = fx.fora = ""
    _correr(_agenda(tmp_path), fx, monkeypatch)
    publicada = json.loads((tmp_path / "match" / f"{ID}.json").read_text())
    assert (publicada["casa"], publicada["fora"]) == ("A", "B")


def test_os_nomes_da_ficha_mandam_sobre_os_do_calendario():
    dados = {"casa": "PAREDE FC", "fora": ""}
    cli._nomes_do_calendario(dados, "PAREDE FC A", "FSE/AJ SALESIANA")
    assert dados == {"casa": "PAREDE FC", "fora": "FSE/AJ SALESIANA"}


SUSPENDIDO = "Jogo Terminado (Jogo Suspendido)"


def test_um_jogo_terminado_e_suspendido_nao_esta_a_decorrer():
    """A 31/10/2026 a APL escreveu isto num sub-15 acabado, e ele ficou "ao vivo" até à noite."""
    from hoquei.cli import _marcar_em_curso
    from hoquei.modelos import em_curso

    assert not em_curso(SUSPENDIDO)
    entrada = {"id": 9604, "gc": 6, "gf": 1, "ao_vivo": True, "periodo": SUSPENDIDO,
               "situacao": SUSPENDIDO}
    _marcar_em_curso(entrada, {"situacao": SUSPENDIDO})
    for chave in ("ao_vivo", "periodo", "situacao"):
        assert chave not in entrada


def test_a_marca_presa_apaga_se_mesmo_com_a_ficha_igual(tmp_path, monkeypatch):
    """A ronda ao vivo só mexia na marca quando a ficha mudava — e a de 31/10 não mudava.

    Fora da janela de três horas, como o jogo das 15:45 às 21:51: é a recolha dos atrasados
    que o vai buscar, por ter a marca acesa. Depois desta ronda já não tem razão para voltar.
    """
    fx = _ficha("Jogo Terminado", None, None, SUSPENDIDO, 6, 1)
    _agenda_com(tmp_path, _jogo(4))
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: fx)
    # a primeira ronda grava a ficha; depois põe-se a agenda como estava em produção
    assert cli.comando_aovivo(_args(tmp_path)) == 0
    agenda_f = tmp_path / "agenda.json"
    agenda = json.loads(agenda_f.read_text())
    agenda["jogos"][0].update(ao_vivo=True, situacao=SUSPENDIDO, periodo=SUSPENDIDO)
    agenda_f.write_text(json.dumps(agenda))
    ficha_antes = (tmp_path / "match" / f"{ID}.json").read_text()

    assert cli.comando_aovivo(_args(tmp_path)) == 0
    assert (tmp_path / "match" / f"{ID}.json").read_text() == ficha_antes
    j = json.loads(agenda_f.read_text())["jogos"][0]
    assert "ao_vivo" not in j
    assert (j["gc"], j["gf"]) == (6, 1)


def _encontros(tmp_path: pathlib.Path) -> None:
    agenda = json.loads((tmp_path / "agenda.json").read_text())
    agenda["jogos"][0]["prova"] = "ENCONTROS DISTRITAIS BENJAMINS - 1ª FASE NIVEL I - SERIE A"
    (tmp_path / "agenda.json").write_text(json.dumps(agenda))


def test_a_grelha_ao_vivo_vai_ao_registo_nos_encontros(tmp_path, monkeypatch, capsys):
    """S22, 09/11/2026: a mesma página, zero pedidos a mais, uma linha por jogo e por ronda."""
    _agenda(tmp_path)
    _encontros(tmp_path)
    fx = _ficha(None, "3ª Parte", "4:10", "3ª Parte (4:10)", 2, 1)
    _correr(tmp_path, fx, monkeypatch)
    err = capsys.readouterr().err
    assert f"grelha #{ID} 3ª Parte 4:10 boletim=" in err


def test_a_grelha_ao_vivo_fica_de_fora_nos_outros_escaloes(tmp_path, monkeypatch, capsys):
    _agenda(tmp_path)
    _correr(tmp_path, _ficha(None, "2ª Parte", "7:42", "2ª Parte (7:42)", 2, 1), monkeypatch)
    assert "grelha #" not in capsys.readouterr().err


def test_a_grelha_ao_vivo_nunca_deita_abaixo_a_ronda(tmp_path, monkeypatch, capsys):
    _agenda(tmp_path)
    _encontros(tmp_path)

    def rebenta(_html):
        raise ValueError("boletim estranho")

    monkeypatch.setattr(cli, "resumo_ao_vivo", rebenta)
    j = _correr(tmp_path, _ficha(None, "1ª Parte", "6:00", "1ª Parte (6:00)", 0, 0), monkeypatch)
    assert j["ao_vivo"] is True
    assert "erro=ValueError" in capsys.readouterr().err


# ─── os marcadores com o jogo que fecha (sugestão #49, 14/11/2026) ─────────────────────────


def _ficha_em_disco(tmp_path: pathlib.Path, jogo_id: int, equipa: str, nome: str, golos: int) -> None:
    (tmp_path / "match" / f"{jogo_id}.json").write_text(json.dumps({
        "id": jogo_id, "estado": "Jogo Terminado",
        "equipas": [{"nome": equipa, "jogadores": [{"nome": nome, "numero": "7", "golos": golos}]}],
    }))


def test_os_marcadores_entram_com_o_jogo_que_fecha_sem_pedir_nada(tmp_path, monkeypatch):
    """O quadro só se refazia na ronda completa, e a 14/11 ela ficou quatro horas sem correr.

    O jogo que fecha agora entra nos marcadores com a ficha que o ciclo acabou de guardar, ao
    lado do jogo de outro dia que já estava em disco. Um jogo ainda a decorrer na mesma prova
    não conta, como na tabela. E nenhum pedido a mais à fonte.
    """
    jogo = _jogo(0.2)
    _agenda_com(tmp_path, jogo)
    _comp(
        tmp_path,
        "CAMP. REG. SUB-13 - 1ª FASE - SERIE B",
        [],
        [{"id": ID, "casa": "A", "fora": "B", "golos_casa": None, "golos_fora": None,
          "grupo": None, "data": jogo["data"], "hora": jogo["hora"]},
         {"id": 1, "casa": "A", "fora": "C", "golos_casa": 2, "golos_fora": 0,
          "grupo": None, "data": "2026-10-01", "hora": "10:00"},
         {"id": 2, "casa": "C", "fora": "D", "golos_casa": 1, "golos_fora": 1, "ao_vivo": True,
          "grupo": None, "data": jogo["data"], "hora": jogo["hora"]}],
    )
    _ficha_em_disco(tmp_path, 1, "A", "MARCADOR ANTIGO", 2)
    _ficha_em_disco(tmp_path, 2, "C", "A MEIO DO JOGO", 1)

    pedidos = []

    class Espia(_FonteContadora):
        def jogo(self, id_jogo):
            pedidos.append(id_jogo)
            return super().jogo(id_jogo)

    monkeypatch.setattr(cli, "Fonte", Espia)
    monkeypatch.setattr(cli, "ficha",
                        lambda _h, _i: _ficha("Jogo Terminado", None, None, "Jogo Terminado", 3, 1))
    assert cli.comando_aovivo(_args(tmp_path)) == 0

    quadro = json.loads((tmp_path / "scorers" / f"{COMP}.json").read_text())
    assert quadro["jogos_considerados"] == 2, "o jogo que fechou agora não entrou"
    nomes = {j["nome"] for j in quadro["jogadores"]}
    assert "MARCADOR ANTIGO" in nomes
    assert "A MEIO DO JOGO" not in nomes, "um jogo a decorrer entrou nos marcadores"
    assert pedidos == [ID], "os marcadores pediram alguma coisa à fonte"
    assert Espia.tabelas_pedidas == 0


def test_sem_fichas_em_disco_os_marcadores_ficam_como_estavam(tmp_path):
    (tmp_path / "match").mkdir(parents=True, exist_ok=True)
    assert cli._marcadores_do_disco(tmp_path, COMP, [{"id": 5, "golos_casa": 1, "golos_fora": 0}]) is None
    assert not (tmp_path / "scorers").exists()


class TestSoOsJogosEscolhidos:
    """O piloto ao vivo do site de testes (05/12/2026) segue só os jogos que o dono escolhe."""

    def _fonte(self, monkeypatch):
        feitas = []

        class Contada(_FonteFalsa):
            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                feitas.append(k)
        monkeypatch.setattr(cli, "Fonte", Contada)
        monkeypatch.setattr(cli, "ficha",
                            lambda _h, _i: _ficha(None, "1ª Parte", "3:00", "1ª Parte (3:00)", 0, 0))
        return feitas

    def test_um_jogo_fora_da_lista_nao_custa_um_pedido(self, tmp_path, monkeypatch, capsys):
        self._fonte(monkeypatch)
        _agenda(tmp_path)
        assert cli.comando_aovivo(_args(tmp_path, so_jogos="1")) == 0
        assert "a_decorrer=0" in capsys.readouterr().out
        assert json.loads((tmp_path / "agenda.json").read_text())["jogos"][0].get("ao_vivo") is None

    def test_um_jogo_da_lista_segue_se_ao_compasso_pedido(self, tmp_path, monkeypatch):
        feitas = self._fonte(monkeypatch)
        _agenda(tmp_path)
        assert cli.comando_aovivo(_args(tmp_path, so_jogos=f"1,{ID}", intervalo=2.0)) == 0
        assert feitas == [{"intervalo": 2.0, "tentativas": 1, "timeout": 10.0}]
        assert json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]["ao_vivo"] is True

    def test_sem_lista_segue_todos_ao_compasso_de_sempre(self, tmp_path, monkeypatch):
        """O ciclo de produção não passa nenhuma das duas opções, e nada muda para ele."""
        feitas = self._fonte(monkeypatch)
        _agenda(tmp_path)
        assert cli.comando_aovivo(_args(tmp_path)) == 0
        assert feitas == [{"intervalo": 1.0, "tentativas": 1, "timeout": 10.0}]


# ── O pré-jogo de 5 em 5 minutos (06/12/2026) ────────────────────────────────────────────────
#
# Antes pedia-se a ficha de 30 em 30 s desde 25 min antes da hora: ~47 fichas por jogo antes do
# apito, para apanhar uma convocatória que chega de uma vez. Ver `cli._vale_a_ficha`.

INICIO = AGORA.replace(minute=0)   # o jogo das 19:00; o AGORA é 19:30


def _guardada(estado, jogadores=(0, 0), tecnicos=0):
    def lista(n):
        return ([{"numero": str(i)} for i in range(n)]
                + [{"numero": None, "papel": "T"} for _ in range(tecnicos)])
    return {"estado": estado, "equipas": [
        {"nome": "A", "jogadores": lista(jogadores[0])},
        {"nome": "B", "jogadores": lista(jogadores[1])}]}


@pytest.mark.parametrize("estado, jogadores, minutos, ronda, pede", [
    # antes da hora: de 5 em 5 min, e só enquanto a convocatória não está completa
    (cli.SEM_COMECAR, (0, 0), -20, 1, True),
    (cli.SEM_COMECAR, (0, 0), -20, 2, False),
    (cli.SEM_COMECAR, (0, 0), -15, 11, True),
    (cli.SEM_COMECAR, (10, 4), -10, 11, True),     # uma equipa ainda sem cinco: não está completa
    (cli.SEM_COMECAR, (10, 9), -10, 11, False),    # completa: nada a ganhar até ao apito
    # da hora marcada até 15 min depois: todas as voltas, para o apito aparecer logo
    (cli.SEM_COMECAR, (10, 9), 0, 2, True),
    (cli.SEM_COMECAR, (10, 9), 15, 7, True),
    # atrasado: de novo de 5 em 5 min
    (cli.SEM_COMECAR, (10, 9), 30, 7, False),
    (cli.SEM_COMECAR, (10, 9), 30, 21, True),
    # duas horas depois ainda sem começar: continua de 5 em 5 min até a janela fechar, porque a
    # ficha em disco pode ser de antes de o ciclo cair (revisão de 06/12/2026)
    (cli.SEM_COMECAR, (10, 9), 125, 1, True),
    (cli.SEM_COMECAR, (10, 9), 125, 2, False),
    # adiado ou suspenso pela própria fonte: de 5 em 5 min, e não em todas as voltas
    ("Jogo Adiado", (10, 9), 20, 7, False),
    ("Jogo Suspendido", (10, 9), 20, 11, True),
    # a decorrer: todas as voltas, como sempre
    (None, (10, 9), 20, 7, True),
    ("Jogo Terminado", (10, 9), 80, 1, False),
])
def test_o_pre_jogo_pede_de_5_em_5_minutos_e_para_com_a_convocatoria(estado, jogadores, minutos,
                                                                      ronda, pede):
    agora = INICIO + timedelta(minutes=minutos)
    assert cli._vale_a_ficha(_guardada(estado, jogadores), INICIO, agora, ronda) is pede


def test_a_equipa_tecnica_nao_completa_a_convocatoria():
    """Três jogadores com o delegado e o treinador não são cinco em pista."""
    agora = INICIO - timedelta(minutes=10)
    assert cli._vale_a_ficha(_guardada(cli.SEM_COMECAR, (3, 3), tecnicos=2), INICIO, agora, 11)
    assert not cli._vale_a_ficha(_guardada(cli.SEM_COMECAR, (5, 5), tecnicos=2), INICIO, agora, 11)


def test_um_jogo_atrasado_que_a_volta_salta_mantem_o_ciclo_de_pe(tmp_path, monkeypatch, capsys):
    """O último jogo do dia, 20 min depois da hora e ainda por começar, não se pede nesta volta
    — mas continua aberto. Antes da revisão de 06/12/2026 saía `a_decorrer=0 por_vir=0`, e o
    ciclo desligava com o apito ainda por dar."""
    _agenda_com(tmp_path, _jogo(20 / 60))
    (tmp_path / "match" / f"{ID}.json").write_text(json.dumps(_guardada(cli.SEM_COMECAR, (10, 9))))
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: pytest.fail("não devia ter sido pedido"))
    for ronda in (2, 3, 4, 5):
        assert cli.comando_aovivo(_args(tmp_path, ronda=ronda)) == 0
    saida = capsys.readouterr().out
    assert saida.count("a_decorrer=1") == 4 and "a_decorrer=0" not in saida


def test_um_jogo_nunca_visto_pede_se_logo(tmp_path, monkeypatch):
    """Sem ficha guardada não há convocatória para avaliar: pede-se em qualquer volta."""
    assert cli._vale_a_ficha(None, INICIO, INICIO - timedelta(minutes=20), 4) is True


def test_com_a_convocatoria_completa_a_ronda_nao_pede_nada_antes_do_apito(tmp_path, monkeypatch,
                                                                         capsys):
    """O comando inteiro, e não só a regra: a ficha guardada decide, e a fonte não é tocada."""
    _agenda_com(tmp_path, _jogo(-0.25))           # começa daqui a 15 min
    (tmp_path / "match" / f"{ID}.json").write_text(json.dumps(_guardada(cli.SEM_COMECAR, (10, 9))))
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: pytest.fail("não devia ter sido pedido"))
    assert cli.comando_aovivo(_args(tmp_path, ronda=1)) == 0
    # e o ciclo sabe que há um jogo à espera do apito
    assert "a_decorrer=1" in capsys.readouterr().out


def test_um_adiado_nao_volta_pela_recolha_dos_atrasados(tmp_path, monkeypatch):
    """Às 4 h já está fora da janela; a recolha dos atrasados também o deixa em paz."""
    _agenda_com(tmp_path, _jogo(4))
    (tmp_path / "match" / f"{ID}.json").write_text(json.dumps(_guardada(cli.SEM_COMECAR, (10, 9))))
    monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: pytest.fail("não devia ter sido pedido"))
    assert cli.comando_aovivo(_args(tmp_path, ronda=1)) == 0


# ─── um jogo por começar não tem resultado, mesmo que a ficha diga "0 - 0" ────────────────
#
# A ficha de um jogo por disputar traz "0 - 0" no cabeçalho, e o parser lê-o como golos. A
# ronda ao vivo vai buscá-la 25 minutos antes do apito para apanhar a convocatória, e até
# 07/12/2026 escrevia esses zeros na agenda como resultado. Medido nos registos do ciclo ao vivo
# de sábado, 05/12/2026: nove jogos do Mérito estiveram entre 22 e 36 minutos em "Jogo sem
# começar" a ser seguidos, e a primeira ronda de cada um contou novidades e publicou — a lista
# mostrou "0 0" em jogos que ainda não tinham começado, e o relógio deixou de os ver como "sem
# resultado".

def _jogo_daqui_a(minutos: float, **extra) -> dict:
    """Um jogo que ainda não começou, dentro dos 25 minutos em que a ronda já o segue."""
    quando = AGORA + timedelta(minutes=minutos)
    return {
        "id": ID, "data": quando.date().isoformat(), "hora": quando.strftime("%H:%M"),
        "casa": "A", "fora": "B", "gc": None, "gf": None,
        "recinto": None, "comp": COMP, "prova": "P", "cat": "SUB-13", **extra,
    }


def _competicao_com(tmp_path: pathlib.Path, jogo: dict) -> pathlib.Path:
    (tmp_path / "comp").mkdir(exist_ok=True)
    alvo = tmp_path / "comp" / f"{COMP}.json"
    alvo.write_text(json.dumps({"competicao": {"nome": "P"}, "jogos": [
        {"id": jogo["id"], "golos_casa": None, "golos_fora": None}]}))
    return alvo


@pytest.mark.parametrize("situacao", ["Jogo sem começar", "Jogo não iniciado"])
def test_os_zeros_de_um_jogo_por_comecar_nao_sao_resultado(tmp_path, monkeypatch, situacao):
    jogo = _jogo_daqui_a(20)
    _agenda_com(tmp_path, jogo)
    comp = _competicao_com(tmp_path, jogo)
    j = _correr(tmp_path, _ficha(situacao, None, None, situacao, 0, 0), monkeypatch)

    assert (j["gc"], j["gf"]) == (None, None), "a agenda mostrou 0–0 antes do apito"
    assert "ao_vivo" not in j
    # a ficha publica-se na mesma: é para apanhar a convocatória que a ronda lá vai antes
    ficha = json.loads((tmp_path / "match" / f"{ID}.json").read_text())
    assert (ficha["golos_casa"], ficha["golos_fora"]) == (None, None)
    jogo_na_comp = json.loads(comp.read_text())["jogos"][0]
    assert (jogo_na_comp["golos_casa"], jogo_na_comp["golos_fora"]) == (None, None)
    assert "ao_vivo" not in jogo_na_comp


def test_com_a_ficha_verdadeira_de_um_jogo_por_disputar(tmp_path, monkeypatch, ficha_por_disputar):
    """O mesmo, com o HTML real da fonte e o parser a sério em vez do duplo."""
    class FonteComFicha(_FonteFalsa):
        def jogo(self, id_jogo):
            self.pedidos += 1
            return types.SimpleNamespace(html=ficha_por_disputar)

    _agenda_com(tmp_path, _jogo_daqui_a(20))
    monkeypatch.setattr(cli, "Fonte", FonteComFicha)
    assert cli.comando_aovivo(_args(tmp_path)) == 0
    j = json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]
    assert (j["gc"], j["gf"]) == (None, None)
    assert (tmp_path / "match" / f"{ID}.json").exists()


def test_quando_o_apito_chega_o_zero_a_zero_ja_conta(tmp_path, monkeypatch):
    """Ao minuto 1 o "0 - 0" é o resultado corrente, e tem de aparecer a decorrer."""
    _agenda_com(tmp_path, _jogo_daqui_a(20))
    _correr(tmp_path, _ficha("Jogo sem começar", None, None, "Jogo sem começar", 0, 0),
            monkeypatch)
    j = _correr(tmp_path, _ficha(None, "1ª Parte", "24:10", "1ª Parte (24:10)", 0, 0),
                monkeypatch)
    assert (j["gc"], j["gf"]) == (0, 0)
    assert j["ao_vivo"] is True



def test_o_ciclo_ao_vivo_tambem_escreve_as_tabelas_incompletas(tmp_path, monkeypatch):
    """É o ciclo que volta a pedir a tabela quando um jogo fecha — foi ele que pôs o SC TOMAR
    de volta a 08/12/2026 às 17:51. Se só a ronda completa escrevesse o campo, o aviso
    ficava até duas horas a dizer uma coisa que já não era verdade."""
    _agenda(tmp_path)
    (tmp_path / "comp").mkdir()
    (tmp_path / "comp" / f"{COMP}.json").write_text(json.dumps({
        "competicao_id": COMP, "competicao": {"id": COMP, "nome": "P"},
        "classificacao": [{"nome": None, "linhas": [{"posicao": 1, "equipa": "A"}]}],
        "jogos": [{"casa": "A", "fora": "B", "golos_casa": 2, "golos_fora": 1, "grupo": None}],
    }))
    _correr(tmp_path, _ficha(None, "2ª Parte", "7:42", "2ª Parte (7:42)", 2, 1), monkeypatch)
    meta = json.loads((tmp_path / "meta.json").read_text())
    assert meta["tabelas_incompletas"] == [{"id": COMP, "nome": "P", "faltam": ["B"]}]


class TestORegistoDoIntervalo:
    """A medição do intervalo por escalão (14/12/2026): o ciclo escreve a hora a que vê um jogo entrar
    e sair do intervalo, com a ficha que já pediu — 0 pedidos a mais."""

    def _volta(self, tmp_path, monkeypatch, periodo, situacao):
        registo = tmp_path / "medicoes" / "intervalos.jsonl"
        monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
        monkeypatch.setattr(cli, "ficha", lambda _h, _i: _ficha(None, periodo, None, situacao, 2, 1))
        assert cli.comando_aovivo(_args(tmp_path, registo_intervalos=str(registo))) == 0
        return registo

    def test_regista_a_entrada_e_a_saida_e_nada_entre_elas(self, tmp_path, monkeypatch):
        _agenda(tmp_path)
        self._volta(tmp_path, monkeypatch, "1ª Parte", "1ª Parte (0:12)")
        self._volta(tmp_path, monkeypatch, "Intervalo", "Intervalo")
        self._volta(tmp_path, monkeypatch, "Intervalo", "Intervalo")
        registo = self._volta(tmp_path, monkeypatch, "2ª Parte", "2ª Parte (24:50)")
        linhas = [json.loads(l) for l in registo.read_text().splitlines()]
        assert [l["evento"] for l in linhas] == ["entrou", "saiu"]
        assert {l["escalao"] for l in linhas} == {"SUB-15"}
        assert all(l["id"] == ID for l in linhas)

    def test_sem_a_opcao_nao_escreve_nada(self, tmp_path, monkeypatch):
        _agenda(tmp_path)
        monkeypatch.setattr(cli, "Fonte", _FonteFalsa)
        monkeypatch.setattr(cli, "ficha", lambda _h, _i: _ficha(None, "Intervalo", None, "Intervalo", 2, 1))
        assert cli.comando_aovivo(_args(tmp_path)) == 0
        assert not (tmp_path / "medicoes").exists()


# ─── uma ficha que falha não leva a volta com ela (19/12/2026) ──────────────────────────────

def _dois_jogos(tmp_path: pathlib.Path) -> pathlib.Path:
    _agenda(tmp_path)
    agenda = json.loads((tmp_path / "agenda.json").read_text())
    primeiro = {**agenda["jogos"][0], "id": 1, "casa": "C", "fora": "D"}
    agenda["jogos"].insert(0, primeiro)
    (tmp_path / "agenda.json").write_text(json.dumps(agenda))
    return tmp_path


def _fonte_que_falha_no(id_mau: int, causa: Exception):
    class Falha(_FonteFalsa):
        def jogo(self, id_jogo):
            self.pedidos += 1
            if id_jogo == id_mau:
                raise RuntimeError(f"falhou: jogo {id_jogo}") from causa
            return types.SimpleNamespace(html="")
    return Falha


def _linhas(capsys) -> dict:
    return dict(l.split("=", 1) for l in capsys.readouterr().out.splitlines() if "=" in l)


def test_uma_ficha_que_falha_nao_impede_os_outros_jogos(tmp_path, monkeypatch, capsys):
    """Até 19/12 a primeira ficha que falhasse rebentava o comando: o segundo jogo ficava sem
    resultado e a agenda não se escrevia. Uma página que não existe é só dessa página."""
    import httpx
    _dois_jogos(tmp_path)
    nao_ha = httpx.HTTPStatusError("HTTP 404", request=httpx.Request("GET", "x"),
                                   response=httpx.Response(404))
    monkeypatch.setattr(cli, "Fonte", _fonte_que_falha_no(1, nao_ha))
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: _ficha(None, "2ª Parte", "7:42", "2ª Parte (7:42)", 2, 1))
    assert cli.comando_aovivo(_args(tmp_path)) == 0
    linhas = _linhas(capsys)
    jogos = {j["id"]: j for j in json.loads((tmp_path / "agenda.json").read_text())["jogos"]}
    assert (jogos[ID]["gc"], jogos[ID]["gf"]) == (2, 1)
    assert linhas["por_ler"] == "1"
    # o que não se leu continua aberto: o ciclo não se desliga por causa dele
    assert int(linhas["a_decorrer"]) == 2


def test_com_a_apl_em_baixo_nao_se_pede_o_resto_da_volta(tmp_path, monkeypatch, capsys):
    import httpx
    _dois_jogos(tmp_path)
    fontes = []
    Falha = _fonte_que_falha_no(1, httpx.ConnectTimeout("tempo esgotado"))

    class Espia(Falha):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            fontes.append(self)
    monkeypatch.setattr(cli, "Fonte", Espia)
    monkeypatch.setattr(cli, "ficha", lambda _h, _i: _ficha(None, "2ª Parte", "7:42", "2ª Parte (7:42)", 2, 1))
    assert cli.comando_aovivo(_args(tmp_path)) == 0
    assert fontes[0].pedidos == 1
    linhas = _linhas(capsys)
    assert linhas["por_ler"] == f"1,{ID}" and int(linhas["a_decorrer"]) == 2


def test_o_resultado_que_ficou_para_tras_na_agenda_corrige_se_com_a_ficha_igual(tmp_path, monkeypatch):
    """Uma volta que rebentou depois de escrever o ficheiro do jogo e antes da agenda deixava a
    lista — e a tabela calculada — com o resultado velho, e a volta seguinte, com a ficha igual,
    nunca o corrigia."""
    fx = _ficha(None, "2ª Parte", "7:42", "2ª Parte (7:42)", 2, 1)
    _correr(tmp_path, fx, monkeypatch)
    # a agenda volta ao que estava antes do golo, como se a volta tivesse rebentado
    agenda = json.loads((tmp_path / "agenda.json").read_text())
    agenda["jogos"][0].update(gc=1, gf=1)
    (tmp_path / "agenda.json").write_text(json.dumps(agenda))
    j = _correr(tmp_path, fx, monkeypatch)
    assert (j["gc"], j["gf"]) == (2, 1)
