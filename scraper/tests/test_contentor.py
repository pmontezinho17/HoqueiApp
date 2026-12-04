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
