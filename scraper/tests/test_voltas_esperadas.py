"""As voltas esperadas são o que o `cli aovivo` escreve hoje — ver `scripts/voltas_esperadas.py`."""
import importlib.util
import json
import pathlib

_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "voltas_esperadas.py"
_spec = importlib.util.spec_from_file_location("voltas_esperadas", _SCRIPT)
ve = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ve)


def test_as_esperadas_sao_o_que_a_volta_de_python_escreve_hoje():
    actuais = ve.casos()
    guardados = {f.stem for f in ve.ESPERADAS.glob("*.json")}
    assert guardados == set(actuais), "os casos mudaram: corre scripts/voltas_esperadas.py"
    for nome, d in actuais.items():
        f = ve.ESPERADAS / f"{nome}.json"
        assert json.loads(f.read_text()) == json.loads(json.dumps(d, ensure_ascii=False)), (
            f"a volta de Python mudou em {nome}: corre scripts/voltas_esperadas.py, e o "
            "worker/ficha/teste-volta.mjs diz o que a de JavaScript tem de acompanhar")


def test_os_casos_cobrem_o_que_a_volta_decide():
    """Um caso que deixe de exercitar o que diz exercitar é um teste que passa sem provar nada."""
    c = {f.stem: json.loads(f.read_text()) for f in ve.ESPERADAS.glob("*.json")}
    assert c["02-nada-mudou"]["depois"] == {}
    assert set(c["03-golo"]["depois"]) == {"agenda.json", "comp/50.json", "match/1001.json", "meta.json"}
    assert c["06-a-fonte-em-baixo"]["linhas"]["por_ler"] == "1001,1002"   # parou à primeira
    assert c["07-uma-ficha-falha"]["linhas"]["por_ler"] == "1001"         # seguiu para a segunda
    assert c["08-ficha-de-outro-dia"]["depois"] == {}
    assert "lidos" not in c["09-antes-do-apito-fora-de-vez"]["linhas"]    # não pediu nada
    assert '"merito"' in c["11-merito-fica"]["depois"]["match/1001.json"]
    # nenhum caso fecha uma prova: o fecho (a tabela da fonte) é do contentor
    for nome, d in c.items():
        assert "clasificacion" not in d["depois"].get("meta.json", ""), nome
