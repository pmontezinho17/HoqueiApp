"""**As fichas da APL, tal como vieram, guardadas no balde do DEV** (20/12/2026).

Para o leitor da ficha em JavaScript (Decisão 9 em `docs/02-arquitetura-e-stack.md`) dar o mesmo
que o de Python, o teste precisa de fichas reais em todos os estados — e em `data-samples/` há
cinco da APL. Cada volta já pede a ficha de cada jogo a decorrer; guardá-la custa **zero pedidos à
APL**. É também o primeiro passo do recolhedor: a resposta bruta num sítio só.

Não se guarda cada volta — o relógio muda a página de 30 em 30 s. Guarda-se a primeira de cada jogo,
uma de 3 em 3 min quando mudou, e a primeira que diz "Terminado". Ficam em
`brutas/aplisboa/partido/<id>/<hora>.html.gz`, fora do `v1/` que o site de testes serve.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import pathlib
from datetime import datetime, timezone

#: onde ficam no disco à espera de ir para o balde
PASTA = "brutas"
#: a última guardada de cada jogo, dentro do arquivo (com as `medicoes`, que não são públicas)
REGISTO = "medicoes/brutas.json"
#: de quanto em quanto tempo se guarda uma ficha que mudou
CADA_S = 180


def _registo(raiz: pathlib.Path) -> dict:
    try:
        return json.loads((raiz / REGISTO).read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def guardar(raiz: pathlib.Path, id_jogo: int, html: str, agora: float) -> bool:
    """Guarda a ficha no disco se valer a pena; devolve se guardou."""
    reg = _registo(raiz)
    ultima = reg.get(str(id_jogo)) or {}
    resumo = hashlib.sha256(html.encode()).hexdigest()[:16]
    terminado = "Terminado" in html
    if ultima.get("resumo") == resumo:
        return False
    if ultima and agora - float(ultima.get("em", 0)) < CADA_S and not (terminado and not ultima.get("terminado")):
        return False
    hora = datetime.fromtimestamp(agora, timezone.utc).strftime("%Y%m%dT%H%M%S")
    alvo = raiz / PASTA / f"aplisboa/partido/{id_jogo}/{hora}.html.gz"
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_bytes(gzip.compress(html.encode("utf-8")))
    reg[str(id_jogo)] = {"em": agora, "resumo": resumo, "terminado": terminado or bool(ultima.get("terminado"))}
    (raiz / REGISTO).parent.mkdir(parents=True, exist_ok=True)
    (raiz / REGISTO).write_text(json.dumps(reg))
    return True


def enviar(balde, raiz: pathlib.Path) -> int:
    """Envia as que estão no disco e apaga-as; uma que falhe fica para a volta seguinte."""
    enviadas = 0
    for f in sorted((raiz / PASTA).rglob("*.html.gz")):
        chave = f"{PASTA}/{f.relative_to(raiz / PASTA).as_posix()}"
        try:
            balde.por(chave, f.read_bytes(), "application/gzip")
        except Exception:                       # uma amostra nunca atrapalha a volta
            continue
        f.unlink()
        enviadas += 1
    return enviadas
