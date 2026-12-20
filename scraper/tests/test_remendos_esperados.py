"""Os casos de `data-samples/remendos-esperados.json` são o que o Python dá hoje (passo 2b.3).

O `worker/raspador/teste.mjs` exige que o objecto, aplicando os remendos, escreva o mesmo texto. Se
isto falhar, mudou o `contentor.remendos` ou o formato dos ficheiros: corre o script outra vez, e o
teste do Worker diz se o objecto continua a acompanhar.
"""
import importlib.util
import json
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[2]


def test_os_casos_guardados_sao_os_de_hoje():
    spec = importlib.util.spec_from_file_location("remendos_esperados", RAIZ / "scripts" / "remendos_esperados.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert json.loads((RAIZ / "data-samples" / "remendos-esperados.json").read_text()) == m.gerar()


def test_os_casos_tem_decimais_nos_feitios_que_partem():
    texto = (RAIZ / "data-samples" / "remendos-esperados.json").read_text()
    for feitio in ("0.0", "1e-07", "2.75"):
        assert feitio in texto
