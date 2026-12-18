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


def _leituras(x: dict) -> str:
    """O que a corrida decidiu ler (17/12/2026, ver `scraper/src/hoquei/leituras.py`)."""
    partes = []
    if x.get("leitura"):
        cal = x.get("calendarios")
        partes.append(f"{x['leitura']}" + (f" ({cal} calendários)" if isinstance(cal, int) else ""))
    if (b := x.get("inicio_do_bloco")):
        partes.append(f"agenda {b.get('agenda', '?')}" + (f", {len(b['calendarios'])} calendário(s)"
                                                        if b.get("calendarios") else ""))
    if x.get("fichas_depois_dos_jogos") is not None:
        partes.append(f"{x['fichas_depois_dos_jogos']} fichas depois dos jogos")
    if x.get("sem_boletim"):
        partes.append(f"sem boletim: {', '.join(map(str, x['sem_boletim']))}")
    return "; ".join(partes)


def _estado(x: dict) -> str:
    """O estado, e como se soube dele (18/12/2026): pelo aviso final quando o fim do `exec` não
    chegou, e quantas vezes o objecto do Worker reiniciou a meio — ver `fimPeloAviso` em
    `worker/raspador/src/regras.js`."""
    partes = [str(x.get("estado") or "—")]
    if x.get("fechada_por"):
        partes.append(f"pelo {x['fechada_por']}")
    if x.get("reinicios"):
        partes.append(f"objecto reiniciou {x['reinicios']}× (o 1.º às {x.get('reinicio') or '?'})")
    return ", ".join(partes)


def markdown(e: dict) -> str:
    linhas = ["### Contentor de produção", "",
              f"**{_c(e.get('estado'))}** · tarefa {_c(e.get('tarefa'))} · desde {_c(e.get('inicio'))} · "
              f"automático {'ligado' if e.get('automatico') else 'desligado'} · acorda {_c(e.get('acorda'))}", ""]
    if e.get("erro") or e.get("saida"):
        linhas += [f"Erro da última corrida: `{_c(e.get('erro') or (e.get('medida') or {}))}`", ""]
    h = (e.get("historico") or [])[-CORRIDAS:]
    if h:
        linhas += ["| tarefa | início | fim | estado | código | pedidos | leituras | motivo | erro |",
                   "|---|---|---|---|---|---|---|---|---|"]
        for x in reversed(h):
            erro = x.get("erro")
            if erro and x.get("onde"):
                erro = f"{erro} ({x['onde']})"
            linhas.append(f"| {_c(x.get('tarefa'))} | {_c(x.get('inicio'))} | {_c(x.get('fim'))} | "
                          f"{_c(_estado(x))} | {_c(x.get('codigo'))} | {_c(x.get('pedidos'))} | "
                          f"{_c(_leituras(x))} | {_c(x.get('motivo'))} | {_c(erro)} |")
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
