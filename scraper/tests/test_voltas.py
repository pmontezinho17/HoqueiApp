"""O ao vivo em voltas curtas (20/12/2026, ver `hoquei/voltas.py`) — sem rede e sem R2."""
import json
import pathlib

import pytest

from hoquei import contentor, leituras, voltas
from test_contentor import P, BaldeFalso, _estado, _sem_agenda, _volta_ao_vivo, _voltas_de_varios


class Tempo:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def _balde(extra=None):
    return BaldeFalso({contentor.ESTADO: _estado({f"{P}/agenda.json": '{"jogos": []}', **(extra or {})})})


class TestUmaVolta:
    def test_a_primeira_abre_o_arquivo_e_as_seguintes_partem_do_disco(self, tmp_path):
        balde, t = _balde(), Tempo()
        correr = _volta_ao_vivo([("1ª Parte", 1, ""), ("1ª Parte", 1, ""), ("Jogo Terminado", 0, "")])
        m1 = voltas.volta(balde, tmp_path, [7], correr=correr, agora=t)
        assert "a_frio" in m1 and m1["volta"] == 1 and m1["mudaram"] == 1
        # a reconciliação do arranque enviou a agenda, que o R2 falso não tinha
        assert m1["a_frio"]["reconciliado"]["reenviados"] == 1
        assert balde.ordem[-2:] == [contentor.ESTADO, f"{P}/match/7.json"], "o arquivo primeiro, e depois o ficheiro"
        balde.ordem.clear()
        t.t += 30
        m2 = voltas.volta(balde, tmp_path, [7], correr=correr, agora=t)
        # nada mudou: nada se escreve, e o arquivo do balde não se volta a abrir
        assert "a_frio" not in m2 and m2["volta"] == 2 and balde.ordem == []
        t.t += 30
        m3 = voltas.volta(balde, tmp_path, [7], correr=correr, agora=t)
        assert m3["terminados"] == [7] and balde.ordem.count(f"{P}/match/7.json") == 1

    def test_sem_arquivo_no_balde_diz_porque_e_nao_pede_nada(self, tmp_path):
        m = voltas.volta(BaldeFalso(), tmp_path, [7], correr=lambda a: pytest.fail("pediu sem arquivo"))
        assert m["codigo"] == 3 and "ronda" in m["erro"]

    def test_um_contentor_novo_continua_a_contagem_do_arquivo(self, tmp_path):
        """O disco é uma cache: o que uma volta guardou no arquivo, a primeira volta do contentor
        seguinte encontra — o número da volta e a hora em que cada jogo acabou."""
        balde, t = _balde(), Tempo()
        correr = _voltas_de_varios({2: [7]})
        voltas.volta(balde, tmp_path / "a", [7], correr=correr, rondas=True, agora=t, ler_agenda=_sem_agenda)
        t.t += 30
        voltas.volta(balde, tmp_path / "a", [7], correr=correr, rondas=True, agora=t, ler_agenda=_sem_agenda)
        t.t += 30
        m = voltas.volta(balde, tmp_path / "b", [7], correr=correr, rondas=True, agora=t, ler_agenda=_sem_agenda)
        assert "a_frio" in m and m["volta"] == 3
        estado = json.loads((tmp_path / "b" / voltas.ESTADO_VOLTAS).read_text())
        assert estado["fins"] == {"7": t.t - 30}

    def test_o_que_o_r2_recusa_tenta_se_na_volta_seguinte(self, tmp_path):
        class Recusa(BaldeFalso):
            recusar = True

            def por(self, chave, corpo, tipo):
                if self.recusar and chave.endswith("match/7.json"):
                    raise RuntimeError("R2 em baixo")
                super().por(chave, corpo, tipo)
        balde, t = Recusa(_balde().objectos), Tempo()
        correr = _volta_ao_vivo([("1ª Parte", 1, ""), ("1ª Parte", 1, "")])
        m1 = voltas.volta(balde, tmp_path, [7], correr=correr, agora=t)
        assert m1["por_enviar"] == [f"{P}/match/7.json"]
        balde.recusar, t.t = False, t.t + 30
        m2 = voltas.volta(balde, tmp_path, [7], correr=correr, agora=t)
        assert m2["por_enviar"] == [] and m2["enviados"] == 1
        assert f"{P}/match/7.json" in balde.objectos


class TestAFichaDepoisDoJogo:
    """A ficha de cada jogo acabado, de 10 em 10 min até ao boletim, como no ciclo longo (A6)."""

    def test_pede_a_ficha_dez_minutos_depois_e_para_com_o_boletim(self, tmp_path):
        balde, t = _balde(), Tempo()
        correr = _voltas_de_varios({2: [7]}, boletim_na={7: 1})
        k = dict(correr=correr, rondas=True, agora=t, ler_agenda=_sem_agenda,
                 fazer_ronda=lambda *a, **kw: pytest.fail("não há ronda completa no ao vivo"))
        voltas.volta(balde, tmp_path, [7], **k)
        t.t += 30
        m = voltas.volta(balde, tmp_path, [7], **k)
        assert m["terminados"] == [7] and m["fichas_por_fazer"] is True
        t.t += leituras.FICHA_CADA_S - 1
        assert "fichas_depois_dos_jogos" not in voltas.volta(balde, tmp_path, [7], **k)
        t.t += 2
        m = voltas.volta(balde, tmp_path, [7], **k)
        assert m["fichas_depois_dos_jogos"]["ids"] == [7] and m["fichas_depois_dos_jogos"]["com_boletim"] == [7]
        assert m["fichas_por_fazer"] is False and correr.fichas == [[7]]

    def test_um_jogo_que_ja_chega_terminado_nao_pede_ficha(self, tmp_path):
        balde = _balde({f"{P}/match/7.json": '{"estado": "Jogo Terminado"}'})
        t = Tempo()
        correr = _voltas_de_varios({})
        for _ in range(3):
            m = voltas.volta(balde, tmp_path, [7], correr=correr, rondas=True, agora=t, ler_agenda=_sem_agenda)
            t.t += leituras.FICHA_CADA_S + 1
        assert correr.fichas == [] and m["fichas_por_fazer"] is False

    def test_a_agenda_da_fonte_so_no_inicio_de_um_bloco(self, tmp_path):
        balde, t, pedidas = _balde(), Tempo(), []

        def ler(id_temp):
            pedidas.append(t.t)
            raise RuntimeError("a agenda não responde neste teste")
        correr = _voltas_de_varios({})
        ms = []
        for _ in range(4):
            ms.append(voltas.volta(balde, tmp_path, [7], correr=correr, rondas=True, agora=t, ler_agenda=ler))
            t.t += 30
        assert "erro" in ms[0]["inicio_do_bloco"], "a agenda que falha fica dita, e a volta corre na mesma"
        assert all("inicio_do_bloco" not in m for m in ms[1:]), "só no início do bloco, e não em cada volta"
        t.t += voltas.BLOCO_NOVO_S + 1
        m = voltas.volta(balde, tmp_path, [7], correr=correr, rondas=True, agora=t, ler_agenda=ler)
        assert "inicio_do_bloco" in m
        # e o `inicio_do_bloco` não volta a pedir a agenda lida há menos de `AGENDA_ENTRE_S`
        assert len(pedidas) == 1


class TestOTrinco:
    def test_duas_voltas_nunca_correm_na_mesma_arvore(self, tmp_path):
        with voltas.trinco(tmp_path) as a:
            with voltas.trinco(tmp_path) as b:
                assert a is True and b is False
        with voltas.trinco(tmp_path) as c:
            assert c is True, "solta-se quando a volta acaba"

    def test_o_main_com_outra_volta_a_correr_sai_logo_sem_pedir_nada(self, tmp_path, monkeypatch, capsys):
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)
        monkeypatch.setattr(voltas, "volta", lambda *a, **k: pytest.fail("correu com outra a correr"))
        with voltas.trinco(tmp_path):
            assert contentor.main(["volta", "--raiz", str(tmp_path), "--jogos", "7"]) == voltas.OCUPADO
        linha = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
        assert linha["volta"]["codigo"] == voltas.OCUPADO

    def test_o_main_leva_os_argumentos_ate_a_volta(self, tmp_path, monkeypatch):
        visto = {}
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: "balde")
        monkeypatch.setattr(voltas, "volta", lambda b, r, ids, **k: visto.update(b=b, ids=ids, **k) or {"codigo": 0})
        assert contentor.main(["volta", "--raiz", str(tmp_path), "--jogos", "7,8", "--intervalo", "1",
                               "--todos", "--rondas"]) == 0
        assert visto == {"b": "balde", "ids": [7, 8], "rondas": True, "intervalo": 1.0, "todos": True,
                         "guardar_brutas": False}


def test_a_falha_de_uma_volta_fica_na_linha_de_medida(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)

    def rebenta(*a, **k):
        raise RuntimeError("o R2 não respondeu")
    monkeypatch.setattr(voltas, "volta", rebenta)
    assert contentor.main(["volta", "--raiz", str(tmp_path), "--jogos", "7"]) == 1
    m = json.loads(capsys.readouterr().out.strip().splitlines()[-1])["volta"]
    assert "o R2 não respondeu" in m["erro"] and m["onde"]
    assert pathlib.Path(tmp_path / voltas.TRINCO).exists()


class TestAsFichasBrutas:
    """As fichas que a volta já pede, guardadas para o leitor em JavaScript se comparar com elas."""

    def test_guarda_a_primeira_uma_de_3_em_3_min_e_a_do_fim(self, tmp_path):
        from hoquei import brutas
        t = 1_000_000.0
        assert brutas.guardar(tmp_path, 7, "<p>1-0 1ª Parte 20:00</p>", t)
        assert not brutas.guardar(tmp_path, 7, "<p>1-0 1ª Parte 20:00</p>", t + 400), "igual: não"
        assert not brutas.guardar(tmp_path, 7, "<p>1-0 1ª Parte 19:30</p>", t + 30), "há menos de 3 min"
        assert brutas.guardar(tmp_path, 7, "<p>1-0 1ª Parte 17:00</p>", t + brutas.CADA_S)
        assert brutas.guardar(tmp_path, 7, "<p>2-0 Jogo Terminado</p>", t + brutas.CADA_S + 5), "o fim, sempre"
        assert len(list((tmp_path / brutas.PASTA).rglob("*.html.gz"))) == 3

    def test_a_volta_guarda_as_fichas_que_pede_sem_pedir_mais_nada(self, tmp_path, monkeypatch):
        import gzip

        from hoquei import cli

        class Resposta:
            html = "<html>ficha 7 1ª Parte</html>"
        pedidas = []
        monkeypatch.setattr(cli.Fonte, "jogo", lambda self, i: pedidas.append(i) or Resposta())

        def correr(argv):
            cli.Fonte.jogo(object(), 7)          # o `cli aovivo` pede a ficha uma vez
            print("a_decorrer=1\npor_vir=0\nproximo=")
            return 0
        balde = _balde()
        m = voltas.volta(balde, tmp_path, [7], correr=correr, agora=Tempo(), guardar_brutas=True)
        assert pedidas == [7] and m["brutas"] == 1
        [chave] = [k for k in balde.objectos if k.startswith("brutas/")]
        assert chave.startswith("brutas/aplisboa/partido/7/")
        assert gzip.decompress(balde.objectos[chave]).decode() == Resposta.html
        assert not list((tmp_path / "brutas").rglob("*.gz")), "enviada, sai do disco"
        # e a `Fonte` fica como estava
        voltas.volta(balde, tmp_path, [7], correr=correr, agora=Tempo())
        assert pedidas == [7, 7]
