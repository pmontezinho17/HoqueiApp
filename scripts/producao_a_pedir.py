"""O contentor de produção está a pedir à APL agora? Para as guardas dos botões do DEV.

**Desde a troca de 13/12/2026 o ao vivo de produção corre no contentor da Cloudflare, e não no
`aovivo.yml` das Actions** — e as guardas de "DEV · Ronda no contentor" e de "DEV · Site de testes"
só olhavam para as Actions. Visto a 17/12/2026: durante um jogo, um clique no DEV passava a guarda
e a APL recebia dois pedidos por segundo, um de cada raspador. Isto lê o `/estado` do contentor de
produção — **0 pedidos à APL** — e diz o que a guarda deve fazer.

Saída (código): 0 livre · 10 uma ronda a correr (esperar) · 11 o ao vivo a correr (recusar) ·
12 não se leu (recusar: em dúvida, não se pede). Escreve sempre uma linha a dizer porquê.

Uso: `ENDERECO=... CHAVE=... python3 scripts/producao_a_pedir.py`
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

#: as tarefas do contentor que pedem à APL; o `ensaio` lê páginas gravadas e o `trazer` e os
#: `intervalos` só lêem o balde
PEDEM = {"ronda", "aovivo", "semear"}
LIVRE, RONDA, AOVIVO, ILEGIVEL = 0, 10, 11, 12


def decidir(estado: dict | None) -> tuple[int, str]:
    if not isinstance(estado, dict) or "estado" not in estado:
        return ILEGIVEL, f"o /estado de produção não se leu: {str(estado)[:200]}"
    tarefa, desde = estado.get("tarefa"), estado.get("inicio")
    if estado["estado"] != "a correr" or tarefa not in PEDEM:
        return LIVRE, f"o contentor de produção não está a pedir à APL ({estado['estado']}, {tarefa})"
    if tarefa == "aovivo":
        return AOVIVO, f"o ciclo ao vivo de produção está a correr desde {desde}: há jogos e ele já pede à APL"
    return RONDA, f"o contentor de produção está a fazer '{tarefa}' desde {desde}"


def ler(endereco: str, chave: str) -> dict | None:
    # com o `User-Agent` por omissão do `urllib` a Cloudflare responde 403 antes de chegar ao Worker
    # (medido a 17/12/2026: 403 com a chave certa, e o `curl` passava)
    pedido = urllib.request.Request(f"{endereco}/estado", headers={
        "Authorization": f"Bearer {chave}", "User-Agent": "ok4sticks-guarda-dev/1"})
    try:
        with urllib.request.urlopen(pedido, timeout=30) as r:
            return json.load(r)
    except Exception as e:                      # rede, 401, JSON: a guarda recusa e diz porquê
        return {"erro": f"{type(e).__name__}: {e}"}


if __name__ == "__main__":
    codigo, porque = decidir(ler(os.environ["ENDERECO"], os.environ["CHAVE"]))
    print(porque)
    sys.exit(codigo)
