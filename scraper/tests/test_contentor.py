"""A ronda do site de testes no contentor (etapa 2c, 04/12/2026) — sem rede e sem R2."""
import io
import pathlib
import tarfile

import pytest

from hoquei import contentor, leituras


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

    def etiquetas(self, prefixo):
        import hashlib
        return {k: hashlib.md5(v).hexdigest() for k, v in self.objectos.items() if k.startswith(prefixo)}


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
            "emblemas/1.webp": "img"}),
            # o balde já tem o que o arquivo tem: a reconciliação não envia nada
            f"{P}/agenda.json": b'{"velho": 1}', f"{P}/meta.json": b"{}", f"{P}/velho.json": b"{}"})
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

    def test_a_ronda_da_noite_reve_os_boletins_e_deixa_o_plano(self, tmp_path):
        """A das 23:30 do modo automático faz o que o fecho de produção faz, e diz ao Worker o que
        seguir amanhã."""
        from zoneinfo import ZoneInfo
        agenda = '{"jogos": [{"id": 5, "data": "2026-12-06", "hora": "14:00"}]}'
        balde = BaldeFalso({contentor.ESTADO: _estado({f"{P}/agenda.json": agenda})})
        pedidos = []
        m = contentor.ronda(balde, tmp_path, publicar=lambda a: pedidos.append(a) or 0,
                            prejogo=lambda a: 0, noite=True, ler_agenda=_sem_agenda,
                            agora=lambda: datetime(2026, 12, 5, 23, 30, tzinfo=ZoneInfo("Europe/Lisbon")))
        assert "--rever-boletins" in pedidos[0] and "--rever-merito" in pedidos[0]
        assert m["plano"] == [{"id": 5, "inicio": "2026-12-06T14:00:00+00:00"}]

    def test_a_ronda_de_dia_nao_reve_os_boletins(self, tmp_path):
        balde = BaldeFalso({contentor.ESTADO: _estado({f"{P}/agenda.json": '{"jogos": []}'})})
        pedidos = []
        contentor.ronda(balde, tmp_path, publicar=lambda a: pedidos.append(a) or 0, prejogo=lambda a: 0)
        assert "--rever-boletins" not in pedidos[0]

    def test_uma_ronda_que_falha_nao_escreve_nada(self, tmp_path):
        balde = BaldeFalso({contentor.ESTADO: _estado({f"{P}/meta.json": "{}"})})
        m = contentor.ronda(balde, tmp_path, publicar=lambda a: 2, prejogo=lambda a: 0)
        assert m["codigo"] == 2
        assert balde.ordem == []

    def test_uma_ronda_depois_das_voltas_do_objecto_nao_poe_resultados_para_tras(self, tmp_path, monkeypatch):
        """Passo 2b.2 (20/12/2026): no DEV as voltas correm no objecto e escrevem só no balde. O
        arquivo fica com a ficha de antes do jogo, e o `reconciliar` da ronda mandava-a para o balde
        por cima do 5–2 — o resultado andava para trás no site de testes até à volta seguinte, ou para
        sempre, se o jogo já tivesse acabado."""
        antes, depois = '{"golos": [0, 0]}', '{"golos": [5, 2]}'
        balde = BaldeFalso({contentor.ESTADO: _estado({f"{P}/match/7.json": antes, f"{P}/meta.json": "{}"}),
                            f"{P}/match/7.json": depois.encode(), f"{P}/meta.json": b"{}"})
        monkeypatch.setenv("DO_OBJECTO", "match/7.json")
        m = contentor.ronda(balde, tmp_path, publicar=lambda a: 0, prejogo=lambda a: 0)
        assert m["codigo"] == 0, m
        assert balde.objectos[f"{P}/match/7.json"] == depois.encode()
        assert f"{P}/match/7.json" not in balde.ordem
        # e o arquivo novo já o leva: o objecto pode tirá-lo da lista
        with tarfile.open(fileobj=io.BytesIO(balde.objectos[contentor.ESTADO]), mode="r:gz") as t:
            assert t.extractfile(f"{P}/match/7.json").read() == depois.encode()
        assert m["do_objecto"] == {"levados": ["match/7.json"], "no_arquivo": True}

    def test_uma_ronda_que_falha_nao_tira_nada_da_lista_do_objecto(self, tmp_path, monkeypatch):
        balde = BaldeFalso({contentor.ESTADO: _estado({f"{P}/meta.json": "{}"}), f"{P}/match/7.json": b"{}"})
        monkeypatch.setenv("DO_OBJECTO", "match/7.json")
        m = contentor.ronda(balde, tmp_path, publicar=lambda a: 2, prejogo=lambda a: 0)
        assert m["do_objecto"] == {"levados": ["match/7.json"], "no_arquivo": False}
        assert balde.ordem == []

    def test_a_lista_do_objecto_nao_sai_do_prefixo(self, tmp_path):
        balde = BaldeFalso({f"{P}/../../fora.json": b"x", f"{P}/match/7.json": b"{}", "/etc/x": b"x"})
        levados = contentor.trazer_do_objecto(balde, tmp_path, {"DO_OBJECTO": "../../fora.json,match/7.json,/etc/x,,match/9.json"})
        assert levados == ["match/7.json"]
        assert not (tmp_path / "v1" / "fora.json").exists()
        assert contentor.trazer_do_objecto(balde, tmp_path, {}) == []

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
        # o registo do intervalo vai para dentro do arquivo, e não para o `v1` público
        registo = argv[argv.index("--registo-intervalos") + 1]
        assert registo.endswith("medicoes/intervalos.jsonl") and "/v1/" not in registo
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

    def test_o_aviso_final_leva_os_pedidos(self, tmp_path):
        """Na noite de 17/12/2026, 4 das 5 corridas do ao vivo chegaram ao histórico do Worker sem
        pedidos nem tipos: o objecto não recebeu o fim do `exec`, e esses números só iam na última
        linha do `stdout`. O aviso final é o que chega sempre, e passa a levá-los."""
        balde, rel, avisos = self._balde(), Relogio(), []
        contados = {"pedidos": 12, "por_tipo": {"ficha": 11, "clasificacion": 1}, "memoria_pico_mib": 70.1}
        contentor.aovivo(balde, tmp_path, [7], relogio=rel, dormir=rel.dormir, avisar=avisos.append,
                         correr=_volta_ao_vivo([("1ª Parte", 1, ""), ("Jogo Terminado", 0, "")]),
                         numeros=lambda: contados)
        final = avisos[-1]
        assert final["fim"] == "todos os jogos escolhidos terminaram"
        assert final["pedidos"] == 12
        assert final["por_tipo"] == {"ficha": 11, "clasificacion": 1}
        # e só o final: os avisos de cada volta continuam pequenos
        assert all("pedidos" not in a for a in avisos[:-1])

    def test_o_main_conta_os_pedidos_no_aviso_final(self, tmp_path, monkeypatch):
        """O `main()` passa ao ciclo a mesma contagem que escreve na linha de medida."""
        vistos = {}

        def aovivo(balde, raiz, ids, **kw):
            vistos["numeros"] = kw["numeros"]()
            return {"codigo": 0, "fim": "x"}
        monkeypatch.setattr(contentor, "aovivo", aovivo)
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)
        assert contentor.main(["aovivo", "--raiz", str(tmp_path), "--jogos", "7"]) == 0
        assert vistos["numeros"]["pedidos"] == 0
        assert vistos["numeros"]["por_tipo"] == {}
        assert vistos["numeros"]["memoria_pico_mib"] > 0

    def test_em_producao_segue_todos_os_jogos_do_dia_a_um_pedido_por_segundo(self, tmp_path):
        """A fase 2 em produção (12/12/2026): sem `--so-jogos`, como o `aovivo.sh`, para um jogo
        remarcado para hoje depois da ronda da noite não ficar por seguir."""
        pedidos = []

        def correr(argv):
            pedidos.append(argv)
            print("a_decorrer=0\npor_vir=0\nproximo=")
            return 0
        rel = Relogio()
        contentor.aovivo(self._balde(), tmp_path, [7], relogio=rel, dormir=rel.dormir, correr=correr,
                         intervalo=1.0, todos=True)
        assert pedidos and all("--so-jogos" not in a for a in pedidos)
        assert all(a[a.index("--intervalo") + 1] == "1.0" for a in pedidos)

    def test_a_linha_de_comando_leva_o_intervalo_e_o_todos_ate_ao_ciclo(self, monkeypatch, tmp_path):
        visto = {}
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)
        monkeypatch.setattr(contentor, "aovivo", lambda *a, **k: visto.update(k) or {"codigo": 0})
        assert contentor.main(["aovivo", "--jogos", "7", "--intervalo", "1", "--todos", "--raiz", str(tmp_path)]) == 0
        assert visto["intervalo"] == 1.0 and visto["todos"] is True
        contentor.main(["aovivo", "--jogos", "7", "--raiz", str(tmp_path)])
        assert visto["intervalo"] == contentor.INTERVALO_PILOTO and visto["todos"] is False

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


class TestUmaVoltaQueFalha:
    """16/12/2026: uma excepção numa volta matava o ciclo inteiro, com jogos a decorrer, e o erro
    não ficava em sítio nenhum que se lesse depois."""

    def _balde(self):
        return BaldeFalso({contentor.ESTADO: _estado({f"{P}/agenda.json": "{}"})})

    def test_uma_volta_que_falha_nao_para_a_corrida_e_fica_escrita(self, tmp_path):
        boa = _volta_ao_vivo([("1ª Parte", 1, ""), ("Jogo Terminado", 0, "")])
        voltas = iter([boa, "falha", boa])

        def correr(argv):
            f = next(voltas)
            if f == "falha":
                raise RuntimeError("falhou: partido.asp {'id': 7} (ReadTimeout)")
            return f(argv)
        rel, avisos = Relogio(), []
        m = contentor.aovivo(self._balde(), tmp_path, [7], relogio=rel, dormir=rel.dormir,
                             avisar=avisos.append, correr=correr)
        assert m["fim"] == "todos os jogos escolhidos terminaram" and m["codigo"] == 0
        assert m["voltas"] == 3 and m["falhas"] == 1
        assert m["erro"].startswith("RuntimeError: falhou: partido.asp") and m["erro_na_volta"] == 2
        # o aviso da volta diz o quê e onde, e o registo guarda o rasto
        aviso = next(a for a in avisos if "erro" in a and "fim" not in a)
        assert aviso["volta"] == 2 and aviso["falhas_seguidas"] == 1
        # o sítio é o nosso código mais fundo, e não o do teste nem o de uma biblioteca
        assert aviso["onde"].startswith("contentor.py:") and aviso["onde"].endswith("em volta_do_ciclo")
        linha = json.loads((tmp_path / contentor.REGISTO_ERROS).read_text().splitlines()[0])
        assert linha["volta"] == 2 and "Traceback" in linha["rasto"] and linha["t"]
        # e vai dentro do arquivo, que é por onde sobrevive ao contentor
        assert "medicoes/erros.jsonl" in tarfile.open(fileobj=io.BytesIO(contentor.fechar(tmp_path))).getnames()

    def test_dez_voltas_seguidas_a_falhar_desistem_com_o_erro(self, tmp_path):
        def correr(argv):
            raise OSError("R2 recusou")
        rel = Relogio()
        m = contentor.aovivo(self._balde(), tmp_path, [7], relogio=rel, dormir=rel.dormir, correr=correr)
        assert m["codigo"] == 1 and m["voltas"] == contentor.FALHAS_SEGUIDAS_MAX
        assert m["fim"] == f"{contentor.FALHAS_SEGUIDAS_MAX} voltas seguidas a falhar"
        assert m["erro"] == "OSError: R2 recusou"
        assert len((tmp_path / contentor.REGISTO_ERROS).read_text().splitlines()) == contentor.FALHAS_SEGUIDAS_MAX

    def test_uma_falha_fora_do_ciclo_diz_onde_na_linha_de_medida(self, monkeypatch, tmp_path, capsys):
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)

        def rebenta(*a, **k):
            raise KeyError("ESTADO")
        monkeypatch.setattr(contentor, "ronda", rebenta)
        assert contentor.main(["ronda", "--raiz", str(tmp_path)]) == 1
        saida = capsys.readouterr()
        medida = json.loads(saida.out.strip().splitlines()[-1])["ronda"]
        assert medida["erro"] == "KeyError: 'ESTADO'" and medida["onde"].endswith("em main")
        # o rasto vai para o stderr, que o Worker guarda em `saida`
        assert "Traceback" in saida.err


class TestAMedidaNaoPrendeAsFontes:
    """Até 06/12/2026 o `main` guardava cada `Fonte` para somar os pedidos no fim — uma por volta
    no ciclo ao vivo, cada uma com o seu cliente `httpx`. No piloto a memória subiu 0,7 MiB por
    volta. Conta-se à saída, e a `Fonte` fica livre para o coletor."""

    def test_soma_os_pedidos_de_todas_as_voltas_sem_guardar_nenhuma(self, tmp_path, monkeypatch, capsys):
        import gc
        import weakref

        from hoquei import cli
        vivas = []

        def tres_voltas(_balde, _raiz, **_):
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


def _voltas_de_varios(fins_por_volta: dict[int, list[int]], decorrer=1, boletim_na=None):
    """Um `cli aovivo` falso para vários jogos: na volta N terminam os jogos de `fins_por_volta[N]`.
    Responde também ao `cli fichas`: o boletim aparece à tentativa `boletim_na[id]` (1 = à primeira);
    sem entrada, nunca aparece. Guarda as fichas pedidas em `correr.fichas`."""
    estado = {"volta": 0}
    boletim_na = boletim_na or {}
    tentativa: dict[int, int] = {}

    def correr(argv):
        destino = __import__("pathlib").Path(argv[argv.index("--destino") + 1])
        (destino / "match").mkdir(exist_ok=True)
        if argv[0] == "fichas":
            ids = [int(x) for x in argv[argv.index("--ids") + 1].split(",")]
            correr.fichas.append(ids)
            for i in ids:
                tentativa[i] = tentativa.get(i, 0) + 1
                tem = tentativa[i] >= boletim_na.get(i, 99)
                (destino / "match" / f"{i}.json").write_text(json.dumps(
                    {"estado": "Jogo Terminado", "boletim": {"x": 1} if tem else None}))
            return 0
        estado["volta"] += 1
        for i in fins_por_volta.get(estado["volta"], []):
            (destino / "match" / f"{i}.json").write_text(json.dumps({"estado": "Jogo Terminado", "boletim": None}))
        print(f"a_decorrer={decorrer}\npor_vir=0\nproximo=")
        return 0
    correr.fichas = []
    return correr


def _sem_agenda(_id_temp):
    raise RuntimeError("a agenda da fonte não responde neste teste")


class TestAFichaDepoisDoJogo:
    """**A6** (17/12/2026): o boletim chega minutos depois do apito, e vai buscá-lo a ficha desse
    jogo, de 10 em 10 min e 4 vezes no máximo — e não uma ronda completa 40 min depois do bloco."""

    def _balde(self):
        return BaldeFalso({contentor.ESTADO: _estado({f"{P}/agenda.json": '{"jogos": []}'})})

    def _correr(self, tmp_path, jogos, correr, **k):
        rel = Relogio()
        m = contentor.aovivo(self._balde(), tmp_path, jogos, relogio=rel, dormir=rel.dormir, rondas=True,
                             correr=correr, ler_agenda=_sem_agenda,
                             fazer_ronda=lambda *a, **kw: pytest.fail("não há ronda completa no ao vivo"), **k)
        return m, rel

    def test_o_boletim_a_segunda_ficha_custa_duas_e_sai(self, tmp_path):
        correr = _voltas_de_varios({3: [7]}, boletim_na={7: 2})
        m, rel = self._correr(tmp_path, [7], correr)
        assert correr.fichas == [[7], [7]]
        assert m["fichas_depois_dos_jogos"] == 2 and m["sem_boletim"] == []
        assert m["fim"] == "todos os jogos escolhidos terminaram"
        # terminou na 3.ª volta (t=60 s): a primeira ficha 10 min depois, a segunda 20
        assert 60 + 2 * leituras.FICHA_CADA_S <= rel.t < 60 + 2 * leituras.FICHA_CADA_S + 2 * contentor.VOLTA_S

    def test_sem_boletim_desiste_a_quarta(self, tmp_path):
        correr = _voltas_de_varios({3: [7]})
        m, _ = self._correr(tmp_path, [7], correr)
        assert correr.fichas == [[7]] * leituras.FICHA_TENTATIVAS
        assert m["sem_boletim"] == [7], "o que não chegou fica escrito, e a noite trata dele"

    def test_dois_jogos_que_acabam_juntos_vao_no_mesmo_pedido_de_fichas(self, tmp_path):
        correr = _voltas_de_varios({3: [7, 8]}, boletim_na={7: 1, 8: 1})
        m, _ = self._correr(tmp_path, [7, 8], correr)
        assert correr.fichas == [[7, 8]]
        assert m["fichas_depois_dos_jogos"] == 2

    def test_com_o_boletim_ja_na_ultima_ficha_nao_se_pede_nada(self, tmp_path):
        """Fora das provas com Mérito, o boletim que o ciclo ao vivo já trouxe chega."""
        def correr(argv):
            destino = __import__("pathlib").Path(argv[argv.index("--destino") + 1])
            (destino / "match").mkdir(exist_ok=True)
            assert argv[0] != "fichas", "pediu uma ficha que já tinha o boletim"
            (destino / "match" / "7.json").write_text(json.dumps({"estado": "Jogo Terminado", "boletim": {"x": 1}}))
            print("a_decorrer=0\npor_vir=0\nproximo=")
            return 0
        m, _ = self._correr(tmp_path, [7], correr)
        assert m["fichas_depois_dos_jogos"] == 0 and m["voltas"] == 1

    def test_sem_o_modo_automatico_nao_ha_fichas_e_sai_logo(self, tmp_path):
        rel = Relogio()
        correr = _voltas_de_varios({3: [7]})
        m = contentor.aovivo(self._balde(), tmp_path, [7], relogio=rel, dormir=rel.dormir, correr=correr,
                             ler_agenda=lambda _: pytest.fail("sem o modo automático não se lê a agenda"))
        assert m["voltas"] == 3 and correr.fichas == []

    def test_um_jogo_que_ja_vinha_terminado_nao_pede_ficha_outra_vez(self, tmp_path):
        balde = BaldeFalso({contentor.ESTADO: _estado({
            f"{P}/agenda.json": '{"jogos": []}', f"{P}/match/7.json": '{"estado": "Jogo Terminado"}'})})
        rel = Relogio()
        correr = _voltas_de_varios({2: [8]}, boletim_na={8: 1})
        contentor.aovivo(balde, tmp_path, [7, 8], relogio=rel, dormir=rel.dormir, rondas=True,
                         correr=correr, ler_agenda=_sem_agenda)
        assert correr.fichas == [[8]]


def _pagina_da_agenda():
    from conftest import _ler
    return _ler("apl-agenda-2026-12-16.html")


def _arvore_de_16_12(sem=()):
    """A nossa agenda igual à da fonte de 16/12/2026, menos os jogos `sem`, e a lista das provas."""
    from hoquei.parsers.agenda import agenda
    lidos, _ = agenda(_pagina_da_agenda())
    nomes = sorted({x.prova for x in lidos})
    nossa = [{"id": x.jogo.id, "prova": x.prova, "comp": 500 + nomes.index(x.prova),
              "data": x.jogo.data.isoformat(), "hora": x.jogo.hora.strftime("%H:%M"),
              "casa": x.jogo.casa, "fora": x.jogo.fora, "gc": x.jogo.golos_casa, "gf": x.jogo.golos_fora}
             for x in lidos if x.jogo.casa != "-" and x.jogo.id not in sem]
    provas = [{"id": 500 + i, "nome": n, "categoria": "X"} for i, n in enumerate(nomes)]
    return {f"{P}/agenda.json": json.dumps({"jogos": nossa}),
            f"{P}/competitions.json": json.dumps({"temporada": 5, "competicoes": provas})}


def _quarta(h=23, m=30):
    from zoneinfo import ZoneInfo
    return datetime(2026, 12, 16, h, m, tzinfo=ZoneInfo("Europe/Lisbon"))


class TestANoiteLeAAgenda:
    """**A4** (17/12/2026): a ronda da noite lê a agenda da fonte, e os calendários só das provas
    que ela aponta — ver `leituras.da_noite`."""

    def _noite(self, tmp_path, ficheiros, ler):
        balde = BaldeFalso({contentor.ESTADO: _estado(ficheiros)})
        pedidos = []
        m = contentor.ronda(balde, tmp_path, publicar=lambda a: pedidos.append(a) or 0,
                            prejogo=lambda a: 0, noite=True, agora=_quarta, ler_agenda=ler)
        return m, pedidos[0], balde

    def test_com_a_agenda_igual_nao_le_calendario_nenhum(self, tmp_path):
        m, argv, balde = self._noite(tmp_path, _arvore_de_16_12(), lambda _: _pagina_da_agenda())
        assert argv[argv.index("--calendarios") + 1] == "nenhum"
        assert "--competicoes-do-disco" in argv and "--rever-boletins" in argv
        assert m["leitura"] == "a agenda da fonte bate com a nossa" and m["calendarios"] == 0
        # o registo viaja no arquivo, com a comparação e a decisão
        with tarfile.open(fileobj=io.BytesIO(balde.objectos[contentor.ESTADO]), mode="r:gz") as t:
            linha = json.loads(t.extractfile(contentor.REGISTO_AGENDA).read().decode().splitlines()[-1])
        assert linha["momento"] == "noite" and linha["iguais"] == 48
        assert linha["decisao"]["calendarios"] == []

    def test_um_jogo_que_falta_le_so_a_prova_dele(self, tmp_path):
        m, argv, _ = self._noite(tmp_path, _arvore_de_16_12(sem={10345}), lambda _: _pagina_da_agenda())
        assert len(argv[argv.index("--calendarios") + 1].split(",")) == 1
        assert m["calendarios"] == 1

    def test_a_agenda_que_falha_le_todos_e_fica_escrito_porque(self, tmp_path):
        m, argv, balde = self._noite(tmp_path, _arvore_de_16_12(), _sem_agenda)
        assert "--calendarios" not in argv and "--competicoes-do-disco" not in argv
        assert m["calendarios"] == "todos" and "não se leu" in m["leitura"]
        with tarfile.open(fileobj=io.BytesIO(balde.objectos[contentor.ESTADO]), mode="r:gz") as t:
            erros = t.extractfile(contentor.REGISTO_ERROS).read().decode()
        assert "a agenda da fonte não responde" in erros, "a falha fica com o rasto, no arquivo"

    def test_a_ronda_de_dia_nao_le_a_agenda(self, tmp_path):
        balde = BaldeFalso({contentor.ESTADO: _estado(_arvore_de_16_12())})
        pedidos = []
        contentor.ronda(balde, tmp_path, publicar=lambda a: pedidos.append(a) or 0, prejogo=lambda a: 0,
                        ler_agenda=lambda _: pytest.fail("a ronda do botão é a de sempre"))
        assert "--calendarios" not in pedidos[0]


class TestOInicioDoBloco:
    """**A3** (17/12/2026): 1 pedido à agenda no arranque de cada corrida do ao vivo."""

    def _correr(self, tmp_path, ficheiros, ler, rondas_feitas, agora=lambda: _quarta(19, 0)):
        balde = BaldeFalso({contentor.ESTADO: _estado(ficheiros)})
        rel = Relogio()

        def fazer_ronda(b, r, extra=()):
            rondas_feitas.append(list(extra))
            return {"codigo": 0}
        return contentor.aovivo(balde, tmp_path, [7], relogio=rel, dormir=rel.dormir, rondas=True,
                                correr=_voltas_de_varios({1: [7]}, boletim_na={7: 1}), ler_agenda=ler,
                                fazer_ronda=fazer_ronda, agora_lisboa=agora)

    def test_sem_mudancas_hoje_so_custa_a_agenda(self, tmp_path):
        feitas = []
        m = self._correr(tmp_path, _arvore_de_16_12(), lambda _: _pagina_da_agenda(), feitas)
        assert feitas == []
        assert m["inicio_do_bloco"] == {"agenda": "lida"} and "plano" not in m

    def test_um_jogo_de_hoje_que_entrou_le_a_prova_dele_sem_tabelas_nem_fichas(self, tmp_path):
        feitas = []
        m = self._correr(tmp_path, _arvore_de_16_12(sem={10345}), lambda _: _pagina_da_agenda(), feitas)
        assert len(feitas) == 1
        extra = feitas[0]
        assert len(extra[extra.index("--calendarios") + 1].split(",")) == 1
        assert extra[extra.index("--tabelas") + 1] == "nenhuma"
        assert extra[extra.index("--fichas") + 1] == "so-reler"
        assert "plano" in m, "o despertador tem de passar a seguir o jogo que entrou"

    def test_uma_corrida_relancada_no_mesmo_bloco_nao_pergunta_outra_vez(self, tmp_path):
        arvore = _arvore_de_16_12()
        arvore[contentor.REGISTO_AGENDA] = json.dumps(
            {"t": datetime.now(__import__("datetime").timezone.utc).isoformat(), "momento": "bloco"}) + "\n"
        m = self._correr(tmp_path, arvore, lambda _: pytest.fail("perguntou outra vez"), [])
        assert m["inicio_do_bloco"]["agenda"].startswith("lida há 0 min")

    def test_a_agenda_que_falha_nao_impede_o_ao_vivo(self, tmp_path):
        feitas = []
        m = self._correr(tmp_path, _arvore_de_16_12(), _sem_agenda, feitas)
        assert feitas == [] and m["inicio_do_bloco"]["agenda"] == "não se leu"
        assert m["terminados"] == [7], "o ao vivo seguiu o jogo na mesma"


class TestOPlanoDaAgenda:
    """A ronda da noite deixa ao Worker os jogos a seguir: o desenho do dono a 06/12/2026."""

    def _agenda(self, tmp_path, jogos, terminados=()):
        d = tmp_path / "v1"
        (d / "match").mkdir(parents=True)
        (d / "agenda.json").write_text(json.dumps({"jogos": jogos}))
        for i in terminados:
            (d / "match" / f"{i}.json").write_text('{"estado": "Jogo Terminado"}')
        return d

    def test_os_jogos_de_amanha_com_a_hora_em_utc_e_sem_os_terminados(self, tmp_path):
        from zoneinfo import ZoneInfo
        agora = datetime(2026, 12, 5, 23, 30, tzinfo=ZoneInfo("Europe/Lisbon"))
        d = self._agenda(tmp_path, [
            {"id": 1, "data": "2026-12-06", "hora": "14:30"},
            {"id": 2, "data": "2026-12-06", "hora": "10:00"},
            {"id": 3, "data": "2026-12-05", "hora": "21:30"},          # terminado
            {"id": 4, "data": "2026-12-08", "hora": "20:00"},          # para lá das 36 h
            {"id": 5, "data": "2026-12-06", "hora": None},             # sem hora: não se segue
            {"id": 6, "data": "2026-07-06", "hora": "14:30"},          # horário de verão, passado
        ], terminados=[3])
        assert contentor.plano_da_agenda(d, agora) == [
            {"id": 2, "inicio": "2026-12-06T10:00:00+00:00"},
            {"id": 1, "inicio": "2026-12-06T14:30:00+00:00"},
        ]

    def test_no_verao_a_hora_de_lisboa_e_uma_hora_a_mais_que_a_utc(self, tmp_path):
        from zoneinfo import ZoneInfo
        agora = datetime(2027, 4, 2, 23, 30, tzinfo=ZoneInfo("Europe/Lisbon"))
        d = self._agenda(tmp_path, [{"id": 9, "data": "2027-04-03", "hora": "15:00"}])
        assert contentor.plano_da_agenda(d, agora) == [{"id": 9, "inicio": "2027-04-03T14:00:00+00:00"}]

    def test_sem_agenda_o_plano_e_vazio_e_nao_rebenta(self, tmp_path):
        assert contentor.plano_da_agenda(tmp_path, datetime(2026, 12, 5, 23, 30)) == []


class TestASementeEOCaminhoDeVolta:
    """A troca de 13/12/2026: o arquivo nasce do git, e volta ao git se for preciso."""

    def _arvore(self, raiz, texto="{}"):
        (raiz / "v1" / "aplisboa" / "2026-27").mkdir(parents=True)
        (raiz / "v1" / "aplisboa" / "2026-27" / "agenda.json").write_text(texto)
        (raiz / "emblemas").mkdir()
        (raiz / "emblemas" / "0.webp").write_bytes(b"x")

    def test_semeia_o_arquivo_a_partir_da_arvore_do_git(self, tmp_path):
        self._arvore(tmp_path)
        balde = BaldeFalso()
        assert contentor.semear(balde, tmp_path)["codigo"] == 0
        fora = tmp_path / "fora"
        contentor.abrir(balde.objectos[contentor.ESTADO], fora)
        assert (fora / "v1" / "aplisboa" / "2026-27" / "agenda.json").read_text() == "{}"
        assert (fora / "emblemas" / "0.webp").exists()

    def test_nao_se_poe_por_cima_de_um_arquivo_que_ja_exista(self, tmp_path):
        self._arvore(tmp_path)
        balde = BaldeFalso({contentor.ESTADO: b"o mais novo"})
        assert contentor.semear(balde, tmp_path)["codigo"] == 3
        assert balde.objectos[contentor.ESTADO] == b"o mais novo"
        assert contentor.semear(balde, tmp_path, por_cima=True)["codigo"] == 0
        assert balde.objectos[contentor.ESTADO] != b"o mais novo"

    def test_sem_arvore_nao_semeia_nada(self, tmp_path):
        balde = BaldeFalso()
        assert contentor.semear(balde, tmp_path)["codigo"] == 2
        assert contentor.ESTADO not in balde.objectos

    def test_o_caminho_de_volta_poe_o_arquivo_do_balde_sobre_o_git(self, tmp_path):
        novo = tmp_path / "novo"
        self._arvore(novo, '{"jogos": [1]}')
        balde = BaldeFalso()
        contentor.semear(balde, novo)
        git = tmp_path / "git"
        self._arvore(git, "{}")
        assert contentor.trazer(balde, git)["codigo"] == 0
        assert (git / "v1" / "aplisboa" / "2026-27" / "agenda.json").read_text() == '{"jogos": [1]}'

    def test_sem_arquivo_no_balde_nao_traz_nada(self, tmp_path):
        assert contentor.trazer(BaldeFalso(), tmp_path)["codigo"] == 3


class TestAMedicaoDosIntervalos:
    def test_o_registo_viaja_no_arquivo_e_le_se_sem_pedidos(self, tmp_path):
        (tmp_path / "v1").mkdir()
        (tmp_path / "medicoes").mkdir()
        (tmp_path / "medicoes" / "intervalos.jsonl").write_text(
            '{"t": "2026-12-20T10:00:00+00:00", "id": 1, "escalao": "SUB-15", "evento": "entrou"}\n'
            '{"t": "2026-12-20T10:12:00+00:00", "id": 1, "escalao": "SUB-15", "evento": "saiu"}\n')
        balde = BaldeFalso({contentor.ESTADO: contentor.fechar(tmp_path)})
        r = contentor.medir_intervalos(balde, tmp_path / "fora")
        assert r["codigo"] == 0 and r["por_escalao"]["SUB-15"]["mediana_min"] == 12.0
        assert balde.ordem == []                       # não escreveu nada no balde


class TestOPulso:
    """19/12/2026: as 6 corridas do ao vivo de sábado morreram no minuto em que a ronda depois dos
    jogos arrancava — 2 a 3 min sem nenhum pedido ao Worker, e o objecto despejado."""

    def test_da_sinal_de_vida_ate_mandarem_parar(self):
        import threading
        parar, sinais = threading.Event(), []

        def enviar():
            sinais.append(1)
            if len(sinais) == 3:
                parar.set()
        contentor._pulsar(parar, enviar=enviar, cada=0.001)
        assert len(sinais) == 3

    def test_o_ao_vivo_pulsa_a_meio_de_um_passo_longo(self, tmp_path, monkeypatch):
        """Um passo de "2 min" (aqui 0,2 s) sem avisos ainda leva pulsos ao Worker."""
        import time as t
        sinais = []
        monkeypatch.setattr(contentor, "PULSO_S", 0.02)
        monkeypatch.setattr(contentor, "_pulso_ao_worker", lambda: sinais.append(t.monotonic()))
        orig = contentor._pulsar
        monkeypatch.setattr(contentor, "_pulsar",
                            lambda parar, *, enviar: orig(parar, enviar=enviar, cada=0.02))

        def aovivo(balde, raiz, ids, **kw):
            t.sleep(0.2)                       # a ronda depois dos jogos, sem avisar ninguém
            return {"codigo": 0, "fim": "x"}
        monkeypatch.setattr(contentor, "aovivo", aovivo)
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)
        assert contentor.main(["aovivo", "--raiz", str(tmp_path), "--jogos", "7"]) == 0
        assert len(sinais) >= 3
        # e pára com a tarefa
        n = len(sinais)
        t.sleep(0.1)
        assert len(sinais) == n

    def test_a_ronda_nao_pulsa(self, tmp_path, monkeypatch):
        """A ronda corre logo no arranque, com o objecto seguro pelo `waitUntil` dos 15 min."""
        sinais = []
        monkeypatch.setattr(contentor, "_pulso_ao_worker", lambda: sinais.append(1))
        monkeypatch.setattr(contentor, "ronda", lambda *a, **k: {"codigo": 0})
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)
        assert contentor.main(["ronda", "--raiz", str(tmp_path)]) == 0
        assert sinais == []

    def test_o_worker_tem_a_porta_do_pulso(self):
        """O contentor e o Worker publicam-se juntos, mas são dois ficheiros: um pulso para uma
        porta que não existe dava 404 em silêncio, e o objecto voltava a ser despejado."""
        import inspect
        import pathlib
        worker = (pathlib.Path(__file__).parents[2] / "worker/raspador/src/index.js").read_text()
        assert "pathname === '/pulso'" in worker
        assert "/pulso" in inspect.getsource(contentor._pulso_ao_worker)

    def test_o_pulso_diz_ha_quanto_tempo_o_ciclo_nao_trabalha(self, monkeypatch):
        """É o que deixa o vigia do Worker distinguir a ronda depois dos jogos, que pede de
        segundo a segundo, de um processo encravado que só o fio do pulso mantém a falar."""
        enviados = []
        monkeypatch.setenv("WORKER", "https://w")
        monkeypatch.setenv("CHAVE", "k")
        monkeypatch.setattr(contentor.httpx, "post", lambda url, **kw: enviados.append((url, kw["json"])))
        monkeypatch.setitem(contentor._ATIVIDADE, "em", contentor.time.monotonic() - 42)
        contentor._pulso_ao_worker()
        assert enviados[0][0] == "https://w/pulso"
        assert enviados[0][1]["parado_s"] in (42, 43)
        contentor._avisar_o_worker({"volta": 1})          # uma volta avisada é trabalho
        contentor._pulso_ao_worker()
        assert enviados[-1][1]["parado_s"] == 0

    def test_cada_pedido_a_fonte_conta_como_trabalho_e_a_excepcao_avisa_o_fim(self, tmp_path, monkeypatch):
        avisos = []
        monkeypatch.setattr(contentor, "_avisar_o_worker", avisos.append)
        monkeypatch.setattr(contentor, "_pulso_ao_worker", lambda: None)
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)
        vistos = []

        def aovivo(balde, raiz, ids, **kw):
            monkeypatch.setitem(contentor._ATIVIDADE, "em", 0.0)
            contentor.cli.Fonte._obter(object(), "x")  # o original foi trocado por um que conta
            vistos.append(contentor._ATIVIDADE["em"])
            raise RuntimeError("o R2 recusou")
        monkeypatch.setattr(contentor.cli.Fonte, "_obter", lambda self, *a, **k: b"")
        monkeypatch.setattr(contentor, "aovivo", aovivo)
        assert contentor.main(["aovivo", "--raiz", str(tmp_path), "--jogos", "7"]) == 1
        assert vistos[0] > 0
        assert avisos[-1]["fim"] == "erro" and "o R2 recusou" in avisos[-1]["erro"]


def test_as_fichas_por_ler_chegam_ao_aviso_da_volta():
    l = contentor._linhas_do_aovivo("a_decorrer=2\npor_ler=1,9999\npor_vir=0\nproximo=\n")
    assert l["por_ler"] == [1, 9999] and l["a_decorrer"] == 2
    assert contentor._linhas_do_aovivo("a_decorrer=0\n")["por_ler"] == []



class TestOR2IgualAoArquivo:
    """19/12/2026: um ficheiro cujo envio falhasse nunca mais se reenviava — a volta seguinte já o
    via no retrato do início. Uma tabela velha ou um jogo "a decorrer" para sempre no site."""

    def test_a_reconciliacao_envia_o_que_falta_ou_difere_e_nao_apaga_nada(self, tmp_path):
        d = tmp_path / P
        d.mkdir(parents=True)
        (d / "comp").mkdir()
        (d / "comp/1.json").write_text('{"tabela": "nova"}')
        (d / "match").mkdir()
        (d / "match/2.json").write_text('{"igual": 1}')
        balde = BaldeFalso({f"{P}/comp/1.json": b'{"tabela": "velha"}', f"{P}/match/2.json": b'{"igual": 1}',
                            f"{P}/so_no_r2.json": b"{}"})
        r = contentor.reconciliar(balde, tmp_path)
        assert r["reenviados"] == 1 and r["falhados"] == 0
        assert balde.objectos[f"{P}/comp/1.json"] == b'{"tabela": "nova"}'
        assert f"{P}/so_no_r2.json" in balde.objectos

    def test_uma_listagem_que_falha_nao_para_a_tarefa(self, tmp_path):
        class SemLista(BaldeFalso):
            def etiquetas(self, prefixo):
                raise RuntimeError("listar: 503")
        assert "503" in contentor.reconciliar(SemLista(), tmp_path)["erro"]

    def test_o_ao_vivo_reenvia_na_volta_seguinte_o_que_falhou(self, tmp_path, monkeypatch):
        balde = BaldeFalso({contentor.ESTADO: _estado({f"{P}/agenda.json": "{}"}), f"{P}/agenda.json": b"{}"})
        falhar = {"vezes": 1}
        por = balde.por

        def por_que_falha(chave, corpo, tipo):
            if chave.endswith("match/7.json") and falhar["vezes"]:
                falhar["vezes"] -= 1
                raise RuntimeError("PUT: 500")
            por(chave, corpo, tipo)
        balde.por = por_que_falha
        voltas = {"n": 0}

        def correr(argv):
            destino = __import__("pathlib").Path(argv[argv.index("--destino") + 1])
            voltas["n"] += 1
            if voltas["n"] == 1:           # só a primeira volta muda o jogo
                (destino / "match").mkdir(exist_ok=True)
                (destino / "match/7.json").write_text('{"resultado": "2-1"}')
            return 0
        m = contentor.aovivo(balde, tmp_path, [7], correr=correr, dormir=lambda s: None,
                             relogio=iter(range(0, 10**6, 40)).__next__, horas_max=0.05)
        assert balde.objectos[f"{P}/match/7.json"] == b'{"resultado": "2-1"}'
        assert m["por_enviar"] == []

class TestOPlanoNuncaSePerde:
    """19/12/2026: uma ronda da noite que falhasse não deixava plano, e o dia seguinte passava
    sem ao vivo."""

    def _agenda(self, raiz, jogos):
        import json
        d = raiz / contentor.PREFIXO
        d.mkdir(parents=True, exist_ok=True)
        (d / "agenda.json").write_text(json.dumps({"jogos": jogos}))

    def test_a_ronda_que_falha_deixa_o_plano_da_agenda_em_disco(self, tmp_path, monkeypatch):
        from datetime import datetime
        self._agenda(tmp_path, [{"id": 7, "data": "2026-12-20", "hora": "10:00"}])
        monkeypatch.setattr(contentor.cli, "_agora", lambda: datetime(2026, 12, 19, 23, 30, tzinfo=contentor.cli.LISBOA))
        medida = {"codigo": 2, "erro": "a ronda falhou — nada foi escrito no balde"}
        contentor._plano_mesmo_sem_ronda(medida, tmp_path)
        assert [j["id"] for j in medida["plano"]] == [7]
        assert "não acabou bem" in medida["plano_de"]

    def test_sem_arquivo_aberto_nao_se_inventa_plano(self, tmp_path):
        medida = {"codigo": 3, "erro": "o balde não tem o arquivo"}
        contentor._plano_mesmo_sem_ronda(medida, tmp_path)
        assert "plano" not in medida

    def test_o_plano_da_ronda_que_correu_bem_nao_se_troca(self, tmp_path):
        self._agenda(tmp_path, [{"id": 7, "data": "2026-12-20", "hora": "10:00"}])
        medida = {"codigo": 0, "plano": []}
        contentor._plano_mesmo_sem_ronda(medida, tmp_path)
        assert medida == {"codigo": 0, "plano": []}

    def test_a_ronda_que_rebenta_manda_o_plano_pelo_aviso_final(self, tmp_path, monkeypatch):
        from datetime import datetime
        self._agenda(tmp_path, [{"id": 7, "data": "2026-12-20", "hora": "10:00"}])
        monkeypatch.setattr(contentor.cli, "_agora", lambda: datetime(2026, 12, 19, 23, 30, tzinfo=contentor.cli.LISBOA))
        avisos = []
        monkeypatch.setattr(contentor, "_avisar_o_worker", avisos.append)
        monkeypatch.setattr(contentor, "_pulso_ao_worker", lambda: None)
        monkeypatch.setattr(contentor.r2, "_balde_do_ambiente", lambda: None)

        def ronda(*a, **k):
            raise RuntimeError("a APL não respondeu")
        monkeypatch.setattr(contentor, "ronda", ronda)
        assert contentor.main(["ronda", "--raiz", str(tmp_path)]) == 1
        assert avisos[-1]["fim"] == "ronda"
        assert [j["id"] for j in avisos[-1]["plano"]] == [7]


class TestOFechoChamadoPeloObjecto:
    """Passo 2b.3 (20/12/2026): com as voltas no objecto, o contentor só arranca quando um jogo
    acaba. O objecto continua a escrever o calendário, a agenda e o meta durante o fecho, e por isso
    o fecho não os envia — devolve os campos que mudou."""

    def _balde(self, calendario_no_balde=None):
        comp = {"competicao": {"nome": "X"}, "jogos": [{"id": 1, "golos_casa": 2}], "classificacao": []}
        arvore = {f"{P}/comp/7.json": json.dumps(comp, ensure_ascii=False, indent=1),
                  f"{P}/agenda.json": json.dumps({"jogos": [{"id": 1, "comp": 7}, {"id": 2, "comp": 7}]}),
                  f"{P}/meta.json": json.dumps({"tabelas_incompletas": []}, indent=1),
                  f"{P}/match/1.json": json.dumps({"id": 1, "estado": "Jogo Terminado"})}
        objectos = {contentor.ESTADO: _estado(arvore)}
        # o objecto escreveu entretanto o 2–1 do jogo 2 no calendário: o balde é mais novo do que o arquivo
        objectos[f"{P}/comp/7.json"] = (calendario_no_balde or json.dumps(
            {**comp, "jogos": [*comp["jogos"], {"id": 2, "golos_casa": 2, "golos_fora": 1}]}, indent=1)).encode()
        return BaldeFalso(objectos)

    @staticmethod
    def _cli(chamadas):
        def correr(argv):
            chamadas.append(argv)
            destino = pathlib.Path(argv[argv.index("--destino") + 1])
            if argv[0] == "fechar":
                alvo = destino / "comp" / "7.json"
                d = json.loads(alvo.read_text())
                d["classificacao"] = [{"grupo": "A", "linhas": [{"equipa": "A", "racio": 0.0}]}]
                alvo.write_text(json.dumps(d, ensure_ascii=False, indent=1))
                (destino / "scorers").mkdir(exist_ok=True)
                (destino / "scorers" / "7.json").write_text('{"marcadores": []}')
            if argv[0] == "fichas":
                (destino / "match" / "1.json").write_text(json.dumps({"id": 1, "boletim": {"x": 1}}))
                ag = json.loads((destino / "agenda.json").read_text())
                ag["jogos"][0]["merito"] = {"casa": [1, 0]}
                (destino / "agenda.json").write_text(json.dumps(ag))
            return 0
        return correr

    def test_envia_so_o_que_e_seu_e_devolve_os_campos_do_calendario(self, tmp_path, monkeypatch):
        monkeypatch.setenv("DO_OBJECTO", "comp/7.json")
        balde, chamadas = self._balde(), []
        m = contentor.fecho(balde, tmp_path, [7], [1], correr=self._cli(chamadas))
        assert m["codigo"] == 0, m
        assert [c[0] for c in chamadas] == ["fechar", "fichas"]
        assert m["enviados"] == ["match/1.json", "scorers/7.json"]
        # o calendário, a agenda e o meta não saem daqui: o 2–1 que o objecto escreveu fica no balde
        assert f"{P}/comp/7.json" not in balde.ordem and f"{P}/agenda.json" not in balde.ordem
        assert b'"golos_fora": 1' in balde.objectos[f"{P}/comp/7.json"]
        # e o arquivo não se guarda: as voltas escreveram durante o fecho
        assert contentor.ESTADO not in balde.ordem
        r = m["remendos"]
        assert r["comp/7.json"] == {"classificacao": [{"grupo": "A", "linhas": [{"equipa": "A", "racio": 0.0}]}]}
        assert r["agenda.json"] == {"jogos": {"1": {"merito": {"casa": [1, 0]}}}}
        assert m["concluidos"] == [1]

    def test_partiu_do_calendario_do_balde_e_nao_do_arquivo(self, tmp_path, monkeypatch):
        """Sem o `trazer_do_objecto`, a nossa tabela contava sem o 2–1 do jogo 2."""
        monkeypatch.setenv("DO_OBJECTO", "comp/7.json")
        vistos = []

        def correr(argv):
            vistos.append(json.loads((pathlib.Path(argv[argv.index("--destino") + 1]) / "comp" / "7.json").read_text()))
            return 0
        contentor.fecho(self._balde(), tmp_path, [7], [], correr=correr)
        assert [j["id"] for j in vistos[0]["jogos"]] == [1, 2]

    def test_o_cli_que_falha_diz_onde(self, tmp_path):
        m = contentor.fecho(self._balde(), tmp_path, [7], [1], correr=lambda a: 2)
        assert m["codigo"] == 2 and m["onde"] == "contentor: fecho"


class TestRemendos:
    def test_o_calendario_nunca_remenda_os_jogos(self):
        antes = {"comp/7.json": {"jogos": [1], "classificacao": [], "x": 1}}
        depois = {"comp/7.json": {"jogos": [1, 2], "classificacao": [3], "x": 1}}
        assert contentor.remendos(antes, depois) == {"comp/7.json": {"classificacao": [3]}}

    def test_do_meta_so_as_tabelas_incompletas(self):
        antes = {"meta.json": {"generated_at": "a", "tabelas_incompletas": []}}
        depois = {"meta.json": {"generated_at": "b", "tabelas_incompletas": [7]}}
        assert contentor.remendos(antes, depois) == {"meta.json": {"tabelas_incompletas": [7]}}

    def test_sem_mudancas_nada(self):
        d = {"agenda.json": {"jogos": [{"id": 1}]}, "meta.json": {"tabelas_incompletas": []}}
        assert contentor.remendos(d, d) == {}
