"""O que o cliente da fonte repete, e quanto espera — sem rede.

Nasceu a 29/11/2026 com o T14 da auditoria externa: um 404 custava três pedidos ao servidor
da associação, e um 429 era tratado como uma falha qualquer. Cada pedido aqui é um pedido
que a APL recebe, e por isso conta-se.
"""
import httpx
import pytest

from hoquei import fonte as modulo
from hoquei.fonte import Fonte


@pytest.fixture
def pausas(monkeypatch):
    feitas = []
    monkeypatch.setattr(modulo.time, "sleep", lambda s: feitas.append(s))
    return feitas


def _fonte(monkeypatch, respostas):
    """Uma `Fonte` cujo servidor responde, por ordem, o que está em `respostas`."""
    f = Fonte("aplisboa", intervalo=0)
    fila = list(respostas)

    def servidor(pedido):
        r = fila.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    f._cliente = httpx.Client(base_url="https://exemplo.test", transport=httpx.MockTransport(servidor))
    return f


def test_um_404_custa_um_pedido_e_nenhuma_pausa(monkeypatch, pausas):
    f = _fonte(monkeypatch, [httpx.Response(404)])
    with pytest.raises(RuntimeError):
        f._obter("/x")
    assert (f.pedidos, f.falhados, pausas) == (1, 1, [])


def test_um_503_passageiro_repete_e_acaba_por_vir(monkeypatch, pausas):
    f = _fonte(monkeypatch, [httpx.Response(503), httpx.Response(503), httpx.Response(200, content=b"ok")])
    assert f._obter("/x").bruto == b"ok"
    assert (f.pedidos, f.falhados, pausas) == (3, 0, [1, 2])


def test_sem_pausa_depois_da_ultima_tentativa(monkeypatch, pausas):
    f = _fonte(monkeypatch, [httpx.Response(503)] * 3)
    with pytest.raises(RuntimeError):
        f._obter("/x")
    assert (f.pedidos, pausas) == (3, [1, 2])


def test_um_429_espera_o_que_o_servidor_pede(monkeypatch, pausas):
    f = _fonte(monkeypatch, [httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200)])
    f._obter("/x")
    assert pausas == [7]


def test_um_429_que_pede_demasiado_desiste_em_vez_de_prender_a_ronda(monkeypatch, pausas):
    f = _fonte(monkeypatch, [httpx.Response(429, headers={"Retry-After": "600"})])
    with pytest.raises(RuntimeError):
        f._obter("/x")
    assert (f.pedidos, pausas) == (1, [])


def test_a_rede_em_baixo_repete(monkeypatch, pausas):
    f = _fonte(monkeypatch, [httpx.ConnectError("sem rede"), httpx.Response(200)])
    f._obter("/x")
    assert (f.pedidos, pausas) == (2, [1])
