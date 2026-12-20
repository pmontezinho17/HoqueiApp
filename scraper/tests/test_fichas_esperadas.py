"""As fichas esperadas são o que o leitor de Python dá hoje — ver `scripts/fichas_esperadas.py`."""
import importlib.util
import json
import pathlib

_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "fichas_esperadas.py"
_spec = importlib.util.spec_from_file_location("fichas_esperadas", _SCRIPT)
fe = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fe)


def test_as_esperadas_sao_o_que_o_leitor_de_python_da_hoje():
    actuais = fe.das_amostras()
    assert actuais, "sem fichas da APL em data-samples/paginas"
    for nome, d in actuais.items():
        f = fe.ESPERADAS / f"{nome}.json"
        assert f.exists(), f"falta {f.name}: corre scripts/fichas_esperadas.py"
        assert json.loads(f.read_text()) == json.loads(json.dumps(d, ensure_ascii=False)), (
            f"o leitor de Python mudou para {nome}: corre scripts/fichas_esperadas.py, e o "
            "worker/ficha/teste.mjs diz o que o de JavaScript tem de acompanhar")
