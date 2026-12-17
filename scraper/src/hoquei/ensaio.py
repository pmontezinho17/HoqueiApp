"""**Uma ronda inteira sem um único pedido**, para medir quanto CPU e memória ela gasta.

Etapa 2a da fase 2 de "GitHub só código" (`docs/02`, Decisão 8): antes de escolher o tamanho do
contentor da Cloudflare, mede-se a ronda com as páginas gravadas em `data-samples/paginas/`. A
mais pequena das instâncias, a `lite`, tem 1/16 de vCPU e 256 MiB (documentação dos Containers,
lida a 03/12/2026) — e é por isso que a memória de pico importa mais do que o tempo.

Corre-se igual no portátil e dentro da imagem, e é isso que o põe aqui e não num script solto:

    uv run python -m hoquei.ensaio --destino /tmp/ensaio-v1           # a frio: destino vazio
    uv run python -m hoquei.ensaio --destino <cópia do /v1 publicado>  # uma ronda normal

**A rede fica fechada durante o ensaio**: a `Fonte` responde com as páginas gravadas, os emblemas
com um ficheiro local, e qualquer outro pedido HTTP rebenta. Um ensaio que pedisse uma página à
APL por engano era o contrário do que ele existe para provar.

O que as páginas gravadas não reproduzem, e fica escrito: todas as provas recebem o mesmo
calendário e a mesma classificação, e todas as fichas são a mesma ficha. O número de páginas
lidas e de jogos é o de uma ronda verdadeira; o conteúdo de cada uma não.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import resource
import sys
import time

import httpx

from . import cli
from .fonte import Fonte, Resposta, descodificar

RAIZ = pathlib.Path(__file__).resolve().parents[3]
PAGINAS = RAIZ / "data-samples" / "paginas"

#: que página gravada responde a cada tipo de pedido
GRAVADAS = {
    "competiciones": "apl-competicoes-t5.html",
    "calendario": "apl-calendario-432.html",
    "clasificacion": "apl-classificacao-432.html",
    "ficha": "apl-ficha-seniores-terminado.html",
    # a agenda da fonte (17/12/2026): o `publicar` não a pede, mas a noite do contentor sim, e um
    # ensaio que um dia a corra não deve rebentar por falta de página
    "agenda": "apl-agenda-2026-12-16.html",
}


class RedeFechada(RuntimeError):
    pass


def _fechar_a_rede() -> None:
    def recusar(self, request, *a, **k):
        raise RedeFechada(f"o ensaio não pede nada à rede: {request.url}")
    httpx.HTTPTransport.handle_request = recusar  # type: ignore[method-assign]


class FonteGravada(Fonte):
    """A `Fonte` com a mesma contagem de pedidos, mas sem rede nem espera."""

    def _esperar(self) -> None:
        pass

    def _obter(self, caminho: str, params: dict | None = None, tipo: str = "outro") -> Resposta:
        self.pedidos += 1
        self.por_tipo[tipo] = self.por_tipo.get(tipo, 0) + 1
        nome = GRAVADAS.get(tipo)
        if nome is None:
            raise RedeFechada(f"não há página gravada para {tipo} ({caminho} {params})")
        bruto = (PAGINAS / nome).read_bytes()
        return Resposta(url=f"gravada:{nome}", html=descodificar(caminho, bruto), bruto=bruto)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="hoquei.ensaio", description=__doc__.splitlines()[0])
    p.add_argument("--destino", required=True)
    p.add_argument("--emblema", default=None,
                   help="ficheiro que responde a todos os emblemas (default: o primeiro de web/static/emblemas)")
    args = p.parse_args(argv)

    emblema = pathlib.Path(args.emblema) if args.emblema else next((RAIZ / "web/static/emblemas").iterdir())
    bytes_emblema = emblema.read_bytes()
    _fechar_a_rede()
    cli.Fonte = FonteGravada  # type: ignore[misc]
    cli._buscar_emblema = lambda url, intervalo=1.0: bytes_emblema  # type: ignore[assignment]

    destino = pathlib.Path(args.destino)
    destino.mkdir(parents=True, exist_ok=True)
    rondas = destino / "ensaio-rondas.jsonl"

    feitos: list[FonteGravada] = []
    original_enter = FonteGravada.__enter__

    def guardar(self):
        feitos.append(self)
        return original_enter(self)
    FonteGravada.__enter__ = guardar  # type: ignore[method-assign]

    t0, c0 = time.monotonic(), time.process_time()
    codigo = cli.main(["publicar", "--tenant", "aplisboa", "--destino", str(destino),
                       "--rondas", str(rondas), "--sem-guarda"])
    parede, cpu = time.monotonic() - t0, time.process_time() - c0
    # no macOS o `ru_maxrss` vem em bytes; no Linux, em KiB
    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    pico_mib = pico / 2**20 if sys.platform == "darwin" else pico / 2**10
    pedidos = sum(f.pedidos for f in feitos)
    print(json.dumps({
        "codigo": codigo,
        "pedidos_que_faria": pedidos,
        "por_tipo": {k: v for f in feitos for k, v in f.por_tipo.items()},
        "cpu_s": round(cpu, 2),
        "parede_sem_esperas_s": round(parede, 2),
        # A `Fonte._esperar` conta o tempo desde o último pedido, e por isso o trabalho entre dois
        # pedidos cabe dentro do segundo de espera em vez de se lhe somar. A ronda verdadeira dura
        # o maior dos dois, mais a rede — que é o que se quer saber de uma instância lenta: se o
        # trabalho já não cabe no segundo, é ele que manda. Até 03/12/2026 isto somava os dois.
        "parede_a_1_por_segundo_s": round(max(parede, pedidos), 1),
        "memoria_pico_mib": round(pico_mib, 1),
        "ficheiros_escritos": sum(1 for x in destino.rglob("*") if x.is_file()),
    }, ensure_ascii=False))
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
