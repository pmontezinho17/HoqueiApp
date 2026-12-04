"""**A ronda do site de testes, dentro do contentor da Cloudflare** — etapa 2c de "GitHub só código".

`docs/02`, Decisão 8. O contentor não tem disco que fique: cada corrida começa sem nada. Por isso
o estado vem do balde de testes e volta para lá, num arquivo só (`ESTADO`), e a ronda faz o que o
botão "ronda normal" faz nas Actions:

1. lê o arquivo `estado/v1.tar.gz` do balde e abre-o — o `/v1` e os emblemas do site de testes;
2. corre a ronda, o que mudou, com o raspador da imagem (o do `dev`);
3. faz o `prejogo/` a partir das fichas em disco, sem pedidos;
4. **guarda o arquivo primeiro** e só depois envia os ficheiros que a ronda mudou.

**A ordem do 4 é a que não perde dados.** O botão do site de testes publica o balde a partir do
arquivo, com `--tudo --apagar`. Se o envio dos ficheiros falhar com o arquivo já guardado, o
próximo botão repara o balde; ao contrário, com os ficheiros novos no balde e o arquivo velho, o
próximo botão punha os velhos por cima.

**O arquivo vive no balde de testes, e não no `ok4sticks-historico`, desde 04/12/2026**: a chave de
testes que o contentor recebe só chega a esse balde, por decisão do dono a 03/12 — uma chave de
testes nunca serve a produção. Fica fora do `/v1`, e por isso a Function do site não o serve.

**Custo à APL: o de uma ronda normal**, ~40 pedidos fora de jornada (medido a 30/10/2026), a um
por segundo, contados na consola como os do botão (`ORIGEM_RONDA=testes`). Só corre quando o dono
carrega no "DEV · Ronda no contentor", e esse botão recusa correr com o ciclo ao vivo a pedir.

    python -m hoquei.contentor ronda   # com R2_CONTA, R2_CHAVE_ID, R2_CHAVE_SEGREDO e R2_BALDE
"""
from __future__ import annotations

import argparse
import io
import json
import os
import pathlib
import resource
import sys
import tarfile
import time

from . import cli, r2

#: a chave do arquivo no balde de testes — fora do `v1/`, que é o que a Function serve
ESTADO = "estado/v1.tar.gz"
PREFIXO = "v1/aplisboa/2026-27"


def abrir(arquivo: bytes, raiz: pathlib.Path) -> None:
    """Abre o arquivo do estado em `raiz`, recusando o que sair dela."""
    with tarfile.open(fileobj=io.BytesIO(arquivo), mode="r:gz") as t:
        t.extractall(raiz, filter="data")


def fechar(raiz: pathlib.Path) -> bytes:
    """O arquivo com o `v1` e os `emblemas`, como o botão do site de testes o faz."""
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        for nome in ("v1", "emblemas"):
            if (raiz / nome).exists():
                t.add(raiz / nome, arcname=nome)
    return b.getvalue()


def ronda(balde: r2.Balde, raiz: pathlib.Path, publicar=None, prejogo=None) -> dict:
    """A ronda inteira. `publicar` e `prejogo` são o `cli.main`, trocáveis nos testes."""
    publicar = publicar or cli.main
    prejogo = prejogo or cli.main
    t0 = time.monotonic()
    arquivo = balde.obter(ESTADO)
    if arquivo is None:
        # **Nunca começar do vazio**: uma ronda normal por cima de nada lia a época inteira,
        # ~560 pedidos, e o arquivo a guardar seria o de uma árvore incompleta.
        return {"codigo": 3, "erro": f"o balde não tem {ESTADO} — corre primeiro o botão do site de testes"}
    abrir(arquivo, raiz)
    destino = raiz / PREFIXO
    antes = r2.retrato(raiz, PREFIXO)

    codigo = publicar(["publicar", "--tenant", "aplisboa", "--destino", str(destino),
                       "--rondas", str(raiz / "rondas.jsonl")])
    if codigo == 0:
        codigo = prejogo(["prejogo", "--destino", str(destino)])
    if codigo != 0:
        # nada se escreve: o balde e o arquivo ficam como estavam
        return {"codigo": codigo, "erro": "a ronda falhou — nada foi escrito no balde"}

    depois = r2.retrato(raiz, PREFIXO)
    mudaram = r2.a_enviar(depois, antes)
    sumiram = sorted(set(antes) - set(depois))
    novo = fechar(raiz)
    balde.por(ESTADO, novo, "application/gzip")
    falhados = r2.enviar(balde, raiz, mudaram)
    for chave in sumiram:
        balde.apagar(chave)
    return {"codigo": 1 if falhados else 0, "mudaram": len(mudaram), "apagados": len(sumiram),
            "falhados": len(falhados), "arquivo_mib": round(len(novo) / 2**20, 2),
            "segundos": round(time.monotonic() - t0, 1)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="hoquei.contentor", description=__doc__.splitlines()[0])
    p.add_argument("tarefa", choices=["ronda"])
    p.add_argument("--raiz", default="/tmp/static")
    a = p.parse_args(argv)
    raiz = pathlib.Path(a.raiz)
    raiz.mkdir(parents=True, exist_ok=True)
    # os pedidos contam-se nas `Fonte` que a ronda abrir, como no `ensaio`; os emblemas ficam
    # fora, como ficam da `Fonte` (ver `cli._buscar_emblema`), e a consola conta-os à parte
    fontes: list = []
    entrar = cli.Fonte.__enter__

    def guardar(self):
        fontes.append(self)
        return entrar(self)
    cli.Fonte.__enter__ = guardar  # type: ignore[method-assign]
    try:
        medida = ronda(r2._balde_do_ambiente(), raiz)
    except Exception as e:                      # rede, credenciais, R2: a linha de medida diz o quê
        medida = {"codigo": 1, "erro": f"{type(e).__name__}: {e}"}
    finally:
        cli.Fonte.__enter__ = entrar  # type: ignore[method-assign]
    medida["pedidos"] = sum(f.pedidos for f in fontes)
    medida["por_tipo"] = {k: v for f in fontes for k, v in f.por_tipo.items()}
    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    medida["memoria_pico_mib"] = round(pico / 2**20 if sys.platform == "darwin" else pico / 2**10, 1)
    medida["origem_ronda"] = os.environ.get("ORIGEM_RONDA")
    # a última linha é a medida, que o Worker lê (`medidaDoEnsaio`, em `worker/raspador`)
    print(json.dumps({"ronda": medida}, ensure_ascii=False))
    return medida["codigo"]


if __name__ == "__main__":
    raise SystemExit(main())
