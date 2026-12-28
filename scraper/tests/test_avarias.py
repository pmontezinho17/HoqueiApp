"""O ensaio de avarias (20/12/2026): a APL simulada, o balde à parte e as avarias marcadas.

O último teste corre o `contentor.aovivo` verdadeiro, com o `cli aovivo` verdadeiro, contra a
fonte simulada — é a prova de que o que vai para o contentor do DEV segue mesmo os jogos.
"""
import io
import json
import pathlib
import tarfile
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from hoquei import avarias, cli, contentor
from hoquei.fonte import a_fonte_esta_mal

from test_contentor import BaldeFalso, _estado

P = contentor.PREFIXO
T0 = datetime(2026, 12, 20, 21, 0, tzinfo=timezone.utc)


def _config(**extra):
    return {"t0": T0.isoformat(), "jogos": [
        {"id": 11, "inicio": (T0 + timedelta(minutes=2)).isoformat(), "duracao_min": 40},
        {"id": 12, "inicio": (T0 + timedelta(minutes=2)).isoformat(), "duracao_min": 40},
    ], "avarias": [], **extra}


def test_o_jogo_simulado_passa_por_todas_as_fases():
    j = {"inicio": T0.isoformat(), "duracao_min": 40}
    em = lambda m: avarias.estado_do_jogo(j, T0 + timedelta(minutes=m))
    assert em(-1)["situacao"] == "Jogo sem começar"
    assert em(5)["periodo"] == "1ª Parte" and em(5)["golos"] == (1, 0)
    assert em(19.5)["situacao"] == "Intervalo"
    assert em(25)["periodo"] == "2ª Parte"
    assert em(41)["estado"] == "Jogo Terminado" and em(41)["golos"] == (10, 6)
    # o relógio muda de leitura para leitura: cada volta escreve o jogo
    assert em(5)["relogio"] != em(5.5)["relogio"]


def _fonte(config, agora, **k):
    balde = BaldeFalso()
    k.setdefault("dormir", lambda s: None)
    classe = avarias.fonte_simulada(config, balde, agora=lambda: agora, **k)
    f = classe("aplisboa", intervalo=0, tentativas=1, timeout=10)
    return f, balde


def test_a_ficha_simulada_le_se_como_uma_ficha():
    f, _ = _fonte(_config(), T0 + timedelta(minutes=10))
    fx = avarias.ficha_simulada(f.jogo(11).html, 11)
    assert fx.periodo == "1ª Parte" and (fx.golos_casa, fx.golos_fora) == (2, 1)
    # sem nomes, como a ficha verdadeira sem convocatória: o ciclo põe os do calendário
    assert (fx.casa, fx.fora) == ("", "")
    assert f.pedidos == 1 and f.por_tipo == {"ficha": 1}


def test_uma_ficha_que_nao_vem_nao_diz_que_a_apl_esta_mal():
    c = _config(avarias=[{"nome": "F1", "tipo": "ficha_erro", "jogo": 11, "de_min": 5, "ate_min": 7}])
    f, _ = _fonte(c, T0 + timedelta(minutes=6))
    with pytest.raises(RuntimeError) as e:
        f.jogo(11)
    assert not a_fonte_esta_mal(e.value)
    assert f.jogo(12).html                       # o outro jogo vem


def test_a_ficha_lenta_espera_o_tempo_da_fonte_e_conta_como_apl_mal():
    dormidos = []
    c = _config(avarias=[{"nome": "F2", "tipo": "ficha_lenta", "jogo": 12, "de_min": 9, "ate_min": 10}])
    f, _ = _fonte(c, T0 + timedelta(minutes=9, seconds=30), dormir=dormidos.append)
    with pytest.raises(RuntimeError) as e:
        f.jogo(12)
    assert a_fonte_esta_mal(e.value) and dormidos == [10]


def test_a_apl_em_baixo_falha_tudo_e_depois_volta():
    c = _config(avarias=[{"nome": "F3", "tipo": "apl_em_baixo", "de_min": 12, "ate_min": 14}])
    f, _ = _fonte(c, T0 + timedelta(minutes=13))
    with pytest.raises(RuntimeError) as e:
        f.jogo(11)
    assert a_fonte_esta_mal(e.value)
    f2, _ = _fonte(c, T0 + timedelta(minutes=14))
    assert f2.jogo(11).html


def test_morrer_e_encravar_acontecem_uma_vez_so_mesmo_noutro_processo():
    mortes, dormidos = [], []
    c = _config(avarias=[{"nome": "F5", "tipo": "morrer", "de_min": 19},
                         {"nome": "F8", "tipo": "encravar", "de_min": 19, "segundos": 400}])
    balde = BaldeFalso()
    agora = T0 + timedelta(minutes=19, seconds=10)
    for _ in range(2):                           # dois processos: o segundo é o relançado
        classe = avarias.fonte_simulada(c, balde, agora=lambda: agora, dormir=dormidos.append,
                                        matar=lambda: mortes.append(1))
        classe("aplisboa", intervalo=0).jogo(11)
    assert mortes == [1] and dormidos == [400]
    assert set(balde.objectos) == {"feitas/F5", "feitas/F8"}


def test_o_balde_do_ensaio_fica_no_seu_prefixo_e_recusa_quando_mandado():
    real = BaldeFalso()
    c = _config(avarias=[{"nome": "F4", "tipo": "r2_falha", "chave": "match/12.json", "de_min": 16, "ate_min": 17}])
    agora = {"t": T0 + timedelta(minutes=16)}
    b = avarias.BaldeDoEnsaio(real, c, agora=lambda: agora["t"])
    with pytest.raises(RuntimeError, match="simulado"):
        b.por(f"{P}/match/12.json", b"{}", "application/json")
    b.por(f"{P}/match/11.json", b"{}", "application/json")
    agora["t"] = T0 + timedelta(minutes=17)
    b.por(f"{P}/match/12.json", b"{}", "application/json")
    assert set(real.objectos) == {f"{avarias.prefixo_do_ensaio(_config())}{P}/match/11.json", f"{avarias.prefixo_do_ensaio(_config())}{P}/match/12.json"}
    assert set(b.etiquetas(P)) == {f"{P}/match/11.json", f"{P}/match/12.json"}


def _arquivo_do_dev():
    agenda = {"jogos": [
        {"id": 11, "data": "2026-12-19", "hora": "15:00", "casa": "A", "fora": "B", "gc": 3, "gf": 1, "comp": 7},
        {"id": 12, "data": "2026-12-19", "hora": "16:00", "casa": "C", "fora": "D", "gc": 0, "gf": 0, "comp": 7},
        {"id": 13, "data": "2026-12-19", "hora": "17:00", "casa": "E", "fora": "F", "gc": 2, "gf": 2, "comp": 7},
    ]}
    comp = {"competicao": "X", "jogos": [
        {"id": 11, "data": "2026-12-19", "hora": "15:00:00", "golos_casa": 3, "golos_fora": 1, "ao_vivo": False},
        {"id": 13, "data": "2026-12-19", "hora": "17:00:00", "golos_casa": 2, "golos_fora": 2, "ao_vivo": False},
    ]}
    return _estado({f"{P}/agenda.json": json.dumps(agenda), f"{P}/match/11.json": "{}",
                    f"{P}/match/13.json": "{}", f"{P}/meta.json": "{}", f"{P}/comp/7.json": json.dumps(comp)})


def test_a_semente_parte_do_arquivo_do_dev_sem_lhe_tocar():
    original = _arquivo_do_dev()
    real = BaldeFalso({contentor.ESTADO: original})
    b = avarias.BaldeDoEnsaio(real, _config())
    r = avarias.semear(real, b, _config(), estado=contentor.ESTADO, prefixo=P,
                       abrir=contentor.abrir, fechar=contentor.fechar)
    assert r == "semeado com 2 jogos"
    assert real.objectos[contentor.ESTADO] == original and real.ordem == [f"{avarias.prefixo_do_ensaio(_config())}{contentor.ESTADO}"]
    with tarfile.open(fileobj=io.BytesIO(b.obter(contentor.ESTADO)), mode="r:gz") as t:
        nomes = t.getnames()
        agenda = json.loads(t.extractfile(f"{P}/agenda.json").read())["jogos"]
        comp = json.loads(t.extractfile(f"{P}/comp/7.json").read())
    assert f"{P}/match/11.json" not in nomes and f"{P}/match/13.json" in nomes
    j11 = next(j for j in agenda if j["id"] == 11)
    assert (j11["data"], j11["hora"], j11["gc"]) == ("2026-12-20", "21:02", None)
    assert next(j for j in agenda if j["id"] == 13)["gc"] == 2     # quem não é do ensaio fica
    # o calendário da prova também: à hora do ensaio e sem resultado (23/12/2026)
    c11, c13 = comp["jogos"]
    assert (c11["data"], c11["hora"], c11["golos_casa"]) == ("2026-12-20", "21:02:00", None)
    assert (c13["data"], c13["golos_casa"]) == ("2026-12-19", 2)
    # e um contentor relançado não volta a semear por cima do que o anterior escreveu
    assert avarias.semear(real, b, _config(), estado=contentor.ESTADO, prefixo=P,
                          abrir=contentor.abrir, fechar=contentor.fechar) == "já semeado"


def test_um_jogo_que_nao_esta_na_agenda_do_dev_para_o_ensaio():
    c = {**_config(), "jogos": [{"id": 99, "inicio": T0.isoformat()}]}
    real = BaldeFalso({contentor.ESTADO: _arquivo_do_dev()})
    with pytest.raises(RuntimeError, match="só 0 de 1"):
        avarias.semear(real, avarias.BaldeDoEnsaio(real, c), c, estado=contentor.ESTADO, prefixo=P,
                       abrir=contentor.abrir, fechar=contentor.fechar)


def test_nenhum_pedido_do_ensaio_chega_a_apl(monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", httpx.HTTPTransport.handle_request)
    avarias._vedar_a_apl()
    with pytest.raises(RuntimeError, match="não pede nada à APL"):
        httpx.get("https://aplisboa.assyssoftware.es/intranet/web/partido.asp?id=1")


def test_o_ensaio_recusa_outra_tarefa_e_producao(monkeypatch, capsys):
    monkeypatch.setenv("ENSAIO_AVARIAS", json.dumps(_config()))
    assert contentor.main(["ronda"]) == 2
    monkeypatch.setenv("ORIGEM_RONDA", "producao")
    assert contentor.main(["aovivo", "--jogos", "11"]) == 2
    assert "só corre no ao vivo do DEV" in capsys.readouterr().out


def test_o_fecho_corre_no_ensaio_com_o_balde_e_a_fonte_dele(monkeypatch, capsys):
    """22/12/2026: com as voltas dentro do objecto, o fecho é a única tarefa do contentor que o ensaio
    exercita. Sem isto recusava (o objecto dava-o por falhado três vezes), ou — pior — pedia à APL
    verdadeira o calendário das provas."""
    monkeypatch.setenv("ENSAIO_AVARIAS", json.dumps(_config()))
    monkeypatch.delenv("ORIGEM_RONDA", raising=False)
    do_ensaio = object()
    preparado = {}
    monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: "o balde do DEV")
    monkeypatch.setattr(avarias, "preparar", lambda cli_, real, config, **k: preparado.update(real=real) or do_ensaio)
    chamado = {}
    monkeypatch.setattr(contentor, "fecho", lambda balde, raiz, provas, fichas, **k: chamado.update(balde=balde, provas=provas)
                        or {"codigo": 0})
    assert contentor.main(["fecho", "--provas", "50", "--raiz", "/tmp/ensaio-fecho"]) == 0
    assert preparado["real"] == "o balde do DEV"
    assert chamado == {"balde": do_ensaio, "provas": [50]}
    # e em produção continua a recusar
    monkeypatch.setenv("ORIGEM_RONDA", "producao")
    assert contentor.main(["fecho", "--provas", "50"]) == 2


def test_o_ciclo_verdadeiro_segue_os_jogos_simulados(tmp_path, monkeypatch):
    """O `contentor.aovivo` e o `cli aovivo` de produção contra a fonte simulada: duas voltas a
    meio dos jogos escrevem as duas fichas, dizem quem leram, e o R2 fica no prefixo do ensaio."""
    agora = {"t": T0 + timedelta(minutes=10)}
    c = _config()
    real = BaldeFalso({contentor.ESTADO: _arquivo_do_dev()})
    balde = avarias.BaldeDoEnsaio(real, c, agora=lambda: agora["t"])
    avarias.semear(real, balde, c, estado=contentor.ESTADO, prefixo=P, abrir=contentor.abrir,
                   fechar=contentor.fechar)
    monkeypatch.setattr(cli, "Fonte", avarias.fonte_simulada(c, balde, agora=lambda: agora["t"]))
    monkeypatch.setattr(cli, "ficha", avarias.ficha_simulada)
    monkeypatch.setattr(cli, "_agora", lambda: agora["t"].astimezone(avarias.LISBOA))
    avisos, relogio = [], {"s": 0.0}

    def dormir(s):
        relogio["s"] += max(s, 1)
        agora["t"] += timedelta(seconds=max(s, 1))
    m = contentor.aovivo(balde, tmp_path, [11, 12], avisar=avisos.append, relogio=lambda: relogio["s"],
                         dormir=dormir, horas_max=60 / 3600, intervalo=0)
    voltas = [a for a in avisos if "lidos" in a]
    assert voltas and all(sorted(v["lidos"]) == [11, 12] for v in voltas), voltas
    assert all(v["por_enviar"] == [] for v in voltas)
    assert f"{avarias.prefixo_do_ensaio(_config())}{P}/match/11.json" in real.objectos
    assert not any(k.startswith("v1/") for k in real.objectos)
    assert m["fim"] == "o tecto da corrida"


def test_cada_ensaio_tem_o_seu_prefixo_e_nao_herda_as_marcas_do_anterior():
    """20/12/2026: o segundo ensaio do dia partia do arquivo do primeiro, com os jogos acabados, e
    as marcas `feitas/` impediam o processo morto e o encravamento de acontecer outra vez."""
    real = BaldeFalso()
    a = avarias.BaldeDoEnsaio(real, _config())
    b = avarias.BaldeDoEnsaio(real, {**_config(), "t0": (T0 + timedelta(hours=2)).isoformat()})
    a.por("feitas/F5", b"x", "text/plain")
    assert b.obter("feitas/F5") is None
    assert avarias.prefixo_do_ensaio(_config()) == "ensaio-avarias/2026-12-20T2100/"
