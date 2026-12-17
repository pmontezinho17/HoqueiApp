"""A guarda dos botões do DEV contra o contentor de produção (scripts/producao_a_pedir.py), 17/12/2026."""
import importlib.util
import pathlib

_c = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "producao_a_pedir.py"
_spec = importlib.util.spec_from_file_location("producao_a_pedir", _c)
guarda = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guarda)


def test_o_ao_vivo_de_producao_recusa():
    codigo, porque = guarda.decidir({"estado": "a correr", "tarefa": "aovivo", "inicio": "19:15"})
    assert codigo == guarda.AOVIVO and "19:15" in porque


def test_uma_ronda_de_producao_faz_esperar():
    assert guarda.decidir({"estado": "a correr", "tarefa": "ronda"})[0] == guarda.RONDA


def test_parado_ou_a_ensaiar_deixa_passar():
    assert guarda.decidir({"estado": "acabou", "tarefa": "aovivo"})[0] == guarda.LIVRE
    assert guarda.decidir({"estado": "a correr", "tarefa": "ensaio"})[0] == guarda.LIVRE


def test_em_duvida_recusa():
    assert guarda.decidir({"erro": "HTTPError: 401"})[0] == guarda.ILEGIVEL
    assert guarda.decidir(None)[0] == guarda.ILEGIVEL
