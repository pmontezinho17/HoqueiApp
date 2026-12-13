"""O ensaio do contentor não pode pedir nada a ninguém: é para isso que ele existe."""
import httpx
import pytest

from hoquei import ensaio


def test_a_rede_fica_fechada(monkeypatch):
    # o `setattr` primeiro, para o `monkeypatch` repor o original no fim do teste
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", httpx.HTTPTransport.handle_request)
    ensaio._fechar_a_rede()
    with pytest.raises(ensaio.RedeFechada):
        httpx.get("https://www.example.com/")


def test_a_fonte_gravada_responde_e_conta_sem_rede(monkeypatch):
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", httpx.HTTPTransport.handle_request)
    ensaio._fechar_a_rede()
    with ensaio.FonteGravada("aplisboa") as f:
        r = f.jogo(1)
        assert "<" in r.html and r.url.startswith("gravada:")
        f.seccao("calendario", id_comp=432)
    assert f.pedidos == 2
    assert f.por_tipo == {"ficha": 1, "calendario": 1}


def test_um_pedido_sem_pagina_gravada_rebenta():
    with ensaio.FonteGravada("aplisboa") as f, pytest.raises(ensaio.RedeFechada):
        f._obter("x.asp", tipo="desconhecido")
