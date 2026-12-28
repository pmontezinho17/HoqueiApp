"""Há corridas destes workflows a correr? Para as guardas "nenhuma ronda a correr" dos workflows.

**A lista da GitHub filtrada por estado atrasa-se, e a corrida em si não.** Medido a 17/12/2026 no
"semear" que falhou a 13/12 (corrida 49173878440): às 22:40:28 a guarda perguntou pelas corridas do
`dados.yml` com `status=in_progress` e veio **1** — mas a última corrida do `dados.yml` tinha
acabado às 22:33:25 (o `completed_at` do trabalho dela), e nenhuma outra começou antes das 23:30. A
mesma pergunta, 65 s depois, deu 0, e o "semear" passou. A lista atrasou-se uns 7 minutos; a
corrida, pedida pelo id, dizia "completed" desde as 22:33.

Por isso cada corrida que a lista dá como a correr **confirma-se pelo id** antes de contar, e só
conta se ainda estiver a correr. E pergunta-se outra vez antes de recusar (3 vezes, de 10 em 10 s,
por omissão): uma corrida que está mesmo a acabar não chega para recusar um botão.

A recusa diz qual corrida, em que estado, desde quando e o endereço — a guarda de 13/12 dizia só
"dados.yml: 1 a correr", e não se soube nunca qual era (ver "Logs bem feitos").

Saída (código): 0 livre · 1 há corridas a correr (recusar) · 2 não se conseguiu perguntar à GitHub
(recusar: em dúvida, não se pede). Escreve sempre o que viu.

Uso: `GH_TOKEN=... GITHUB_REPOSITORY=dono/repo python3 scripts/corridas_a_correr.py [--fila]
[--tentativas N] [--espera S] dados.yml aovivo.yml`
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

LIVRE, A_CORRER, SEM_RESPOSTA = 0, 1, 2
#: os estados de uma corrida que ainda não acabou; "queued" e os de espera só contam com `--fila`
CORRENDO = {"in_progress"}
EM_FILA = {"queued", "waiting", "pending", "requested"}


def _hora(iso: str | None) -> str:
    return (iso or "?").replace("T", " ").replace("Z", " UTC")


def descrever(w: str, c: dict, agora: datetime) -> str:
    desde = c.get("run_started_at") or c.get("created_at")
    try:
        ha = f", há {int((agora - datetime.fromisoformat(desde.replace('Z', '+00:00'))).total_seconds() // 60)} min"
    except (AttributeError, ValueError):
        ha = ""
    return (f"{w}: a corrida {c.get('id')} ({c.get('event', '?')}) está '{c.get('status')}' desde "
            f"{_hora(desde)}{ha} — {c.get('html_url', '')}")


def decidir(listadas: dict[str, list[int]], corridas: dict[int, dict | None], fila: bool,
            agora: datetime) -> tuple[list[str], list[str]]:
    """`listadas`: workflow → ids que a lista filtrada deu; `corridas`: id → a corrida pedida pelo id
    (`None` se não se leu). Devolve (as que bloqueiam, as que a lista dava e já acabaram)."""
    contam = CORRENDO | (EM_FILA if fila else set())
    bloqueiam, ignoradas = [], []
    for w, ids in listadas.items():
        for i in ids:
            c = corridas.get(i)
            if c is None:
                # não se leu pelo id: fica a valer o que a lista disse — em dúvida, conta
                bloqueiam.append(f"{w}: a corrida {i} — a lista dá-a a correr e não se confirmou pelo id")
            elif c.get("status") in contam:
                bloqueiam.append(descrever(w, c, agora))
            else:
                ignoradas.append(f"{w}: a lista dava a corrida {i} a correr, mas está "
                                 f"'{c.get('status')}' desde {_hora(c.get('updated_at'))} — não conta")
    return bloqueiam, ignoradas


def _api(caminho: str, token: str) -> dict:
    pedido = urllib.request.Request(f"https://api.github.com/{caminho}", headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "User-Agent": "ok4sticks-guarda/1"})
    with urllib.request.urlopen(pedido, timeout=30) as r:
        return json.load(r)


def perguntar(repo: str, workflows: list[str], fila: bool, token: str, api=_api):
    """Uma pergunta: a lista filtrada de cada workflow, e depois cada corrida dela pelo id."""
    estados = ["in_progress"] + (["queued"] if fila else [])
    listadas: dict[str, list[int]] = {}
    for w in workflows:
        ids: list[int] = []
        for e in estados:
            r = api(f"repos/{repo}/actions/workflows/{w}/runs?status={e}&per_page=20", token)
            ids += [c["id"] for c in r.get("workflow_runs", []) if c["id"] not in ids]
        listadas[w] = ids
    corridas: dict[int, dict | None] = {}
    for i in {i for ids in listadas.values() for i in ids}:
        try:
            corridas[i] = api(f"repos/{repo}/actions/runs/{i}", token)
        except Exception:                   # noqa: BLE001 — fica `None`, e conta como a correr
            corridas[i] = None
    return listadas, corridas


def guardar(workflows: list[str], *, fila: bool, tentativas: int, espera: float, perguntar_uma,
            dormir=time.sleep, relogio=lambda: datetime.now(timezone.utc), escrever=print) -> int:
    """Pergunta até `tentativas` vezes; livre à primeira em que nada esteja a correr."""
    bloqueiam: list[str] = []
    erro = None
    for n in range(1, tentativas + 1):
        agora = relogio()
        try:
            bloqueiam, ignoradas = decidir(*perguntar_uma(), fila, agora)
            erro = None
        except Exception as e:              # noqa: BLE001 — rede, 401, JSON: tenta outra vez
            erro, bloqueiam, ignoradas = f"{type(e).__name__}: {e}", [], []
        for linha in ignoradas:
            escrever(linha)
        if erro is None and not bloqueiam:
            escrever(f"{', '.join(workflows)}: nenhuma corrida a correr"
                     f"{' nem em fila' if fila else ''} (pergunta {n} de {tentativas}, "
                     f"{agora:%H:%M:%S} UTC)")
            return LIVRE
        escrever(f"pergunta {n} de {tentativas}, {agora:%H:%M:%S} UTC: "
                 + (f"não se conseguiu perguntar à GitHub — {erro}" if erro else "; ".join(bloqueiam)))
        if n < tentativas:
            dormir(espera)
    if erro:
        escrever(f"::error::Não se conseguiu perguntar à GitHub se há corridas de "
                 f"{', '.join(workflows)} ({tentativas} vezes): {erro} — em dúvida, não se avança.")
        return SEM_RESPOSTA
    for linha in bloqueiam:
        escrever(f"::error::{linha}")
    escrever(f"::error::Ainda a correr depois de {tentativas} perguntas, de {espera:g} em "
             f"{espera:g} s — espera que acabe.")
    return A_CORRER


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("workflows", nargs="+", help="os ficheiros dos workflows, ex.: dados.yml")
    p.add_argument("--fila", action="store_true", help="contar também as corridas em fila")
    p.add_argument("--tentativas", type=int, default=3)
    p.add_argument("--espera", type=float, default=10.0, help="segundos entre perguntas")
    a = p.parse_args(argv)
    repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GH_TOKEN"]
    return guardar(a.workflows, fila=a.fila, tentativas=max(1, a.tentativas), espera=a.espera,
                   perguntar_uma=lambda: perguntar(repo, a.workflows, a.fila, token))


if __name__ == "__main__":
    sys.exit(main())
