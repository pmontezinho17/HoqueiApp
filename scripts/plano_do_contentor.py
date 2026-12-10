"""Os números de jogo que o dono escreve no botão → o plano que o contentor aceita.

    python3 scripts/plano_do_contentor.py "10033 10285, 10191"

Imprime em stdout o corpo do `POST /aovivo` (`{"jogos": [{"id", "inicio"}]}`) e em stderr uma
linha por jogo, para o resumo da corrida dizer o que se pediu.

## Porque é que isto existe

A 08/12/2026 o dono estava fora do Mac e pediu-me para pôr o contentor a seguir três jogos. Não
consegui: o pedido precisa da `CHAVE_CONTENTOR`, e a única cópia à mão estava no histórico de um
terminal dele. O plano tinha de ser escrito à mão, com as horas em UTC, num `curl`. O botão
"DEV · Seguir jogos no contentor" faz o mesmo a partir do telemóvel, com a chave que a GitHub já
guarda, e este script é a parte que se pode testar: os números viram jogos com hora.

**Zero pedidos à APL.** A hora de cada jogo sai da agenda do site de testes, no nosso CDN — a
mesma que o contentor escreve. Não se lê a de produção: decisão do dono a 30/10/2026, *"não quero
dependência entre ambientes"*. O preço é a agenda ter a idade da última ronda do site de testes,
e por isso o resumo diz a hora de cada jogo, para se ver se bate com a da APL.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

AGENDA = "https://testes.hoquei.pages.dev/v1/aplisboa/2026-27/agenda.json"
LISBOA = ZoneInfo("Europe/Lisbon")
#: o mesmo tecto do `planoValido` do Worker (`worker/raspador/src/regras.js`)
MAXIMO = 20
#: um jogo que começou há mais do que isto já não se segue: é a janela do ciclo ao vivo
JANELA = timedelta(hours=3)


class Recusado(ValueError):
    """Um pedido que não se manda ao contentor, com a razão em palavras para o resumo."""


def ler_ids(texto: str) -> list[int]:
    """Números separados por espaços ou vírgulas, pela ordem em que vieram e sem repetidos."""
    pedacos = [p for p in re.split(r"[\s,;]+", texto.strip()) if p]
    if not pedacos:
        raise Recusado("não vieram números de jogo")
    maus = [p for p in pedacos if not p.isdigit()]
    if maus:
        raise Recusado(f"isto não é um número de jogo: {', '.join(maus)}")
    vistos: list[int] = []
    for p in pedacos:
        if int(p) not in vistos:
            vistos.append(int(p))
    if len(vistos) > MAXIMO:
        raise Recusado(f"são {len(vistos)} jogos; o contentor aceita até {MAXIMO} num plano")
    return vistos


def plano(jogos: list[dict], ids: list[int], agora: datetime) -> list[dict]:
    """`[{id, inicio, linha}]` por ordem de início. Recusa tudo se um só número estiver mal:
    um plano a meio — dois jogos de três — é pior do que nenhum, porque não se dá por ele."""
    por_id = {j.get("id"): j for j in jogos}
    saida, erros = [], []
    for i in ids:
        j = por_id.get(i)
        if j is None:
            erros.append(f"{i}: não está na agenda do site de testes")
            continue
        try:
            inicio = datetime.combine(date.fromisoformat(j["data"]),
                                      datetime.strptime((j.get("hora") or "")[:5], "%H:%M").time(),
                                      tzinfo=LISBOA)
        except (KeyError, ValueError):
            erros.append(f"{i}: a agenda não tem a hora deste jogo")
            continue
        if inicio < agora - JANELA:
            erros.append(f"{i}: começou a {j['data']} às {j['hora'][:5]}, já passou")
            continue
        saida.append({"id": i, "inicio": inicio.astimezone(timezone.utc).isoformat(),
                      "linha": f"{i} · {j['data']} {j['hora'][:5]} · {j.get('casa')} – "
                               f"{j.get('fora')} · {j.get('prova')}"})
    if erros:
        raise Recusado("; ".join(erros))
    return sorted(saida, key=lambda x: (x["inicio"], x["id"]))


def resumo_do_estado(estado: dict) -> str:
    """O `GET /estado` do Worker em quatro linhas para o resumo da corrida, lidas no telemóvel."""
    jogos = ", ".join(str(j["id"]) for j in (estado.get("plano") or {}).get("jogos", []))
    tarefa = f" ({estado['tarefa']})" if estado.get("tarefa") else ""
    return "\n".join([
        "### O contentor agora", "",
        f"- **{estado.get('estado', '?')}**{tarefa}",
        f"- modo automático: **{'ligado' if estado.get('automatico') else 'desligado'}**",
        f"- jogos no plano: {jogos or 'nenhum'}",
        f"- acorda: {estado.get('acorda') or '—'} (UTC)",
    ])


def _ler_agenda(url: str) -> list[dict]:
    pedido = urllib.request.Request(url, headers={"User-Agent": "hoqueiAPP-ci"})
    with urllib.request.urlopen(pedido, timeout=20) as r:
        return json.load(r)["jogos"]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("jogos", nargs="?", default="",
                   help="os números dos jogos, separados por espaços ou vírgulas")
    p.add_argument("--resumo", action="store_true",
                   help="em vez de um plano: lê o `GET /estado` em stdin e escreve o resumo")
    p.add_argument("--agenda", default=AGENDA)
    args = p.parse_args(argv)
    if args.resumo:
        print(resumo_do_estado(json.load(sys.stdin)))
        return 0
    try:
        ids = ler_ids(args.jogos)
        try:
            agenda = _ler_agenda(args.agenda)
        except (OSError, ValueError, KeyError) as e:
            raise Recusado(f"a agenda do site de testes não se leu ({e})") from e
        escolhidos = plano(agenda, ids, datetime.now(timezone.utc))
    except Recusado as e:
        print(f"recusado: {e}", file=sys.stderr)
        return 2
    for j in escolhidos:
        print(j["linha"], file=sys.stderr)
    print(json.dumps({"jogos": [{"id": j["id"], "inicio": j["inicio"]} for j in escolhidos]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
