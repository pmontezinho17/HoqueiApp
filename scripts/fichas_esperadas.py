"""**O que o leitor de Python tira de cada ficha da APL**, para o leitor em JavaScript se comparar.

O leitor da ficha vai existir em duas línguas (Decisão 9 em `docs/02-arquitetura-e-stack.md`): o de
Python na ronda, e o de JavaScript dentro do Durable Object, no ao vivo. Dois leitores só são
seguros se derem o mesmo, e é isso que isto fixa: para cada ficha gravada, o dicionário que o
`para_dicionario(ficha(...))` dá, em `data-samples/fichas-esperadas/`. O
`worker/ficha/teste.mjs` exige que o de JavaScript dê exactamente o mesmo; o
`scraper/tests/test_fichas_esperadas.py` exige que estes ficheiros sejam o que o de Python dá hoje.
Mudar o leitor de Python obriga a correr isto outra vez, e o teste do outro lado diz o que falta.

    cd scraper && uv run python ../scripts/fichas_esperadas.py            # as de data-samples/
    cd scraper && uv run python ../scripts/fichas_esperadas.py --brutas DIR --saida DIR2
"""
from __future__ import annotations

import argparse
import gzip
import json
import pathlib

from hoquei.modelos import para_dicionario
from hoquei.parsers.jogo import ficha

RAIZ = pathlib.Path(__file__).resolve().parents[1]
AMOSTRAS = RAIZ / "data-samples" / "paginas"
ESPERADAS = RAIZ / "data-samples" / "fichas-esperadas"


def esperada(html: str) -> dict:
    return para_dicionario(ficha(html, 0))


def das_amostras() -> dict[str, dict]:
    # o partido.asp vem em Windows-1252 (ver `fonte._texto`), e as amostras estão como vieram
    return {f.stem: esperada(f.read_bytes().decode("cp1252")) for f in sorted(AMOSTRAS.glob("apl-ficha-*.html"))}


def escrever(saida: pathlib.Path, fichas: dict[str, dict]) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    for nome, d in fichas.items():
        (saida / f"{nome}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--brutas", type=pathlib.Path, help="uma pasta de fichas brutas (.html.gz, em UTF-8)")
    p.add_argument("--saida", type=pathlib.Path, default=ESPERADAS)
    a = p.parse_args()
    if a.brutas:
        fichas = {f.relative_to(a.brutas).as_posix().replace("/", "__").removesuffix(".html.gz"):
                  esperada(gzip.decompress(f.read_bytes()).decode("utf-8"))
                  for f in sorted(a.brutas.rglob("*.html.gz"))}
    else:
        fichas = das_amostras()
    escrever(a.saida, fichas)
    print(f"{len(fichas)} fichas em {a.saida}")


if __name__ == "__main__":
    main()
