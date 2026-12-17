"""O `/estado` do contentor em Markdown, para o resumo do "PRODUÇÃO · Contentor — troca e emergência".

Lê o JSON do stdin e escreve três tabelas: o estado agora, as últimas corridas (com o erro de
cada uma, desde 16/12/2026) e as voltas do ciclo ao vivo que falharam. 0 pedidos a ninguém.
"""
from __future__ import annotations

import json
import sys

CORRIDAS = 12


def _c(v) -> str:
    return "—" if v in (None, "", [], {}) else str(v).replace("|", "\\|").replace("\n", " ")


def markdown(e: dict) -> str:
    linhas = ["### Contentor de produção", "",
              f"**{_c(e.get('estado'))}** · tarefa {_c(e.get('tarefa'))} · desde {_c(e.get('inicio'))} · "
              f"automático {'ligado' if e.get('automatico') else 'desligado'} · acorda {_c(e.get('acorda'))}", ""]
    if e.get("erro") or e.get("saida"):
        linhas += [f"Erro da última corrida: `{_c(e.get('erro') or (e.get('medida') or {}))}`", ""]
    h = (e.get("historico") or [])[-CORRIDAS:]
    if h:
        linhas += ["| tarefa | início | fim | estado | código | pedidos | motivo | erro |",
                   "|---|---|---|---|---|---|---|---|"]
        for x in reversed(h):
            erro = x.get("erro")
            if erro and x.get("onde"):
                erro = f"{erro} ({x['onde']})"
            linhas.append(f"| {_c(x.get('tarefa'))} | {_c(x.get('inicio'))} | {_c(x.get('fim'))} | "
                          f"{_c(x.get('estado'))} | {_c(x.get('codigo'))} | {_c(x.get('pedidos'))} | "
                          f"{_c(x.get('motivo'))} | {_c(erro)} |")
        linhas.append("")
    erros = e.get("erros") or []
    if erros:
        linhas += ["**Voltas que falharam** (a corrida continuou; o rasto está em `medicoes/erros.jsonl`)", "",
                   "| quando | volta | seguidas | erro | onde |", "|---|---|---|---|---|"]
        for x in reversed(erros):
            linhas.append(f"| {_c(x.get('em'))} | {_c(x.get('volta'))} | {_c(x.get('falhas_seguidas'))} | "
                          f"{_c(x.get('erro'))} | {_c(x.get('onde'))} |")
    else:
        linhas.append("Nenhuma volta falhou desde que a lista existe.")
    return "\n".join(linhas) + "\n"


if __name__ == "__main__":
    print(markdown(json.load(sys.stdin)))
