"""O ensaio do ao vivo nacional (`direto.py`), contra a única amostra que há da "Jogos do Dia".

A amostra é de 09/11/2026: o RIBA D AVE HC B–HC BRAGA B da 3.ª Norte A ao intervalo, 1–0 (acabou
3–1). Tudo o que ela não mostra — o Placard, um jogo acabado — é escrito à mão aqui, e é por isso
que isto é um ensaio: a medição de 21/11 é que diz como a página é num dia inteiro.
"""
import json
import pathlib

from hoquei.direto import aplicar, divisao, jogos_do_dia, main, resultado

AMOSTRA = pathlib.Path(__file__).parents[2] / "data-samples/paginas/fpp-direto-intervalo.html"
DIA = "2026-11-09"


def _agenda():
    return [
        {"id": 18924, "data": DIA, "hora": "18:00", "comp": 354, "cat": "3.ª DIVISÃO",
         "serie": "NORTE A", "casa": "RIBA D AVE HC B", "fora": "HC BRAGA B", "gc": None, "gf": None},
        # a equipa A do mesmo clube, noutra divisão e noutro dia: não pode receber nada
        {"id": 18300, "data": "2027-04-17", "hora": "18:00", "comp": 348, "cat": "1.ª DIVISÃO",
         "serie": None, "casa": "RIBA D AVE HC/ CSJ GROUP", "fora": "HC BRAGA SAD", "gc": None, "gf": None},
    ]


def test_a_amostra_le_se():
    jogos = jogos_do_dia(AMOSTRA.read_text(encoding="utf-8"))
    assert [(j["competicao"], j["resultado"], j["estado"]) for j in jogos] == [
        ("CN 3ª Divisão Norte A", "1-0", "Intervalo")]


def test_as_divisoes_e_as_zonas():
    assert divisao("CN 3ª Divisão Norte A") == ("3.ª DIVISÃO", "NORTE A")
    assert divisao("CN 2ª Divisão Sul") == ("2.ª DIVISÃO", "SUL")
    assert divisao("Campeonato Placard") == ("1.ª DIVISÃO", None)
    # o Feminino e os Sub-23 também, desde 22/11/2026, com as três zonas
    assert divisao("CN Feminino Norte") == ("SENIORES FEMININOS", "NORTE")
    assert divisao("CN Feminino Centro") == ("SENIORES FEMININOS", "CENTRO")
    assert divisao("CN Sub 23 Norte") == ("SUB-23", "NORTE")
    assert divisao("CN Sub-23 Sul") == ("SUB-23", "SUL")
    for fora in ("Taça de Portugal", "Elite Cup", "Taça de Portugal Feminina", "CN Sub 19 Norte"):
        assert divisao(fora) is None, fora


def test_o_jogo_ao_intervalo_fica_a_decorrer_com_o_resultado():
    agenda = _agenda()
    contas = aplicar(agenda, jogos_do_dia(AMOSTRA.read_text(encoding="utf-8")), DIA)
    j = agenda[0]
    assert (j["gc"], j["gf"], j["ao_vivo"], j["situacao"]) == (1, 0, True, "Intervalo")
    assert contas["mudou"] == 1 and contas["a_decorrer"] == 1
    assert agenda[1]["gc"] is None and "ao_vivo" not in agenda[1]


def test_um_jogo_acabado_perde_a_marca_e_guarda_o_resultado():
    agenda = _agenda()
    agenda[0].update(gc=2, gf=1, ao_vivo=True, situacao="2ª Parte")
    d = {"competicao": "CN 3ª Divisão Norte A", "casa": 'Riba D`Ave HC "B"', "fora": 'HC Braga "B"',
         "resultado": "3-1", "estado": "Final"}
    contas = aplicar(agenda, [d], DIA)
    assert (agenda[0]["gc"], agenda[0]["gf"]) == (3, 1)
    assert "ao_vivo" not in agenda[0] and "situacao" not in agenda[0]
    assert contas["acabaram"] == 1


def test_sem_par_unico_nao_escreve_nada():
    """Escrever o resultado de um jogo noutro é pior do que não o escrever.

    Com dois jogos da zona na agenda e um só na página, a conta não fecha e a exclusão não
    decide: só os nomes, e os nomes não chegam."""
    outro = {"id": 18925, "data": DIA, "hora": "18:00", "comp": 354, "cat": "3.ª DIVISÃO",
             "serie": "NORTE A", "casa": "AD VALONGO B", "fora": "CD POVOA", "gc": None, "gf": None}
    agenda = _agenda() + [outro]
    d = {"competicao": "CN 3ª Divisão Norte A", "casa": "Outro Clube", "fora": 'HC Braga "B"',
         "resultado": "1-0", "estado": "1ª Parte"}
    assert aplicar(agenda, [d], DIA)["mudou"] == 0
    assert agenda[0]["gc"] is None
    # e a equipa A não casa com a B, nem a B com a A
    d = {**d, "casa": "Riba D`Ave HC", "fora": "HC Braga"}
    assert aplicar(agenda, [d], DIA)["mudou"] == 0


def test_por_exclusao_quando_sobra_um_de_cada_lado():
    """O Vizela – Valença de 21/11/2026, sem a correcção dos nomes colados: era o único jogo da
    zona, e casa por exclusão. Mas não se nenhuma das equipas tiver nada em comum."""
    from hoquei.direto import emparelhar
    agenda = [{"id": 1, "data": DIA, "cat": "3.ª DIVISÃO", "serie": "NORTE A",
               "casa": "VIZELA SKATING CP", "fora": "VALENÇA HC"}]
    d = {"competicao": "CN 3ª Divisão Norte A", "casa": "VSCP / Patrocinador", "fora": "Valença HC"}
    pares, sem_par = emparelhar([d], agenda)
    assert [(x["casa"], j["id"]) for x, j in pares] == [("VSCP / Patrocinador", 1)] and not sem_par
    d = {**d, "fora": "Outro"}
    assert emparelhar([d], agenda) == ([], [d])


def test_os_nomes_colados_casam():
    from hoquei.direto import _mesmo_nome
    assert _mesmo_nome("VizelaSkating", "VIZELA SKATING CP")
    assert not _mesmo_nome("HC Ave", "Cavaleiros HC")


def test_dois_da_pagina_para_o_mesmo_jogo_nao_ficam_com_nenhum():
    from hoquei.direto import emparelhar
    d1 = {"competicao": "CN 3ª Divisão Norte A", "casa": 'Riba D`Ave HC "B"', "fora": 'HC Braga "B"'}
    d2 = {**d1, "fora": 'Braga "B"'}
    pares, sem_par = emparelhar([d1, d2], _agenda())
    assert pares == [] and sem_par == [d1, d2]


def test_o_benfica_de_alenquer_nao_e_uma_equipa_b():
    agenda = [{"id": 1, "data": DIA, "hora": "18:00", "comp": 350, "cat": "2.ª DIVISÃO",
               "serie": "SUL", "casa": "S. ALENQUER B", "fora": "APAC TOJAL", "gc": None, "gf": None}]
    d = {"competicao": "CN 2ª Divisão Sul", "casa": "S. Alenquer e Benfica", "fora": "APAC Tojal",
         "resultado": "2-2", "estado": "2ª Parte"}
    assert aplicar(agenda, [d], DIA)["mudou"] == 1


def test_um_resultado_que_nao_se_le_nao_se_escreve():
    assert resultado("1-0") == (1, 0) and resultado(" 10 – 2 ") == (10, 2)
    assert resultado("-") is None and resultado(None) is None and resultado("vs") is None


def test_a_ronda_escreve_a_agenda_e_o_ficheiro_da_prova(tmp_path, capsys):
    (tmp_path / "comp").mkdir()
    (tmp_path / "agenda.json").write_text(json.dumps({"jogos": _agenda()}), encoding="utf-8")
    (tmp_path / "comp" / "354.json").write_text(json.dumps({"jogos": [
        {"id": 18924, "golos_casa": None, "golos_fora": None}]}), encoding="utf-8")
    assert main(["--destino", str(tmp_path), "--pagina", str(AMOSTRA), "--hoje", DIA]) == 0
    assert "mudou=1" in capsys.readouterr().out
    assert json.loads((tmp_path / "agenda.json").read_text())["jogos"][0]["gc"] == 1
    comp = json.loads((tmp_path / "comp" / "354.json").read_text())["jogos"][0]
    assert (comp["golos_casa"], comp["golos_fora"], comp["ao_vivo"]) == (1, 0, True)


def test_pendentes_conta_o_que_ainda_pode_mudar():
    from datetime import datetime
    from hoquei.direto import LISBOA, pendentes
    agora = datetime(2026, 11, 21, 20, 0, tzinfo=LISBOA)
    jogos = [
        {"hora": "21:00", "gc": None},                    # por começar
        {"hora": "19:30", "gc": None},                    # começou e a página não o mostra
        {"hora": "18:30", "gc": 2, "gf": 1, "ao_vivo": True},  # a decorrer
        {"hora": "18:00", "gc": 3, "gf": 1},              # acabou
        {"hora": "15:00", "gc": None},                    # passou da janela: já não se espera
    ]
    assert pendentes(jogos, agora) == 3


def test_pendentes_nao_passa_a_meia_noite_para_o_dia_seguinte():
    """A corrida de 20/11/2026: o CD Cucujães – CH Carvalhos B das 21:30 acabou 8–3, e às 00:51
    a corrida continuava a ler a página. A hora marcada ia para o dia do relógio."""
    from datetime import datetime
    from hoquei.direto import LISBOA, pendentes
    agora = datetime(2026, 11, 21, 0, 51, tzinfo=LISBOA)
    assert pendentes([{"data": "2026-11-20", "hora": "21:30", "gc": None}], agora) == 0
    # e um jogo das 23:30 continua a contar depois da meia-noite, enquanto está na janela
    assert pendentes([{"data": "2026-11-20", "hora": "23:30", "gc": 1, "gf": 1,
                       "ao_vivo": True}], agora) == 1


def test_a_letra_da_equipa_com_aspas_curvas():
    """A Académica C “B" – GD Estreito, 3.ª Sul A, 21/11/2026: uma aspa curva e uma direita."""
    from hoquei.direto import _casa_com, _equipa_b
    assert _equipa_b('A Académica C “B"') and _equipa_b("A Académica C “B”")
    assert _casa_com({"casa": 'A Académica C “B"', "fora": "GD Estreito"},
                     {"casa": "A ACADEMICA C B", "fora": "GD ESTREITO"})


# --- 21/11/2026: os jogos acabados ficavam ao vivo -----------------------------------------

ACABADOS = pathlib.Path(__file__).parents[2] / "data-samples/paginas/fpp-direto-acabados-21-11.html"
PRESA = pathlib.Path(__file__).parents[2] / "data-samples/paginas/fpp-agenda-21-11-presa.json"


def _agora(hhmm: str):
    from datetime import datetime
    from hoquei.direto import LISBOA
    h, m = map(int, hhmm.split(":"))
    return datetime(2026, 11, 21, h, m, tzinfo=LISBOA)


def test_um_jogo_acabado_nao_tem_estado_e_um_a_decorrer_tem():
    """A página às 23:38: os 19 jogos acabados, nenhum com estado nem bolinha."""
    jogos = jogos_do_dia(ACABADOS.read_text(encoding="utf-8"))
    assert len(jogos) == 19 and not any(j["a_decorrer"] for j in jogos)
    assert all(j["resultado"] for j in jogos)
    # e o intervalo de 09/11, com estado, está a decorrer
    assert [j["a_decorrer"] for j in jogos_do_dia(AMOSTRA.read_text(encoding="utf-8"))] == [True]


def test_a_agenda_presa_destrava_e_nenhum_jogo_fica_ao_vivo():
    """A agenda do site de testes como ficou: 12 jogos com a marca de ao vivo horas depois."""
    agenda = json.loads(PRESA.read_text(encoding="utf-8"))["jogos"]
    assert sum(1 for j in agenda if j.get("ao_vivo")) == 12
    vivos: list = []
    acabados: list = []
    contas = aplicar(agenda, jogos_do_dia(ACABADOS.read_text(encoding="utf-8")), "2026-11-21",
                     vivos=vivos, acabados=acabados, agora=_agora("23:38"))
    assert contas["a_decorrer"] == 0 and vivos == []
    assert not [j["casa"] for j in agenda if j.get("ao_vivo")]
    # e já não há nada por acabar: a corrida sai
    assert contas["pendentes"] == 0
    # o AA Espinho fica com o 2–3 da página, e é dos que vão fechar a ficha
    espinho = next(j for j in agenda if j["id"] == 18473)
    assert (espinho["gc"], espinho["gf"]) == (2, 3) and espinho in acabados
    # os jogos das 21:00 que a agenda tinha sem resultado ganham-no
    assert next(j for j in agenda if j["id"] == 18659)["gc"] == 3
    # e o Feminino e os Sub-23 também casam: o CH Carvalhos – CI Sagres e o USC Paredes – HC Maia
    assert next(j for j in agenda if j["id"] == 18814) in acabados
    paredes = next(j for j in agenda if j["id"] == 19632)
    assert (paredes["gc"], paredes["gf"]) == (6, 3) and paredes in acabados


def test_sem_estado_logo_a_seguir_a_hora_marcada_nao_se_decide():
    """Um jogo das 21:00 sem estado às 21:20 pode estar a começar: nem ao vivo nem acabado."""
    agenda = [dict(j) for j in json.loads(PRESA.read_text(encoding="utf-8"))["jogos"]]
    acabados: list = []
    aplicar(agenda, jogos_do_dia(ACABADOS.read_text(encoding="utf-8")), "2026-11-21",
            acabados=acabados, agora=_agora("21:20"))
    tojal = next(j for j in agenda if j["id"] == 18656)
    assert tojal["gc"] is None and not tojal.get("ao_vivo") and tojal not in acabados


def test_a_ficha_de_um_jogo_acabado_fecha_e_nao_perde_os_eventos(tmp_path):
    from hoquei.direto import fechar_fichas
    (tmp_path / "match").mkdir()
    chaves = tmp_path / "hp-chaves.json"
    evento = {"tipo": "golo", "parte": 2, "relogio": "1:05"}
    # a ronda normal escreveu por cima a ficha do servidor partilhado, ainda sem incidências
    (tmp_path / "match" / "18473.json").write_text(json.dumps({
        "id": 18473, "estado": None, "situacao": "2ª P - 3:14", "periodo": "2ª Parte",
        "relogio": "3:14", "golos_casa": 2, "golos_fora": 2, "cronologia": []}))
    (tmp_path / "hp-cronologias.json").write_text(json.dumps({"18473": [evento]}))
    jogo = {"id": 18473, "gc": 2, "gf": 3}
    assert fechar_fichas(tmp_path, [jogo], chaves) == 1
    f = json.loads((tmp_path / "match" / "18473.json").read_text())
    assert (f["golos_casa"], f["golos_fora"], f["situacao"]) == (2, 3, "Jogo Terminado")
    # o `estado` fica: é ele que diz à ronda normal que ainda falta a ficha da mesa
    assert f["estado"] is None and f["cronologia"] == [evento]
    # e a ficha da mesa, quando chega, nunca se toca
    (tmp_path / "match" / "18473.json").write_text(json.dumps({"id": 18473, "estado": "Jogo Terminado"}))
    assert fechar_fichas(tmp_path, [jogo], chaves) == 0
