"""**Quanto dura o intervalo, por escalão** — a medição pedida pelo dono a 14/12/2026.

O ciclo ao vivo pede a ficha de um jogo ao intervalo de 30 em 30 s, como em tempo de jogo, e ao
intervalo não acontece nada. O dono propôs não pedir durante o intervalo e voltar um ou dois
minutos antes de ele acabar: *"o tempo de intervalo varia conforme o escalão. tu podes avaliar
vários jogos de cada escalão e fazer uma média"*.

**A ficha não guarda a hora do intervalo**, só o relógio de jogo ("fim da 1.ª parte aos 25:00"),
e os registos do ciclo também não o mostravam (verificado a 14/12/2026). Por isso mede-se ao vivo:
o ciclo já lê a ficha de cada jogo em cada volta, e escreve aqui a hora a que a vê entrar e sair do
intervalo. **0 pedidos à APL.** A precisão é a da volta, ±30 s.

Fica no arquivo privado do contentor (`medicoes/intervalos.jsonl`), e não no `/v1`: é uma medição
nossa e não faz parte do contrato público. Lê-se com o "PRODUÇÃO · Contentor — troca e
emergência" → **medir os intervalos**.

O resumo usa a **mediana** e não a média, para um intervalo que se arrastou por um problema na
pista não puxar o valor de um escalão inteiro.
"""
from __future__ import annotations

import json
import pathlib
import statistics
from datetime import datetime

#: um "intervalo" mais longo do que isto é um jogo parado, uma ficha que a mesa só fechou tarde ou
#: um ciclo que caiu a meio, e não um intervalo — fica de fora da conta
MAXIMO_S = 45 * 60


def ao_intervalo(periodo: str | None) -> bool:
    return bool(periodo) and periodo.strip().lower().startswith("intervalo")


def registar(caminho: pathlib.Path, jogo: dict, antes: str | None, depois: str | None,
             quando: datetime) -> bool:
    """Acrescenta uma linha se o jogo entrou ou saiu do intervalo entre a ficha guardada e a nova.

    Nunca pode deitar abaixo uma volta: é uma medição, e o ciclo existe para os resultados."""
    dentro_antes, dentro_agora = ao_intervalo(antes), ao_intervalo(depois)
    if dentro_antes == dentro_agora:
        return False
    linha = {"t": quando.isoformat(timespec="seconds"), "id": jogo.get("id"),
             "escalao": jogo.get("cat"), "evento": "entrou" if dentro_agora else "saiu",
             "de": antes, "para": depois}
    try:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with caminho.open("a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    except OSError:
        return False
    return True


def duracoes(linhas: list[dict]) -> list[dict]:
    """Cada intervalo medido: um `entrou` seguido de um `saiu` do mesmo jogo.

    Um jogo dos Escolares tem quatro partes e três intervalos, e cada um conta à parte."""
    abertos: dict = {}
    saida = []
    for l in sorted(linhas, key=lambda x: x["t"]):
        if l["evento"] == "entrou":
            abertos[l["id"]] = l
        elif l["evento"] == "saiu" and l["id"] in abertos:
            e = abertos.pop(l["id"])
            s = (datetime.fromisoformat(l["t"]) - datetime.fromisoformat(e["t"])).total_seconds()
            if 0 < s <= MAXIMO_S:
                saida.append({"id": l["id"], "escalao": e.get("escalao"), "segundos": s,
                              "depois_de": e.get("de")})
    return saida


def por_escalao(linhas: list[dict]) -> dict[str, dict]:
    """A mediana, os extremos e quantos intervalos, por escalão."""
    grupos: dict[str, list[float]] = {}
    jogos: dict[str, set] = {}
    for d in duracoes(linhas):
        grupos.setdefault(d["escalao"] or "?", []).append(d["segundos"])
        jogos.setdefault(d["escalao"] or "?", set()).add(d["id"])
    return {e: {"intervalos": len(v), "jogos": len(jogos[e]),
                "mediana_min": round(statistics.median(v) / 60, 1),
                "minimo_min": round(min(v) / 60, 1), "maximo_min": round(max(v) / 60, 1)}
            for e, v in sorted(grupos.items())}


def ler(caminho: pathlib.Path) -> list[dict]:
    if not caminho.exists():
        return []
    return [json.loads(l) for l in caminho.read_text(encoding="utf-8").splitlines() if l.strip()]
