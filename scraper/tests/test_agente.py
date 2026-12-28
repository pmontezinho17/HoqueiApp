"""Nenhum `User-Agent` nosso aponta para o repositório.

**Porquê um teste e não só uma regra escrita.** Pela Decisão 8 (fase 4) o repositório fecha-se,
e um repositório privado responde 404 a quem visite o endereço. A postura com a fonte exige um
`User-Agent` identificável **com contacto**, e um contacto que dá 404 é pior do que nenhum,
porque parece um contacto. Isto corrigiu-se a 10/12/2026 em sete `User-Agent` de seis ficheiros,
em três tempos de execução diferentes — Python do raspador, Python dos `scripts/` e JavaScript
dos Workers — que não podem partilhar uma constante. O que os pode segurar aos três é um teste.

Procura-se o endereço do repositório **em qualquer ficheiro de código**, e não só nas linhas de
`User-Agent`: um agente novo pode escrever o cabeçalho de outra maneira, e a asneira é a mesma.
"""
from __future__ import annotations

import pathlib
import re

from hoquei import agente

RAIZ = pathlib.Path(__file__).resolve().parent.parent.parent
REPO = "github.com/pmontezinho17/HoqueiApp"
#: Onde vive código que fala com a fonte, com o nosso site ou com a API da GitHub.
PASTAS = ("scraper/src", "scripts", "worker", "web/src", "web/functions")
#: O `agente.py` explica a regra e tem de poder citar o endereço antigo para a explicar.
EXCEPCOES = {"scraper/src/hoquei/agente.py"}


def _ficheiros():
    for pasta in PASTAS:
        for f in (RAIZ / pasta).rglob("*"):
            if f.suffix in (".py", ".js", ".ts") and "node_modules" not in f.parts:
                yield f


def test_nenhum_agente_aponta_para_o_repositorio():
    maus = [
        f"{f.relative_to(RAIZ)}:{n}"
        for f in _ficheiros()
        if str(f.relative_to(RAIZ)) not in EXCEPCOES
        for n, linha in enumerate(f.read_text(encoding="utf-8").splitlines(), 1)
        if REPO in linha
    ]
    assert not maus, (
        "o endereço do repositório num ficheiro de código — em privado dá 404:\n  "
        + "\n  ".join(maus)
    )


def test_o_contacto_e_o_site_e_tem_o_mais():
    """O `+` à frente do URL é a convenção de quem lê registos de servidor."""
    assert agente.ua("hoqueiAPP/0.1") == "hoqueiAPP/0.1 (+https://hoquei.pages.dev)"


def test_o_prefixo_sobrevive():
    """O contador de produção reconhece-nos pelo prefixo (`NOSSO`, no `_middleware.js`)."""
    assert agente.ua("hoqueiAPP-registo/1.0").startswith("hoqueiAPP")
