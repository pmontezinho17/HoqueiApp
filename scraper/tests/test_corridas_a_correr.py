"""A guarda "nenhuma ronda a correr" (scripts/corridas_a_correr.py), 17/12/2026.

O caso que a fez nascer é o "semear" de 13/12/2026: às 22:40:28 a lista da GitHub dava uma
corrida do `dados.yml` a correr, e a última tinha acabado às 22:33:25.
"""
import importlib.util
import pathlib
from datetime import datetime, timezone

_c = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "corridas_a_correr.py"
_spec = importlib.util.spec_from_file_location("corridas_a_correr", _c)
guarda = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guarda)

AS_22_40 = datetime(2026, 12, 13, 22, 40, 28, tzinfo=timezone.utc)
ACABADA = {"id": 49172973447, "status": "completed", "event": "push",
           "updated_at": "2026-12-13T22:33:25Z", "run_started_at": "2026-12-13T22:31:48Z"}
A_CORRER = {"id": 7, "status": "in_progress", "event": "workflow_dispatch",
            "run_started_at": "2026-12-13T22:30:00Z", "html_url": "https://x/runs/7"}


def _correr(respostas, **extra):
    """`respostas`: uma por pergunta — (listadas, corridas) ou uma excepção."""
    linhas, dormidas, it = [], [], iter(respostas)

    def uma():
        r = next(it)
        if isinstance(r, Exception):
            raise r
        return r
    codigo = guarda.guardar(["dados.yml"], fila=extra.pop("fila", True),
                            tentativas=extra.pop("tentativas", 3), espera=10, perguntar_uma=uma,
                            dormir=dormidas.append, relogio=lambda: AS_22_40,
                            escrever=linhas.append)
    return codigo, linhas, dormidas


def test_a_corrida_que_a_lista_atrasada_dava_a_correr_nao_conta():
    """O 13/12: a lista diz 1, a corrida pelo id diz acabada às 22:33:25 — passa à primeira."""
    codigo, linhas, dormidas = _correr([({"dados.yml": [ACABADA["id"]]}, {ACABADA["id"]: ACABADA})])
    assert codigo == guarda.LIVRE and dormidas == []
    assert any("49172973447" in l and "22:33:25" in l for l in linhas)


def test_uma_corrida_a_acabar_nao_chega_para_recusar():
    codigo, _linhas, dormidas = _correr([
        ({"dados.yml": [7]}, {7: A_CORRER}),
        ({"dados.yml": []}, {}),
    ])
    assert codigo == guarda.LIVRE and dormidas == [10]


def test_a_recusa_diz_qual_corrida_o_estado_e_desde_quando():
    codigo, linhas, dormidas = _correr([({"dados.yml": [7]}, {7: A_CORRER})] * 3)
    assert codigo == guarda.A_CORRER and dormidas == [10, 10]
    erro = next(l for l in linhas if l.startswith("::error::dados.yml"))
    assert "corrida 7" in erro and "'in_progress'" in erro and "2026-12-13 22:30:00 UTC" in erro
    assert "há 10 min" in erro and "https://x/runs/7" in erro


def test_em_fila_so_conta_com_a_fila():
    em_fila = {**A_CORRER, "status": "queued"}
    assert _correr([({"dados.yml": [7]}, {7: em_fila})], tentativas=1, fila=False)[0] == guarda.LIVRE
    assert _correr([({"dados.yml": [7]}, {7: em_fila})], tentativas=1)[0] == guarda.A_CORRER


def test_uma_corrida_que_nao_se_confirma_pelo_id_conta():
    codigo, linhas, _ = _correr([({"dados.yml": [7]}, {7: None})], tentativas=1)
    assert codigo == guarda.A_CORRER and any("não se confirmou" in l for l in linhas)


def test_sem_resposta_da_github_recusa_e_diz_porque():
    codigo, linhas, dormidas = _correr([OSError("rede em baixo")] * 3)
    assert codigo == guarda.SEM_RESPOSTA and len(dormidas) == 2
    assert any(l.startswith("::error::") and "rede em baixo" in l for l in linhas)


def test_perguntar_confirma_cada_corrida_pelo_id():
    pedidos = []

    def api(caminho, _token):
        pedidos.append(caminho)
        if "/workflows/" in caminho:
            return {"workflow_runs": [{"id": 1}] if "in_progress" in caminho else []}
        return {"id": 1, "status": "completed"}
    listadas, corridas = guarda.perguntar("d/r", ["dados.yml"], True, "t", api=api)
    assert listadas == {"dados.yml": [1]} and corridas[1]["status"] == "completed"
    assert pedidos[-1] == "repos/d/r/actions/runs/1"
