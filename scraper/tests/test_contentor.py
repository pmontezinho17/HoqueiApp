"""A ronda do site de testes no contentor (etapa 2c, 04/12/2026) — sem rede e sem R2."""
import io
import tarfile

from hoquei import contentor


class BaldeFalso:
    def __init__(self, objectos=None):
        self.objectos = dict(objectos or {})
        self.ordem: list[str] = []

    def obter(self, chave):
        return self.objectos.get(chave)

    def por(self, chave, corpo, tipo):
        self.ordem.append(chave)
        self.objectos[chave] = corpo

    def apagar(self, chave):
        self.ordem.append(f"-{chave}")
        self.objectos.pop(chave, None)


def _estado(ficheiros):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        for nome, texto in ficheiros.items():
            dados = texto.encode()
            info = tarfile.TarInfo(nome)
            info.size = len(dados)
            t.addfile(info, io.BytesIO(dados))
    return b.getvalue()


P = contentor.PREFIXO


def _ronda_que_muda(argv):
    destino = __import__("pathlib").Path(argv[argv.index("--destino") + 1])
    if argv[0] == "publicar":
        (destino / "agenda.json").write_text('{"novo": 1}')
        (destino / "match").mkdir(exist_ok=True)
        (destino / "match" / "2.json").write_text("{}")
        (destino / "velho.json").unlink()
    return 0


class TestARondaNoContentor:
    def test_sem_arquivo_no_balde_nao_comeca_do_vazio(self, tmp_path):
        """Do vazio, uma ronda normal leria a época inteira — ~560 pedidos."""
        chamado = []
        m = contentor.ronda(BaldeFalso(), tmp_path, publicar=lambda a: chamado.append(a) or 0)
        assert m["codigo"] == 3
        assert chamado == []

    def test_guarda_o_arquivo_antes_dos_ficheiros_e_envia_so_o_que_mudou(self, tmp_path):
        balde = BaldeFalso({contentor.ESTADO: _estado({
            f"{P}/agenda.json": '{"velho": 1}', f"{P}/meta.json": "{}", f"{P}/velho.json": "{}",
            "emblemas/1.webp": "img"})})
        m = contentor.ronda(balde, tmp_path, publicar=_ronda_que_muda, prejogo=lambda a: 0)
        assert m["codigo"] == 0, m
        # o arquivo primeiro: se o envio falhar, o botão seguinte repara o balde a partir dele
        assert balde.ordem[0] == contentor.ESTADO
        assert sorted(balde.ordem[1:]) == sorted([f"{P}/agenda.json", f"{P}/match/2.json", f"-{P}/velho.json"])
        assert (m["mudaram"], m["apagados"], m["falhados"]) == (2, 1, 0)
        # o arquivo novo leva a ronda e os emblemas, e não o diário das rondas
        with tarfile.open(fileobj=io.BytesIO(balde.objectos[contentor.ESTADO]), mode="r:gz") as t:
            nomes = set(t.getnames())
        assert f"{P}/match/2.json" in nomes and "emblemas/1.webp" in nomes
        assert f"{P}/velho.json" not in nomes
        assert not any(n.endswith("rondas.jsonl") for n in nomes)

    def test_uma_ronda_que_falha_nao_escreve_nada(self, tmp_path):
        balde = BaldeFalso({contentor.ESTADO: _estado({f"{P}/meta.json": "{}"})})
        m = contentor.ronda(balde, tmp_path, publicar=lambda a: 2, prejogo=lambda a: 0)
        assert m["codigo"] == 2
        assert balde.ordem == []

    def test_o_arquivo_nao_escreve_fora_da_raiz(self, tmp_path):
        raiz = tmp_path / "raiz"
        raiz.mkdir()
        try:
            contentor.abrir(_estado({"../fora.json": "x"}), raiz)
        except tarfile.TarError:
            pass
        assert not (tmp_path / "fora.json").exists()


class Relogio:
    """O tempo dos testes: cada `dormir` avança-o, sem esperar."""

    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def dormir(self, s):
        self.t += s


def _volta_ao_vivo(estados):
    """Um `cli aovivo` falso: a cada volta, o jogo 7 passa ao estado seguinte da lista."""
    voltas = iter(estados)

    def correr(argv):
        assert "--so-jogos" in argv and argv[argv.index("--intervalo") + 1] == "2.0"
        destino = __import__("pathlib").Path(argv[argv.index("--destino") + 1])
        estado, decorrer, proximo = next(voltas)
        if estado:
            (destino / "match").mkdir(exist_ok=True)
            (destino / "match" / "7.json").write_text(json.dumps({"estado": estado}))
        print(f"a_decorrer={decorrer}\npor_vir=0\nproximo={proximo}")
        return 0
    return correr


import json  # noqa: E402
from datetime import datetime  # noqa: E402


class TestOAoVivoNoContentor:
    def _balde(self):
        return BaldeFalso({contentor.ESTADO: _estado({f"{P}/agenda.json": "{}"})})

    def test_segue_ate_o_jogo_terminar_e_envia_cada_mudanca(self, tmp_path):
        balde, rel, avisos = self._balde(), Relogio(), []
        m = contentor.aovivo(balde, tmp_path, [7], relogio=rel, dormir=rel.dormir, avisar=avisos.append,
                             correr=_volta_ao_vivo([("1ª Parte", 1, ""), ("1ª Parte", 1, ""),
                                                    ("Jogo Terminado", 0, "")]))
        assert m["fim"] == "todos os jogos escolhidos terminaram"
        assert m["voltas"] == 3
        # a segunda volta não mudou nada, e não escreveu nada
        assert balde.ordem.count(contentor.ESTADO) == 2
        assert balde.ordem.count(f"{P}/match/7.json") == 2
        assert avisos[-1]["terminados"] == [7]
        # de 30 em 30 s, como o ciclo de produção
        assert rel.t == 60

    def test_um_jogo_que_so_comeca_daqui_a_uma_hora_nao_prende_o_contentor(self, tmp_path):
        rel = Relogio()
        m = contentor.aovivo(self._balde(), tmp_path, [7], relogio=rel, dormir=rel.dormir,
                             agora_lisboa=lambda: datetime(2026, 12, 5, 14, 0),
                             correr=_volta_ao_vivo([(None, 0, "15:30")]))
        assert m["voltas"] == 1
        assert "15:30" in m["fim"]

    def test_um_jogo_daqui_a_vinte_minutos_espera_se_dentro_do_contentor(self, tmp_path):
        rel = Relogio()
        m = contentor.aovivo(self._balde(), tmp_path, [7], relogio=rel, dormir=rel.dormir,
                             agora_lisboa=lambda: datetime(2026, 12, 5, 15, 10),
                             correr=_volta_ao_vivo([(None, 0, "15:30"), ("Jogo Terminado", 0, "")]))
        assert m["voltas"] == 2

    def test_tem_tecto(self, tmp_path):
        rel = Relogio()
        m = contentor.aovivo(self._balde(), tmp_path, [7], relogio=rel, dormir=rel.dormir, horas_max=0.05,
                             correr=_volta_ao_vivo([("1ª Parte", 1, "")] * 100))
        assert m["fim"] == "o tecto da corrida"
        assert m["voltas"] == 6

    def test_sem_arquivo_nao_pede_nada(self, tmp_path):
        m = contentor.aovivo(BaldeFalso(), tmp_path, [7], correr=lambda a: 1 / 0)
        assert m["codigo"] == 3


class TestAMedidaNaoPrendeAsFontes:
    """Até 06/12/2026 o `main` guardava cada `Fonte` para somar os pedidos no fim — uma por volta
    no ciclo ao vivo, cada uma com o seu cliente `httpx`. No piloto a memória subiu 0,7 MiB por
    volta. Conta-se à saída, e a `Fonte` fica livre para o coletor."""

    def test_soma_os_pedidos_de_todas_as_voltas_sem_guardar_nenhuma(self, tmp_path, monkeypatch, capsys):
        import gc
        import weakref

        from hoquei import cli
        vivas = []

        def tres_voltas(_balde, _raiz):
            for n in (2, 3, 4):
                f = cli.Fonte("aplisboa")
                with f:
                    f.pedidos = n
                    f.por_tipo = {"ficha": n}
                vivas.append(weakref.ref(f))
                del f
                # ainda dentro da corrida, que é onde a memória se acumulava
                gc.collect()
                assert vivas[-1]() is None, "a Fonte da volta ficou presa durante a corrida"
            return {"codigo": 0}

        monkeypatch.setattr(contentor, "ronda", tres_voltas)
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)
        assert contentor.main(["ronda", "--raiz", str(tmp_path)]) == 0
        medida = json.loads(capsys.readouterr().out.strip().splitlines()[-1])["ronda"]
        assert medida["pedidos"] == 9 and medida["por_tipo"] == {"ficha": 9}
        # e a classe volta a ser a de antes, para não contar a dobrar na corrida seguinte
        assert cli.Fonte.__exit__.__name__ == "__exit__"
