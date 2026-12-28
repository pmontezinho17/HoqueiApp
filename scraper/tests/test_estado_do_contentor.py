"""O resumo do `/estado` do contentor (scripts/estado_do_contentor.py), 16/12/2026."""
import importlib.util
import pathlib

_c = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "estado_do_contentor.py"
_spec = importlib.util.spec_from_file_location("estado_do_contentor", _c)
estado = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(estado)


def test_o_erro_de_cada_corrida_e_cada_volta_que_falhou_aparecem():
    md = estado.markdown({
        "estado": "a correr", "tarefa": "aovivo", "automatico": True,
        "historico": [{"tarefa": "aovivo", "inicio": "20:00", "estado": "falhou", "codigo": 1, "pedidos": 110,
                       "erro": "RuntimeError: falhou: partido.asp", "onde": "fonte.py:77 em _obter"}],
        "erros": [{"em": "21:06", "volta": 134, "falhas_seguidas": 1, "erro": "OSError: R2|x", "onde": "r2.py:9 em por"}],
    })
    assert "RuntimeError: falhou: partido.asp (fonte.py:77 em _obter)" in md
    assert "| 21:06 | 134 | 1 | OSError: R2\\|x | r2.py:9 em por |" in md
    assert "automático ligado" in md


def test_sem_erros_di_lo():
    assert "Nenhuma volta falhou" in estado.markdown({"estado": "acabou", "historico": []})


def test_as_leituras_de_cada_corrida_aparecem():
    """17/12/2026: o que a noite e o início do bloco decidiram ler, e as fichas depois dos jogos."""
    md = estado.markdown({"estado": "acabou", "historico": [
        {"tarefa": "ronda", "leitura": "a agenda da fonte bate com a nossa", "calendarios": 0, "pedidos": 1},
        {"tarefa": "aovivo", "inicio_do_bloco": {"agenda": "lida"}, "fichas_depois_dos_jogos": 5,
         "sem_boletim": [10114]}]})
    assert "a agenda da fonte bate com a nossa (0 calendários)" in md
    assert "agenda lida; 5 fichas depois dos jogos; sem boletim: 10114" in md


def test_diz_quando_a_corrida_fechou_pelo_aviso_final_e_o_objecto_reiniciou():
    """18/12/2026: na noite de 17/12, 4 das 5 corridas do ao vivo perderam o fim do `exec`."""
    md = estado.markdown({"estado": "acabou", "historico": [
        {"tarefa": "aovivo", "estado": "acabou", "fechada_por": "aviso final", "reinicios": 2,
         "reinicio": "2026-12-17T20:41:00Z", "pedidos": 246}]})
    assert "acabou, pelo aviso final, objecto reiniciou 2× (o 1.º às 2026-12-17T20:41:00Z)" in md
    md = estado.markdown({"estado": "acabou", "historico": [{"tarefa": "ronda", "estado": "acabou"}]})
    assert "| acabou |" in md
