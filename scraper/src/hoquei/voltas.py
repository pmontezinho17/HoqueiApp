"""**O ao vivo em voltas curtas** (20/12/2026, Decisão 9 em `docs/02-arquitetura-e-stack.md`).

Uma volta é um processo que lê, troca só as peças que mudaram, e sai: o despertador do Worker
lança-a de 30 em 30 s. Entre duas voltas não fica nada a correr.

**Porque é que o ciclo de horas acabou.** O ensaio de avarias de 20/12/2026 reiniciou o objecto do
Worker a meio do ciclo: o processo morreu e o contentor ficou de pé, calado, e os três jogos do
ensaio ficaram **307 s** sem se actualizar até o vigia dar por isso. Um processo de 5 h preso a um
objecto que a Cloudflare reinicia quando quer (publicações, mudança de máquina) vai morrer a meio;
cada correcção desde 16/12 tapou um sintoma disso. Com voltas, um reinício perde no máximo a volta
em curso, e a seguinte arranca sozinha.

**O estado que passava de volta em volta na memória** — o número da volta, o que o R2 recusou, a
hora a que cada jogo acabou e quantas fichas já se pediram à espera do boletim — vive agora em
`medicoes/voltas.json`, dentro do arquivo: sobrevive à volta e, quando o arquivo se guarda, ao
contentor.

**O disco do contentor é uma cache, e o R2 é a verdade.** A primeira volta de um contentor novo
abre o arquivo do balde e reconcilia; as seguintes partem do disco, como o ciclo longo partia.

**Custo à APL: o mesmo do ciclo longo** — cada volta é o mesmo `cli aovivo` de antes, uma ficha
por jogo a decorrer, a um pedido por segundo em produção e de 2 em 2 s no DEV.
"""
from __future__ import annotations

import contextlib
import fcntl
import io
import json
import pathlib
import time

from . import brutas, cli, leituras, r2
from .contentor import (ESTADO, PREFIXO, REGISTO_INTERVALOS, _a_falha, _concluidos, _enviar_o_que_mudou,
                        _linhas_do_aovivo, _registar_falha, _terminados, abrir, fechar, inicio_do_bloco,
                        reconciliar, trazer_do_objecto)

#: o estado que passa de uma volta para a seguinte, dentro do arquivo (com as `medicoes`, que não
#: são públicas)
ESTADO_VOLTAS = "medicoes/voltas.json"
#: o trinco: duas voltas nunca correm ao mesmo tempo na mesma árvore. Acontece se o objecto
#: reiniciar a meio de uma volta — o processo dela continua, e o despertador da instância nova lança
#: outra. A segunda sai logo, sem pedir nada, e a volta seguinte corre normalmente.
TRINCO = ".volta.lock"
#: o código de saída de uma volta que encontrou outra a correr
OCUPADO = 75
#: sem volta há mais do que isto, é um bloco novo: a agenda da fonte no início dele (1 pedido, ver
#: `contentor.inicio_do_bloco`). O ciclo longo fazia-o no arranque de cada corrida.
BLOCO_NOVO_S = 20 * 60


def _ler_estado(raiz: pathlib.Path) -> dict:
    try:
        e = json.loads((raiz / ESTADO_VOLTAS).read_text())
    except (OSError, json.JSONDecodeError):
        e = {}
    return {"volta": int(e.get("volta") or 0), "ultima": e.get("ultima"),
            "por_reenviar": list(e.get("por_reenviar") or []),
            # as chaves do JSON são texto; os ids são números
            "fins": {int(k): float(v) for k, v in (e.get("fins") or {}).items()},
            "tentativas": {int(k): int(v) for k, v in (e.get("tentativas") or {}).items()},
            "vistos": [int(x) for x in e.get("vistos") or []], "ja": [int(x) for x in e.get("ja") or []]}


def _guardar_estado(raiz: pathlib.Path, e: dict) -> None:
    (raiz / ESTADO_VOLTAS).parent.mkdir(parents=True, exist_ok=True)
    (raiz / ESTADO_VOLTAS).write_text(json.dumps(
        {**e, "fins": {str(k): v for k, v in e["fins"].items()},
         "tentativas": {str(k): v for k, v in e["tentativas"].items()}}, ensure_ascii=False))


@contextlib.contextmanager
def trinco(raiz: pathlib.Path):
    """`True` se esta volta ficou com a árvore; `False` se outra a tem. Solta-se quando o processo
    sai, morra ele como morrer — é do sistema, e não de um ficheiro que alguém tenha de apagar."""
    raiz.mkdir(parents=True, exist_ok=True)
    with open(raiz / TRINCO, "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def volta(balde, raiz: pathlib.Path, jogos: list[int], *, correr=None, rondas: bool = False,
          intervalo: float = 2.0, todos: bool = False, agora=time.time, agora_lisboa=None,
          ler_agenda=None, fazer_ronda=None, guardar_brutas: bool = False) -> dict:
    """Uma volta: o `cli aovivo`, o que mudou para o balde, e a ficha depois dos jogos.

    O mesmo que `contentor.aovivo` faz em cada volta do ciclo, e pela mesma ordem: o arquivo
    primeiro, e depois os ficheiros, para um envio que falhe se reconciliar na volta seguinte.
    """
    correr = correr or cli.main
    agora_lisboa = agora_lisboa or cli._agora
    destino = raiz / PREFIXO
    t0 = agora()
    medida: dict = {}
    if not (destino / "agenda.json").exists():
        # um contentor novo: o disco está vazio, e o R2 é a verdade
        arquivo = balde.obter(ESTADO)
        if arquivo is None:
            return {"codigo": 3, "erro": f"o balde não tem {ESTADO} — corre primeiro a ronda", "onde": "volta: arranque"}
        abrir(arquivo, raiz)
        trazer_do_objecto(balde, raiz)
        medida["a_frio"] = {"reconciliado": reconciliar(balde, raiz)}
    e = _ler_estado(raiz)
    n = e["volta"] + 1
    if rondas and (e["ultima"] is None or t0 - e["ultima"] > BLOCO_NOVO_S):
        try:
            bloco = inicio_do_bloco(balde, raiz, agora_lisboa(), ler=ler_agenda,
                                    **({"fazer_ronda": fazer_ronda} if fazer_ronda else {}))
        except Exception as ex:                 # a agenda é um extra: nunca impede a volta
            falha = _a_falha(ex, tarefa="início do bloco")
            _registar_falha(raiz, falha)
            bloco = {"erro": falha["erro"], "onde": falha["onde"]}
        medida["inicio_do_bloco"] = {k: v for k, v in bloco.items() if k != "plano"}
        if "plano" in bloco:
            medida["plano"] = bloco["plano"]

    antes = r2.retrato(raiz, PREFIXO)
    buf = io.StringIO()
    # as fichas que esta volta já pede, guardadas tal como vieram (ver `brutas.py`): 0 pedidos
    jogo_da_fonte = cli.Fonte.jogo
    if guardar_brutas:
        def jogo(fonte, id_jogo):
            r = jogo_da_fonte(fonte, id_jogo)
            try:
                brutas.guardar(raiz, id_jogo, r.html, agora())
            except Exception:                   # uma amostra nunca atrapalha a volta
                pass
            return r
        cli.Fonte.jogo = jogo
    with contextlib.redirect_stdout(buf), contextlib.ExitStack() as repor:
        repor.callback(setattr, cli.Fonte, "jogo", jogo_da_fonte)
        codigo = correr(["aovivo", "--tenant", "aplisboa", "--destino", str(destino),
                         "--ronda", str(n), *([] if todos else ["--so-jogos", ",".join(str(i) for i in jogos)]),
                         "--intervalo", str(intervalo),
                         "--registo-intervalos", str(raiz / REGISTO_INTERVALOS)])
    linhas = _linhas_do_aovivo(buf.getvalue())
    mudaram = r2.a_enviar(r2.retrato(raiz, PREFIXO), antes)
    por_reenviar = set(e["por_reenviar"]) | set(mudaram)

    # quando acabou cada jogo: só conta o que esta corrente de voltas viu a decorrer. Um jogo que já
    # chega terminado foi tratado por quem o viu acabar (o ciclo longo, ou um contentor anterior).
    terminados = _terminados(destino, jogos)
    vistos, ja = set(e["vistos"]), set(e["ja"])
    for i in terminados:
        if i not in e["fins"] and i not in ja:
            if i in vistos:
                e["fins"][i] = t0
            else:
                ja.add(i)
    vistos |= set(jogos) - set(terminados)
    e.update(volta=n, ultima=t0, vistos=sorted(vistos), ja=sorted(ja), por_reenviar=sorted(por_reenviar))
    if mudaram:
        _guardar_estado(raiz, e)
        balde.por(ESTADO, fechar(raiz), "application/gzip")
    enviados = 0
    if por_reenviar:
        tentar = sorted(k for k in por_reenviar if (raiz / k).exists())
        falhados = r2.enviar(balde, raiz, tentar)
        enviados = len(tentar) - len(falhados)
        por_reenviar = set(falhados)

    devidas: list[int] = []
    if rondas and (devidas := leituras.fichas_devidas(e["fins"], e["tentativas"],
                                                       _concluidos(destino, e["fins"]), t0)):
        antes_f = r2.retrato(raiz, PREFIXO)
        cf = correr(["fichas", "--tenant", "aplisboa", "--destino", str(destino),
                     "--ids", ",".join(str(i) for i in devidas), "--intervalo", str(intervalo)])
        for i in devidas:
            e["tentativas"][i] = e["tentativas"].get(i, 0) + 1
        medida["fichas_depois_dos_jogos"] = {"ids": devidas, "codigo": cf,
                                             "com_boletim": sorted(_concluidos(destino, devidas))}
        e["por_reenviar"] = sorted(por_reenviar)
        _guardar_estado(raiz, e)
        enviados += _enviar_o_que_mudou(balde, raiz, antes_f)
    e["por_reenviar"] = sorted(por_reenviar)
    _guardar_estado(raiz, e)
    if guardar_brutas:
        medida["brutas"] = brutas.enviar(balde, raiz)
    por_fazer = rondas and leituras.fichas_por_fazer(e["fins"], e["tentativas"], _concluidos(destino, e["fins"]))
    return {**medida, "codigo": codigo, "volta": n, **linhas, "mudaram": len(mudaram), "enviados": enviados,
            "terminados": terminados, "por_enviar": sorted(por_reenviar)[:20],
            "fichas_por_fazer": bool(por_fazer), "segundos": round(agora() - t0, 1)}
