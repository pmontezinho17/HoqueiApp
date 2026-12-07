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
import contextlib
import io
import json
import os
import pathlib
import resource
import sys
import tarfile
import time
from collections import Counter

import httpx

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


#: o compasso do ciclo ao vivo de produção (`scripts/aovivo.sh`), para o site de testes ver o mesmo
VOLTA_S = 30
#: a espera entre pedidos no piloto: meio pedido por segundo, ao lado do de produção (05/12/2026)
INTERVALO_PILOTO = 2.0
#: um contentor não fica à espera de um jogo que só começa daqui a mais do que isto; sai, e o
#: despertador do Worker volta a lançá-lo — esperar sem contentor não custa nada
ESPERA_MAX_MIN = 35
#: o tecto de uma corrida; a seguinte começa no despertador
HORAS_MAX = 5.0


def _linhas_do_aovivo(saida: str) -> dict:
    """As três linhas que o `cli aovivo` escreve para quem o corre em ciclo."""
    fora = {"a_decorrer": 0, "por_vir": 0, "proximo": ""}
    for l in saida.splitlines():
        k, _, v = l.partition("=")
        if k in ("a_decorrer", "por_vir"):
            fora[k] = int(v or 0)
        elif k == "proximo":
            fora[k] = v.strip()
    return fora


def _minutos_ate(hora: str, agora) -> float | None:
    try:
        h, m = (int(x) for x in hora.split(":"))
    except ValueError:
        return None
    return h * 60 + m - (agora.hour * 60 + agora.minute + agora.second / 60)


def _terminados(destino: pathlib.Path, ids: list[int]) -> list[int]:
    fora = []
    for i in ids:
        try:
            if json.loads((destino / "match" / f"{i}.json").read_text()).get("estado") == "Jogo Terminado":
                fora.append(i)
        except (OSError, json.JSONDecodeError):
            pass
    return fora


def aovivo(balde, raiz: pathlib.Path, jogos: list[int], *, correr=None, avisar=None,
           relogio=time.monotonic, dormir=time.sleep, agora_lisboa=None,
           horas_max: float = HORAS_MAX) -> dict:
    """**O ciclo ao vivo do site de testes, só dos jogos escolhidos** — o piloto de 05/12/2026.

    O mesmo que o `scripts/aovivo.sh` de produção faz, sem git nem publicação do Pages: de 30 em
    30 s, o `cli aovivo` com `--so-jogos` e `--intervalo 2`, e o que mudou vai para o balde, que
    o site de testes serve logo. **Custo à APL: ~95 a 135 pedidos por jogo seguido.** Medido no
    piloto de 05 e 06/12/2026: 138 a 175, dos quais ~47 antes do apito; com o pré-jogo de 5 em 5
    minutos (`cli._vale_a_ficha`, 06/12) esses passam a 1 a 5.

    O arquivo guarda-se em cada volta que mudou alguma coisa e antes dos ficheiros, pela mesma
    razão da `ronda`: se o botão do site de testes correr a meio, parte do mais recente.
    """
    correr = correr or cli.main
    avisar = avisar or (lambda _: None)
    agora_lisboa = agora_lisboa or cli._agora
    arquivo = balde.obter(ESTADO)
    if arquivo is None:
        medida = {"codigo": 3, "fim": "sem arquivo", "erro": f"o balde não tem {ESTADO} — corre primeiro a ronda"}
        avisar(medida)
        return medida
    abrir(arquivo, raiz)
    destino = raiz / PREFIXO
    so = ",".join(str(i) for i in jogos)
    t0, volta, enviados, vazias = relogio(), 0, 0, 0
    fim = "o tecto da corrida"
    while relogio() - t0 < horas_max * 3600:
        volta += 1
        v0 = relogio()
        antes = r2.retrato(raiz, PREFIXO)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            codigo = correr(["aovivo", "--tenant", "aplisboa", "--destino", str(destino),
                             "--ronda", str(volta), "--so-jogos", so,
                             "--intervalo", str(INTERVALO_PILOTO)])
        linhas = _linhas_do_aovivo(buf.getvalue())
        depois = r2.retrato(raiz, PREFIXO)
        mudaram = r2.a_enviar(depois, antes)
        if mudaram:
            balde.por(ESTADO, fechar(raiz), "application/gzip")
            falhados = r2.enviar(balde, raiz, mudaram)
            enviados += len(mudaram) - len(falhados)
        terminados = _terminados(destino, jogos)
        avisar({"volta": volta, "codigo": codigo, **linhas, "mudaram": len(mudaram),
                "terminados": terminados})
        if set(terminados) >= set(jogos):
            fim = "todos os jogos escolhidos terminaram"
            break
        if linhas["a_decorrer"] == 0:
            faltam = _minutos_ate(linhas["proximo"], agora_lisboa()) if linhas["proximo"] else None
            if faltam is not None and faltam > ESPERA_MAX_MIN:
                fim = f"o próximo é às {linhas['proximo']}: o despertador volta a lançar"
                break
            if not linhas["proximo"]:
                vazias += 1
                # três voltas sem nada a decorrer e nada por começar hoje: o dia acabou
                if vazias >= 3:
                    fim = "nada a decorrer e nada por começar hoje"
                    break
        else:
            vazias = 0
        dormir(max(0.0, VOLTA_S - (relogio() - v0)))
    medida = {"codigo": 0, "voltas": volta, "enviados": enviados, "fim": fim,
              "terminados": _terminados(destino, jogos), "segundos": round(relogio() - t0, 1)}
    # o aviso final: é por ele que o despertador sabe que a corrida acabou, mesmo que o objecto
    # tenha sido despejado e ninguém tenha recebido o fim do `exec`
    avisar(medida)
    return medida


def _avisar_o_worker(estado: dict) -> None:
    """O progresso de cada volta, para o `/estado` do Worker. Uma corrida de horas não pode
    depender de o Worker ficar à espera da saída do `exec` até ao fim."""
    base, chave = os.environ.get("WORKER"), os.environ.get("CHAVE")
    if not (base and chave):
        return
    try:
        httpx.post(f"{base}/progresso", json=estado, timeout=10,
                   headers={"Authorization": f"Bearer {chave}"})
    except httpx.HTTPError:
        pass                                    # o progresso é um aviso; a volta seguinte repete


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="hoquei.contentor", description=__doc__.splitlines()[0])
    p.add_argument("tarefa", choices=["ronda", "aovivo"])
    p.add_argument("--raiz", default="/tmp/static")
    p.add_argument("--jogos", default="", help="no `aovivo`: os ids a seguir, separados por vírgulas")
    a = p.parse_args(argv)
    raiz = pathlib.Path(a.raiz)
    raiz.mkdir(parents=True, exist_ok=True)
    # Os pedidos contam-se nas `Fonte` que a tarefa abrir, à saída de cada uma; os emblemas ficam
    # fora, como ficam da `Fonte` (ver `cli._buscar_emblema`), e a consola conta-os à parte.
    #
    # **Guardam-se os números, e não a `Fonte`.** Até 06/12/2026 guardava-se cada `Fonte` numa
    # lista para somar no fim, e no ciclo ao vivo há uma por volta — com o cliente `httpx` dela,
    # e o contexto SSL do cliente, presos à lista até a corrida acabar. No piloto de 05 e 06/12 a
    # memória subiu 0,7 MiB por volta (161 MiB em 154 voltas, 183 MiB em 184, fosse qual fosse o
    # número de jogos), e os 256 MiB do contentor `lite` enchiam-se perto das 280 voltas, duas
    # horas e meia. Medido no portátil nesse dia: 184 `Fonte` guardadas, +129 MiB; só os números,
    # +5 MiB.
    contagem = {"pedidos": 0, "por_tipo": Counter()}
    sair = cli.Fonte.__exit__

    def contar(self, *exc):
        contagem["pedidos"] += self.pedidos
        contagem["por_tipo"].update(self.por_tipo)
        return sair(self, *exc)
    cli.Fonte.__exit__ = contar  # type: ignore[method-assign]
    try:
        if a.tarefa == "ronda":
            medida = ronda(r2._balde_do_ambiente(), raiz)
        else:
            ids = [int(x) for x in a.jogos.split(",") if x.strip()]
            medida = (aovivo(r2._balde_do_ambiente(), raiz, ids, avisar=_avisar_o_worker) if ids
                      else {"codigo": 2, "erro": "sem jogos escolhidos"})
    except Exception as e:                      # rede, credenciais, R2: a linha de medida diz o quê
        medida = {"codigo": 1, "erro": f"{type(e).__name__}: {e}"}
    finally:
        cli.Fonte.__exit__ = sair  # type: ignore[method-assign]
    medida["pedidos"] = contagem["pedidos"]
    # somados: no ciclo ao vivo há uma `Fonte` por volta
    medida["por_tipo"] = dict(contagem["por_tipo"])
    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    medida["memoria_pico_mib"] = round(pico / 2**20 if sys.platform == "darwin" else pico / 2**10, 1)
    medida["origem_ronda"] = os.environ.get("ORIGEM_RONDA")
    # a última linha é a medida, que o Worker lê (`medidaDoEnsaio`, em `worker/raspador`)
    print(json.dumps({a.tarefa: medida}, ensure_ascii=False))
    return medida["codigo"]


if __name__ == "__main__":
    raise SystemExit(main())
