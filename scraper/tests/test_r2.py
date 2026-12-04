"""O envio para o R2 (fase 1 de "GitHub só código", 30/11/2026)."""
import datetime as dt
import hashlib
import json

import httpx

from hoquei import r2

QUANDO = dt.datetime(2013, 5, 24, tzinfo=dt.timezone.utc)
AWS = {"chave_id": "AKIAIOSFODNN7EXAMPLE",
       "segredo": "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY", "regiao": "us-east-1"}


class TestAAssinaturaBateComOsExemplosDaAWS:
    """Os exemplos de "Signature Calculations for the Authorization Header", na documentação do S3.

    Uma assinatura errada não dá um erro nosso: dá um 403 do R2 a meio de um sábado.
    """

    def test_get_com_range(self):
        cab = {"range": "bytes=0-9", "x-amz-content-sha256": r2.VAZIO,
               "x-amz-date": "20130524T000000Z"}
        a = r2.assinar("GET", "examplebucket.s3.amazonaws.com", "/test.txt", {}, cab, r2.VAZIO,
                       QUANDO, **AWS)
        assert a.endswith("Signature=f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")
        assert "SignedHeaders=host;range;x-amz-content-sha256;x-amz-date" in a

    def test_put(self):
        sha = "44ce7dd67c959e0d3524ffac1771dfbba87d2b6b4b4e99e42034a8b803f8b072"
        cab = {"date": "Fri, 24 May 2013 00:00:00 GMT", "x-amz-date": "20130524T000000Z",
               "x-amz-storage-class": "REDUCED_REDUNDANCY", "x-amz-content-sha256": sha}
        a = r2.assinar("PUT", "examplebucket.s3.amazonaws.com", "/test%24file.text", {}, cab, sha,
                       QUANDO, **AWS)
        assert a.endswith("Signature=98ad721746da40c64f1a55b78f14c238d841ea1380cd77a1b5971af0ece108bd")


def _arvore(tmp_path, ficheiros):
    for k, v in ficheiros.items():
        p = tmp_path / k
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(v)
    return tmp_path


class TestSoOQueOEscritorMudou:
    def test_envia_o_que_mudou_e_o_que_nasceu_e_nada_mais(self, tmp_path):
        raiz = _arvore(tmp_path, {"v1/a/agenda.json": "1", "v1/a/meta.json": "1",
                                  "v1/a/match/1.json": "x"})
        antes = r2.retrato(raiz, "v1/a")
        (raiz / "v1/a/meta.json").write_text("2")
        (raiz / "v1/a/match/2.json").write_text("novo")
        assert r2.a_enviar(r2.retrato(raiz, "v1/a"), antes) == ["v1/a/match/2.json", "v1/a/meta.json"]

    def test_so_os_tipos_que_a_function_serve(self, tmp_path):
        raiz = _arvore(tmp_path, {"v1/a/x.json": "1", "v1/a/team/y.ics": "c", "v1/a/.DS_Store": "?"})
        assert set(r2.retrato(raiz, "v1/a")) == {"v1/a/x.json", "v1/a/team/y.ics"}

    def test_o_retrato_usa_o_md5_que_e_o_etag_do_r2(self, tmp_path):
        """É isto que deixa o `--tudo` comparar com o que o R2 diz ter."""
        raiz = _arvore(tmp_path, {"v1/a/x.json": "{}"})
        assert r2.retrato(raiz, "v1/a") == {"v1/a/x.json": hashlib.md5(b"{}").hexdigest()}


class TestOBalde:
    def _balde(self, pedidos, resposta=None):
        def responder(pedido: httpx.Request):
            pedidos.append(pedido)
            return resposta(pedido) if resposta else httpx.Response(200)
        return r2.Balde("conta", "id", "segredo", "ok4sticks-dados-testes",
                        cliente=httpx.Client(transport=httpx.MockTransport(responder)))

    def test_poe_com_o_tipo_e_assinado(self):
        pedidos = []
        self._balde(pedidos).por("v1/a/meta.json", b"{}", r2.TIPOS[".json"])
        p = pedidos[0]
        assert p.method == "PUT"
        assert str(p.url) == "https://conta.r2.cloudflarestorage.com/ok4sticks-dados-testes/v1/a/meta.json"
        assert p.headers["Content-Type"].startswith("application/json")
        assert p.headers["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=id/")
        assert "/auto/s3/aws4_request" in p.headers["Authorization"]
        assert p.headers["x-amz-content-sha256"] == hashlib.sha256(b"{}").hexdigest()

    def test_lista_com_paginas(self):
        pedidos = []
        paginas = [
            '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>true</IsTruncated>'
            '<NextContinuationToken>t2</NextContinuationToken>'
            '<Contents><Key>v1/a/x.json</Key><ETag>"m1"</ETag></Contents></ListBucketResult>',
            '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><IsTruncated>false</IsTruncated>'
            '<Contents><Key>v1/a/y.json</Key><ETag>"m2"</ETag></Contents></ListBucketResult>',
        ]
        b = self._balde(pedidos, lambda p: httpx.Response(200, text=paginas[len(pedidos) - 1]))
        assert b.etiquetas("v1/a") == {"v1/a/x.json": "m1", "v1/a/y.json": "m2"}
        # a pergunta vai como foi assinada: a barra do prefixo codificada, e a página seguinte
        assert "prefix=v1%2Fa" in str(pedidos[0].url)
        assert "continuation-token=t2" in str(pedidos[1].url)

    def test_um_envio_que_falha_conta_e_os_outros_seguem(self, tmp_path, capsys):
        raiz = _arvore(tmp_path, {"v1/a/x.json": "1", "v1/a/y.json": "2"})
        pedidos = []
        b = self._balde(pedidos, lambda p: httpx.Response(403 if p.url.path.endswith("x.json") else 200))
        assert r2.enviar(b, raiz, ["v1/a/x.json", "v1/a/y.json"]) == ["v1/a/x.json"]


def test_sem_credenciais_nao_finge_que_enviou(tmp_path, monkeypatch):
    """Um envio que não aconteceu tem de se ver: com a Function a preferir o R2, era servir dados velhos."""
    for v in ("R2_CONTA", "R2_CHAVE_ID", "R2_CHAVE_SEGREDO", "R2_BALDE"):
        monkeypatch.delenv(v, raising=False)
    raiz = _arvore(tmp_path, {"v1/a/x.json": "1"})
    antes = tmp_path / "antes.json"
    antes.write_text(json.dumps({}))
    try:
        r2.main(["enviar", "--raiz", str(raiz), "--prefixo", "v1/a", "--desde", str(antes)])
    except SystemExit as e:
        assert "R2_CONTA" in str(e)
    else:
        raise AssertionError("devia ter parado")


class TestOsApagados:
    def _correr(self, tmp_path, monkeypatch, args, etiquetas=None):
        pedidos = []
        def responder(p: httpx.Request):
            pedidos.append(p)
            if p.method == "GET":
                corpo = "".join(f"<Contents><Key>{k}</Key><ETag>\"{v}\"</ETag></Contents>"
                                for k, v in (etiquetas or {}).items())
                return httpx.Response(200, text='<ListBucketResult xmlns="http://s3.amazonaws.com/'
                                      f'doc/2006-03-01/"><IsTruncated>false</IsTruncated>{corpo}'
                                      '</ListBucketResult>')
            return httpx.Response(204 if p.method == "DELETE" else 200)
        balde = r2.Balde("c", "i", "s", "b", cliente=httpx.Client(transport=httpx.MockTransport(responder)))
        monkeypatch.setattr(r2, "_balde_do_ambiente", lambda: balde)
        assert r2.main(args) == 0
        return [(p.method, p.url.path) for p in pedidos if p.method in ("PUT", "DELETE")]

    def test_o_que_o_escritor_apagou_apaga_se_no_r2(self, tmp_path, monkeypatch):
        raiz = _arvore(tmp_path, {"v1/a/prejogo/1.json": "x", "v1/a/prejogo/2.json": "y"})
        antes = tmp_path / "antes.json"
        antes.write_text(json.dumps(r2.retrato(raiz, "v1/a")))
        (raiz / "v1/a/prejogo/1.json").unlink()
        feitos = self._correr(tmp_path, monkeypatch,
                              ["enviar", "--raiz", str(raiz), "--prefixo", "v1/a", "--desde", str(antes)])
        assert feitos == [("DELETE", "/b/v1/a/prejogo/1.json")]

    def test_o_que_o_balde_tem_a_mais_so_se_apaga_com_apagar(self, tmp_path, monkeypatch):
        """No `--tudo` o que sobra no balde pode ser de outro escritor."""
        raiz = _arvore(tmp_path, {"v1/a/x.json": "1"})
        md5 = hashlib.md5(b"1").hexdigest()
        extra = {"v1/a/x.json": md5, "v1/a/velho.json": "m"}
        base = ["enviar", "--raiz", str(raiz), "--prefixo", "v1/a", "--tudo"]
        assert self._correr(tmp_path, monkeypatch, base, extra) == []
        assert self._correr(tmp_path, monkeypatch, base + ["--apagar"], extra) == [
            ("DELETE", "/b/v1/a/velho.json")]


class TestLerUmObjecto:
    """O contentor lê o estado do site de testes de um objecto só (etapa 2c, 04/12/2026)."""

    def _balde(self, estado, corpo=b""):
        def responder(p):
            return httpx.Response(estado, content=corpo)
        return r2.Balde("c", "i", "s", "b", cliente=httpx.Client(transport=httpx.MockTransport(responder)))

    def test_devolve_o_conteudo(self):
        assert self._balde(200, b"tar").obter("estado/v1.tar.gz") == b"tar"

    def test_um_objecto_que_nao_existe_e_none_e_nao_um_erro(self):
        assert self._balde(404).obter("estado/v1.tar.gz") is None

    def test_outro_erro_rebenta(self):
        import pytest
        with pytest.raises(RuntimeError):
            self._balde(403, b"AccessDenied").obter("estado/v1.tar.gz")
