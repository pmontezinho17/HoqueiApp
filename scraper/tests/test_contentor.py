"""A ronda do site de testes no contentor (etapa 2c, 04/12/2026) — sem rede e sem R2."""
import io
import tarfile

import pytest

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

    def test_a_ronda_da_noite_reve_os_boletins_e_deixa_o_plano(self, tmp_path):
        """A das 23:30 do modo automático faz o que o fecho de produção faz, e diz ao Worker o que
        seguir amanhã."""
        from zoneinfo import ZoneInfo
        agenda = '{"jogos": [{"id": 5, "data": "2026-12-06", "hora": "14:00"}]}'
        balde = BaldeFalso({contentor.ESTADO: _estado({f"{P}/agenda.json": agenda})})
        pedidos = []
        m = contentor.ronda(balde, tmp_path, publicar=lambda a: pedidos.append(a) or 0,
                            prejogo=lambda a: 0, noite=True,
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


def _voltas_de_varios(fins_por_volta: dict[int, list[int]], decorrer=1):
    """Um `cli aovivo` falso para vários jogos: na volta N terminam os jogos de `fins_por_volta[N]`."""
    estado = {"volta": 0}

    def correr(argv):
        destino = __import__("pathlib").Path(argv[argv.index("--destino") + 1])
        estado["volta"] += 1
        (destino / "match").mkdir(exist_ok=True)
        for i in fins_por_volta.get(estado["volta"], []):
            (destino / "match" / f"{i}.json").write_text(json.dumps({"estado": "Jogo Terminado"}))
        print(f"a_decorrer={decorrer}\npor_vir=0\nproximo=")
        return 0
    return correr


class TestARondaDepoisDosJogos:
    """O modo automático (06/12/2026): o boletim chega minutos depois do apito, e é uma ronda
    40 min depois do fim que o vai buscar — dentro do mesmo contentor, que é o único."""

    def _balde(self):
        return BaldeFalso({contentor.ESTADO: _estado({f"{P}/agenda.json": "{}"})})

    def test_um_jogo_faz_uma_ronda_40_minutos_depois_e_so_depois_sai(self, tmp_path):
        rel, feitas = Relogio(), []
        m = contentor.aovivo(self._balde(), tmp_path, [7], relogio=rel, dormir=rel.dormir, rondas=True,
                             correr=_voltas_de_varios({3: [7]}),
                             fazer_ronda=lambda b, r: feitas.append(rel.t) or {"codigo": 0})
        assert m["fim"] == "todos os jogos escolhidos terminaram"
        assert m["rondas_depois_dos_jogos"] == 1 and len(feitas) == 1
        # terminou na 3.ª volta (t=60 s); a ronda vem 40 min depois, não antes
        assert feitas[0] >= 60 + contentor.DEPOIS_DO_JOGO_S
        assert feitas[0] < 60 + contentor.DEPOIS_DO_JOGO_S + contentor.VOLTA_S

    def test_dois_jogos_do_mesmo_bloco_custam_uma_ronda_e_nao_duas(self, tmp_path):
        rel, feitas = Relogio(), []
        # o 7 acaba na volta 3, o 8 vinte voltas depois (10 min)
        m = contentor.aovivo(self._balde(), tmp_path, [7, 8], relogio=rel, dormir=rel.dormir, rondas=True,
                             correr=_voltas_de_varios({3: [7], 23: [8]}),
                             fazer_ronda=lambda b, r: feitas.append(rel.t) or {"codigo": 0})
        assert len(feitas) == 1, feitas
        assert feitas[0] >= 660 + contentor.DEPOIS_DO_JOGO_S   # 40 min depois do último

    def test_sem_o_modo_automatico_nao_ha_ronda_e_sai_logo(self, tmp_path):
        rel = Relogio()
        m = contentor.aovivo(self._balde(), tmp_path, [7], relogio=rel, dormir=rel.dormir,
                             correr=_voltas_de_varios({3: [7]}),
                             fazer_ronda=lambda b, r: pytest.fail("não devia fazer ronda"))
        assert m["voltas"] == 3 and m["rondas_depois_dos_jogos"] == 0

    def test_um_jogo_que_ja_vinha_terminado_nao_pede_ronda_outra_vez(self, tmp_path):
        balde = BaldeFalso({contentor.ESTADO: _estado({
            f"{P}/agenda.json": "{}", f"{P}/match/7.json": '{"estado": "Jogo Terminado"}'})})
        rel = Relogio()
        m = contentor.aovivo(balde, tmp_path, [7, 8], relogio=rel, dormir=rel.dormir, rondas=True,
                             correr=_voltas_de_varios({2: [8]}),
                             fazer_ronda=lambda b, r: {"codigo": 0})
        assert m["rondas_depois_dos_jogos"] == 1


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
