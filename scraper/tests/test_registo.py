"""O registo de cada ida à APL no observador — ver `registo.py` e o B9.31."""
import json
from datetime import datetime, timezone

from hoquei.fonte import Fonte
from hoquei.registo import carga, registar

QUANDO = datetime(2026, 10, 30, 2, 44, 51, tzinfo=timezone.utc)
AMBIENTE = {"OBSERVADOR": "https://observador.exemplo/", "CHAVE_RONDAS": "segredo",
            "ORIGEM_RONDA": "producao", "GITHUB_RUN_ID": "40993445344"}


class _Resposta:
    def __init__(self, status):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_a_ronda_que_nao_publicou_conta_na_mesma():
    """O caso de 30/10/2026: 37 calendários e 2 listas, nada de novo, e conta."""
    c = carga({"calendario": 37, "competiciones": 2}, 0, "producao", QUANDO, "40993445344")
    assert c == {"origem": "producao", "quando": "2026-10-30T02:44:51+00:00",
                 "por_tipo": {"calendario": 37, "competiciones": 2}, "falhados": 0,
                 "corrida": "40993445344"}


def test_quem_nao_pediu_nada_nao_manda_linha():
    assert carga({}, 0, "producao", QUANDO) is None
    assert carga({"ficha": 0}, 0, "aovivo", QUANDO) is None


def test_uma_origem_desconhecida_nao_se_inventa():
    assert carga({"ficha": 1}, 0, "portatil", QUANDO) is None


def test_sem_configuracao_nada_sai_daqui():
    """Em desenvolvimento e nos testes não há variáveis, e nenhum pedido é feito."""
    def abrir(*_a, **_k):
        raise AssertionError("não devia ter tentado enviar")
    assert registar({"ficha": 3}, ambiente={}, abrir=abrir) is False
    sem_chave = {k: v for k, v in AMBIENTE.items() if k != "CHAVE_RONDAS"}
    assert registar({"ficha": 3}, ambiente=sem_chave, abrir=abrir) is False


def test_envia_ao_observador_com_a_chave():
    vistos = []

    def abrir(pedido, timeout):
        vistos.append((pedido, timeout))
        return _Resposta(204)

    assert registar({"ficha": 3}, 1, ambiente=AMBIENTE, abrir=abrir, agora=QUANDO) is True
    pedido, timeout = vistos[0]
    assert pedido.full_url == "https://observador.exemplo/ronda"
    assert pedido.get_method() == "POST"
    assert pedido.get_header("Authorization") == "Bearer segredo"
    assert json.loads(pedido.data) == {"origem": "producao", "quando": "2026-10-30T02:44:51+00:00",
                                       "por_tipo": {"ficha": 3}, "falhados": 1,
                                       "corrida": "40993445344"}
    assert timeout <= 5, "uma medição não pode atrasar um golo"


def test_um_observador_em_baixo_nao_parte_a_ronda(capsys):
    def abrir(*_a, **_k):
        raise OSError("ligação recusada")
    assert registar({"ficha": 3}, ambiente=AMBIENTE, abrir=abrir) is False
    assert "falhou" in capsys.readouterr().err


def test_a_fonte_regista_ao_fechar_mesmo_quando_a_ronda_rebenta(monkeypatch):
    """Os pedidos feitos antes de um erro foram feitos do lado da APL, e contam."""
    registados = []
    monkeypatch.setattr("hoquei.registo.registar",
                        lambda por_tipo, falhados=0, **_k: registados.append((dict(por_tipo), falhados)))
    try:
        with Fonte("aplisboa") as fonte:
            fonte.por_tipo["calendario"] = 5
            fonte.falhados = 1
            raise RuntimeError("a ronda rebentou")
    except RuntimeError:
        pass
    assert registados == [({"calendario": 5}, 1)]


def test_a_fpp_conta_a_parte_com_a_origem_dela():
    vistos = []

    def abrir(pedido, timeout):
        vistos.append(json.loads(pedido.data)["origem"])
        return _Resposta(204)

    assert registar({"ficha": 3}, ambiente=AMBIENTE, abrir=abrir, agora=QUANDO, tenant="fpp")
    assert registar({"ficha": 3}, ambiente={**AMBIENTE, "ORIGEM_RONDA": "testes"}, abrir=abrir,
                    agora=QUANDO, tenant="fpp")
    assert registar({"ficha": 3}, ambiente={**AMBIENTE, "ORIGEM_RONDA": "medicao"}, abrir=abrir,
                    agora=QUANDO, tenant="fpp")
    assert registar({"ficha": 3}, ambiente=AMBIENTE, abrir=abrir, agora=QUANDO, tenant="aplisboa")
    assert vistos == ["producao_fpp", "testes_fpp", "medicao", "producao"]


def test_um_observador_antigo_recusa_a_origem_nova_e_a_contagem_vai_com_a_de_sempre():
    """O botão do site de testes corre no `dev` antes de o observador novo chegar ao `main`."""
    import io
    import urllib.error
    vistos = []

    def abrir(pedido, timeout):
        origem = json.loads(pedido.data)["origem"]
        vistos.append(origem)
        if origem.endswith("_fpp"):
            raise urllib.error.HTTPError(pedido.full_url, 400, "não tem a forma", {}, io.BytesIO())
        return _Resposta(204)

    assert registar({"ficha": 3}, ambiente={**AMBIENTE, "ORIGEM_RONDA": "testes"}, abrir=abrir,
                    agora=QUANDO, tenant="fpp") is True
    assert vistos == ["testes_fpp", "testes"]


def test_uma_chave_errada_nao_se_repete_com_outra_origem():
    import io
    import urllib.error
    vistos = []

    def abrir(pedido, timeout):
        vistos.append(1)
        raise urllib.error.HTTPError(pedido.full_url, 401, "chave errada", {}, io.BytesIO())

    assert registar({"ficha": 3}, ambiente=AMBIENTE, abrir=abrir, agora=QUANDO, tenant="fpp") is False
    assert vistos == [1]


# --- o hp.fpp.pt, à parte (21/11/2026) ------------------------------------------------------

def test_o_hp_vai_com_origem_propria_e_nao_volta_a_de_sempre():
    """Somado às idas ao servidor da APL, a tabela de quem lá foi mentia."""
    from hoquei.registo import registar
    enviados = []

    class Resposta:
        status = 400
        def __enter__(self): return self
        def __exit__(self, *a): pass

    def abrir(pedido, timeout):
        import json
        enviados.append(json.loads(pedido.data)["origem"])
        import urllib.error
        raise urllib.error.HTTPError(pedido.full_url, 400, "recusado", {}, None)

    amb = {"OBSERVADOR": "https://o", "CHAVE_RONDAS": "k", "ORIGEM_RONDA": "testes"}
    assert registar({"timeline": 3}, ambiente=amb, abrir=abrir, servidor="hp") is False
    assert enviados == ["testes_hp"]


def test_as_contas_do_hp_juntam_se_e_saem_de_dez_em_dez_minutos(tmp_path):
    from hoquei.registo import ENVIO_HP_S, contar_hp
    f = tmp_path / "contas.json"
    mandados = []
    ok = lambda c: mandados.append(dict(c)) or True  # noqa: E731
    assert not contar_hp(f, {"jogos_do_dia": 1, "timeline": 4}, 1000.0, enviar=ok)
    assert not contar_hp(f, {"jogos_do_dia": 1}, 1000.0 + ENVIO_HP_S - 1, enviar=ok)
    assert contar_hp(f, {"timeline": 2}, 1000.0 + ENVIO_HP_S, enviar=ok)
    assert mandados == [{"jogos_do_dia": 2, "timeline": 6}]
    # um envio falhado não perde nada: vai no seguinte, que é o do fim da corrida
    assert not contar_hp(f, {"timeline": 1}, 1000.0 + 2 * ENVIO_HP_S, enviar=lambda c: False)
    assert contar_hp(f, {}, 1000.0 + 2 * ENVIO_HP_S + 5, forcar=True, enviar=ok)
    assert mandados[-1] == {"timeline": 1}
