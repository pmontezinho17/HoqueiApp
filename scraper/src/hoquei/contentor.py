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
import threading
import time
import traceback
from collections import Counter
from datetime import date, datetime, timedelta, timezone

import httpx

from . import cli, intervalos, r2

#: a chave do arquivo no balde de testes — fora do `v1/`, que é o que a Function serve
ESTADO = "estado/v1.tar.gz"
PREFIXO = "v1/aplisboa/2026-27"


def abrir(arquivo: bytes, raiz: pathlib.Path) -> None:
    """Abre o arquivo do estado em `raiz`, recusando o que sair dela."""
    with tarfile.open(fileobj=io.BytesIO(arquivo), mode="r:gz") as t:
        t.extractall(raiz, filter="data")


def fechar(raiz: pathlib.Path) -> bytes:
    """O arquivo com o `v1` e os `emblemas`, como o botão do site de testes o faz, e as `medicoes`,
    que são nossas e não vão para o balde público (ver `hoquei.intervalos`)."""
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        for nome in ("v1", "emblemas", "medicoes"):
            if (raiz / nome).exists():
                t.add(raiz / nome, arcname=nome)
    return b.getvalue()


def ronda(balde: r2.Balde, raiz: pathlib.Path, publicar=None, prejogo=None, *,
          noite: bool = False, agora=None) -> dict:
    """A ronda inteira. `publicar` e `prejogo` são o `cli.main`, trocáveis nos testes.

    `noite` é a ronda das 23:30 do modo automático: a mesma que o fecho de produção faz, com o
    `--rever-boletins` e o `--rever-merito`, e a única do dia que lê os 57 calendários sem haver
    um jogo que acabou de acabar. É dela que sai o `plano` de amanhã (ver `plano_da_agenda`).
    """
    arquivo = balde.obter(ESTADO)
    if arquivo is None:
        # **Nunca começar do vazio**: uma ronda normal por cima de nada lia a época inteira,
        # ~560 pedidos, e o arquivo a guardar seria o de uma árvore incompleta.
        return {"codigo": 3, "erro": f"o balde não tem {ESTADO} — corre primeiro o botão do site de testes"}
    abrir(arquivo, raiz)
    medida = ronda_na_arvore(balde, raiz, publicar, prejogo, noite=noite)
    if medida["codigo"] in (0, 1):
        medida["plano"] = plano_da_agenda(raiz / PREFIXO, (agora or cli._agora)())
    return medida


def ronda_na_arvore(balde: r2.Balde, raiz: pathlib.Path, publicar=None, prejogo=None, *,
                    noite: bool = False) -> dict:
    """A ronda sobre a árvore que já está aberta em `raiz` — a da `ronda`, ou a do ciclo ao vivo,
    que a abriu no arranque e a foi mudando volta a volta."""
    publicar = publicar or cli.main
    prejogo = prejogo or cli.main
    t0 = time.monotonic()
    destino = raiz / PREFIXO
    antes = r2.retrato(raiz, PREFIXO)

    codigo = publicar(["publicar", "--tenant", "aplisboa", "--destino", str(destino),
                       "--rondas", str(raiz / "rondas.jsonl"),
                       *(["--rever-boletins", "--rever-merito"] if noite else [])])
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


#: onde o ciclo ao vivo escreve a hora a que cada jogo entra e sai do intervalo, dentro do arquivo
REGISTO_INTERVALOS = "medicoes/intervalos.jsonl"


def medir_intervalos(balde, raiz: pathlib.Path) -> dict:
    """O resumo por escalão do que o ciclo ao vivo registou (ver `hoquei.intervalos`). Só lê o
    arquivo do balde: **0 pedidos à APL**, e não escreve nada."""
    arquivo = balde.obter(ESTADO)
    if arquivo is None:
        return {"codigo": 3, "erro": f"o balde não tem {ESTADO}"}
    abrir(arquivo, raiz)
    linhas = intervalos.ler(raiz / REGISTO_INTERVALOS)
    return {"codigo": 0, "linhas": len(linhas), "por_escalao": intervalos.por_escalao(linhas)}


def semear(balde, raiz: pathlib.Path, *, por_cima: bool = False) -> dict:
    """**A semente do arquivo de produção**, na troca de 13/12/2026 (`docs/02`, "A fase 2 em
    produção"): o `estado/v1.tar.gz` feito da árvore commitada, que é a que está no ar. **0 pedidos
    à APL.** Recusa pôr-se por cima de um arquivo que já exista: depois da troca, o do balde é o
    mais novo, e o do git ficou para trás — a menos que se peça (`por_cima`), para voltar a trocar
    depois de um regresso às Actions."""
    if not (raiz / "v1").is_dir():
        return {"codigo": 2, "erro": f"não há {raiz / 'v1'} — nada a semear"}
    if not por_cima and balde.obter(ESTADO) is not None:
        return {"codigo": 3, "erro": f"o balde já tem {ESTADO}, e é mais novo do que o git — nada feito"}
    novo = fechar(raiz)
    balde.por(ESTADO, novo, "application/gzip")
    return {"codigo": 0, "arquivo_mib": round(len(novo) / 2**20, 2)}


def trazer(balde, raiz: pathlib.Path) -> dict:
    """**O caminho de volta**: o arquivo do balde aberto sobre a árvore do git, para as Actions
    voltarem a partir do estado mais novo. O workflow comita-o. **0 pedidos à APL.**"""
    arquivo = balde.obter(ESTADO)
    if arquivo is None:
        return {"codigo": 3, "erro": f"o balde não tem {ESTADO} — nada a trazer"}
    abrir(arquivo, raiz)
    return {"codigo": 0, "arquivo_mib": round(len(arquivo) / 2**20, 2)}


#: quanto à frente olha o plano que a ronda deixa ao Worker: o resto de hoje e amanhã inteiro
PLANO_HORAS = 36


def plano_da_agenda(destino: pathlib.Path, agora) -> list[dict]:
    """**Os jogos que o despertador do Worker vai seguir**, tirados da agenda que a ronda escreveu.

    É o desenho do dono a 06/12/2026: *"uma ronda noturna para identificar as provas, e depois
    para cada prova, as chamadas de 30 em 30 segundos"*. Até aí a lista era escolhida à mão para
    o piloto. Vão os jogos com hora marcada entre agora e daqui a `PLANO_HORAS`, sem os que a
    ficha já dá por terminados. Zero pedidos: é a agenda em disco.

    O custo de confiar na agenda da noite, medido de 01/10 a 06/12/2026: dos 692 jogos jogados,
    691 estavam na agenda da manhã com o dia e a hora certos; um mudou de dia sem a agenda o
    mostrar, e esse ficaria sem directo e com o resultado na ronda da noite seguinte.
    """
    try:
        agenda = json.loads((destino / "agenda.json").read_text())["jogos"]
    except (OSError, json.JSONDecodeError, KeyError):
        return []
    fim = agora + timedelta(hours=PLANO_HORAS)
    plano = []
    for j in agenda:
        if not j.get("id") or not j.get("hora") or not j.get("data"):
            continue
        try:
            inicio = datetime.combine(date.fromisoformat(j["data"]),
                                      datetime.strptime(j["hora"][:5], "%H:%M").time(),
                                      tzinfo=cli.LISBOA)
        except ValueError:
            continue
        # um jogo que começou há pouco ainda conta: o despertador segue-o até 3 h depois
        if not (agora - timedelta(hours=3) <= inicio <= fim):
            continue
        if j["id"] in _terminados(destino, [j["id"]]):
            continue
        plano.append({"id": j["id"], "inicio": inicio.astimezone(timezone.utc).isoformat()})
    return sorted(plano, key=lambda x: (x["inicio"], x["id"]))


#: o compasso do ciclo ao vivo de produção (`scripts/aovivo.sh`), para o site de testes ver o mesmo
VOLTA_S = 30
#: a espera entre pedidos no piloto: meio pedido por segundo, ao lado do de produção (05/12/2026).
#: Em produção é 1, o compasso do `aovivo.sh`, e vem do Worker (`--intervalo`) — ver `docs/02`,
#: "A fase 2 em produção".
INTERVALO_PILOTO = 2.0
#: um contentor não fica à espera de um jogo que só começa daqui a mais do que isto; sai, e o
#: despertador do Worker volta a lançá-lo — esperar sem contentor não custa nada
ESPERA_MAX_MIN = 35
#: quanto depois do fim de um jogo se faz a ronda que lhe traz o boletim (modo automático)
DEPOIS_DO_JOGO_S = 40 * 60
#: o intervalo mínimo entre duas rondas depois dos jogos: o mesmo da grelha de produção ao
#: fim-de-semana, e por isso um sábado cheio não pede mais do que pedia
ENTRE_RONDAS_S = 2 * 3600
#: o tecto de uma corrida; a seguinte começa no despertador
HORAS_MAX = 5.0
#: **Uma volta que falha não acaba com a corrida** (16/12/2026). No `aovivo.sh` das Actions cada
#: volta era um processo, e uma que falhasse só atrasava a seguinte; no contentor são todas o
#: mesmo processo, e até esta data uma excepção numa volta — um pedido à APL que falhou três
#: vezes, uma escrita no R2 — matava o ciclo inteiro. Medido a 16/12: duas paragens de ~10 min,
#: com 3 e 2 jogos a decorrer, até o despertador relançar. Só depois de tantas seguidas (5 min)
#: se desiste, porque aí o erro não é passageiro e relançar daqui a 10 min é mais honesto.
FALHAS_SEGUIDAS_MAX = 10
#: onde fica cada falha de uma volta, com o sítio do código e o rasto, dentro do arquivo (vai
#: com as `medicoes`, que não são públicas). A 16/12/2026 o erro das 21:06 ficou só no registo
#: `ultimo` do Worker e a corrida seguinte apagou-o; o desta noite não ficou em sítio nenhum.
REGISTO_ERROS = "medicoes/erros.jsonl"


#: a pasta do pacote `hoquei`, para o sítio de uma falha apontar para o nosso código
_PACOTE = pathlib.Path(__file__).resolve().parent


def _a_falha(e: BaseException, **contexto) -> dict:
    """A falha como se lê depois: o quê, onde no nosso código, quando, e o rasto."""
    quadros = traceback.extract_tb(e.__traceback__)
    # "nosso" é o que está dentro do pacote, e não um caminho com "hoquei" lá dentro: a 17/12/2026
    # isso passou no portátil (a pasta chama-se `hoqueiAPP`) e falhou no CI (`HoqueiApp`)
    nossos = [q for q in quadros if pathlib.Path(q.filename).resolve().is_relative_to(_PACOTE)] or quadros
    onde = f"{pathlib.Path(nossos[-1].filename).name}:{nossos[-1].lineno} em {nossos[-1].name}" if nossos else "?"
    return {"t": datetime.now(timezone.utc).isoformat(timespec="seconds"), **contexto,
            "erro": f"{type(e).__name__}: {e}"[:500], "onde": onde,
            "rasto": "".join(traceback.format_exception(e))[-2000:]}


def _registar_falha(raiz: pathlib.Path, falha: dict) -> None:
    """Acrescenta a falha ao registo e escreve o rasto no stderr, que o Worker guarda. Nunca
    levanta: um registo que falha não pode ser ele a parar o ciclo."""
    print(falha["rasto"], file=sys.stderr)
    try:
        caminho = raiz / REGISTO_ERROS
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with caminho.open("a", encoding="utf-8") as f:
            f.write(json.dumps(falha, ensure_ascii=False) + "\n")
    except OSError:
        pass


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
           horas_max: float = HORAS_MAX, rondas: bool = False, fazer_ronda=None,
           intervalo: float = INTERVALO_PILOTO, todos: bool = False, numeros=None) -> dict:
    """**O ciclo ao vivo do site de testes, só dos jogos escolhidos** — o piloto de 05/12/2026.

    O mesmo que o `scripts/aovivo.sh` de produção faz, sem git nem publicação do Pages: de 30 em
    30 s, o `cli aovivo` com `--so-jogos` e `--intervalo 2`, e o que mudou vai para o balde, que
    o site de testes serve logo. **Custo à APL: ~95 a 135 pedidos por jogo seguido.** Medido no
    piloto de 05 e 06/12/2026: 138 a 175, dos quais ~47 antes do apito; com o pré-jogo de 5 em 5
    minutos (`cli._vale_a_ficha`, 06/12) esses passam a 1 a 5.

    **Em produção (`todos`, `intervalo` 1)** segue todos os jogos do dia, como o `aovivo.sh`: um
    jogo remarcado para hoje depois da ronda da noite não está no plano, e com `--so-jogos` ficava
    por seguir. A lista `jogos` continua a dizer quando a corrida acaba.

    O arquivo guarda-se em cada volta que mudou alguma coisa e antes dos ficheiros, pela mesma
    razão da `ronda`: se o botão do site de testes correr a meio, parte do mais recente.

    **`rondas`: a ronda depois dos jogos, no modo automático** (06/12/2026). O boletim do jogo,
    de onde sai o Mérito e os árbitros, só chega uns minutos depois do apito, e a última ficha do
    ciclo ao vivo vem quase sempre sem ele. Em produção é a grelha de 2 em 2 h que o vai buscar;
    aqui faz-se uma ronda `DEPOIS_DO_JOGO_S` depois de um jogo acabar, dentro do mesmo contentor
    — ele é o único, e uma ronda à parte teria de esperar que o ao vivo acabasse, o que num
    sábado cheio é à noite. Entre duas destas rondas passam pelo menos `ENTRE_RONDAS_S`, e por
    isso um dia com um jogo faz uma, e um sábado cheio não faz mais do que a grelha fazia.
    **Custo: ~59 pedidos por ronda.** Enquanto ela corre o ao vivo pára ~1 min, e é o preço de
    não haver dois raspadores ao mesmo tempo contra a fonte. A corrida não sai com uma destas
    rondas por fazer.
    """
    correr = correr or cli.main
    fazer_ronda = fazer_ronda or ronda_na_arvore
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
    # os que já vinham terminados de uma corrida anterior: essa tratou deles
    ja = set(_terminados(destino, jogos))
    fins: dict[int, float] = {}
    cobertos: set[int] = set()
    ultima_ronda: float | None = None
    feitas = 0
    falhas, seguidas, ultima_falha, codigo_final = 0, 0, None, 0

    def ronda_por_fazer() -> bool:
        return rondas and any(i not in cobertos for i in fins)

    def volta_do_ciclo(volta: int):
        """Uma volta: o `cli aovivo`, o que mudou para o balde, e a ronda depois dos jogos."""
        nonlocal enviados, ultima_ronda, feitas, cobertos
        antes = r2.retrato(raiz, PREFIXO)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            codigo = correr(["aovivo", "--tenant", "aplisboa", "--destino", str(destino),
                             "--ronda", str(volta), *([] if todos else ["--so-jogos", so]),
                             "--intervalo", str(intervalo),
                             "--registo-intervalos", str(raiz / REGISTO_INTERVALOS)])
        linhas = _linhas_do_aovivo(buf.getvalue())
        depois = r2.retrato(raiz, PREFIXO)
        mudaram = r2.a_enviar(depois, antes)
        if mudaram:
            balde.por(ESTADO, fechar(raiz), "application/gzip")
            falhados = r2.enviar(balde, raiz, mudaram)
            enviados += len(mudaram) - len(falhados)
        terminados = _terminados(destino, jogos)
        for i in terminados:
            if i not in ja and i not in fins:
                fins[i] = relogio()
        if ronda_por_fazer():
            por_cobrir = [t for i, t in fins.items() if i not in cobertos]
            # espera pelo último jogo do bloco, para dois jogos à mesma hora custarem uma ronda e
            # não duas — mas não mais do que `ENTRE_RONDAS_S` depois do primeiro, senão num
            # sábado em que os jogos acabam uns atrás dos outros ela nunca chegava
            devida = min(max(por_cobrir) + DEPOIS_DO_JOGO_S, min(por_cobrir) + ENTRE_RONDAS_S)
            if ultima_ronda is not None:
                devida = max(devida, ultima_ronda + ENTRE_RONDAS_S)
            if relogio() >= devida:
                r0 = relogio()
                r = fazer_ronda(balde, raiz)
                ultima_ronda, feitas = r0, feitas + 1
                # cobre os que acabaram há tempo bastante para o boletim já lá estar
                cobertos |= {i for i, t in fins.items() if t + DEPOIS_DO_JOGO_S <= r0}
                avisar({"volta": volta, "ronda_depois_dos_jogos": r.get("codigo"),
                        "mudaram": r.get("mudaram")})
        return codigo, linhas, terminados, mudaram

    while relogio() - t0 < horas_max * 3600:
        volta += 1
        v0 = relogio()
        try:
            codigo, linhas, terminados, mudaram = volta_do_ciclo(volta)
        except Exception as e:                  # ver FALHAS_SEGUIDAS_MAX
            falha = _a_falha(e, volta=volta)
            _registar_falha(raiz, falha)
            falhas, seguidas, ultima_falha = falhas + 1, seguidas + 1, falha
            avisar({"volta": volta, "erro": falha["erro"], "onde": falha["onde"], "falhas_seguidas": seguidas})
            if seguidas >= FALHAS_SEGUIDAS_MAX:
                fim, codigo_final = f"{seguidas} voltas seguidas a falhar", 1
                break
            dormir(max(0.0, VOLTA_S - (relogio() - v0)))
            continue
        seguidas = 0
        avisar({"volta": volta, "codigo": codigo, **linhas, "mudaram": len(mudaram),
                "terminados": terminados})
        if ronda_por_fazer():
            # nada de sair com o boletim por ir buscar; as voltas seguintes não pedem nada
            # à fonte por jogos terminados, e por isso esperar custa só tempo de contentor
            dormir(max(0.0, VOLTA_S - (relogio() - v0)))
            continue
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
    medida = {"codigo": codigo_final, "voltas": volta, "enviados": enviados, "fim": fim,
              "terminados": _terminados(destino, jogos), "rondas_depois_dos_jogos": feitas,
              "segundos": round(relogio() - t0, 1), "falhas": falhas}
    if ultima_falha:
        # o Worker copia `erro` e `onde` para o histórico (`resumoDaCorrida`), e o rasto está no
        # `medicoes/erros.jsonl` do arquivo
        medida.update(erro=ultima_falha["erro"], onde=ultima_falha["onde"], erro_na_volta=ultima_falha["volta"])
    # **O aviso final leva a medida inteira, com os pedidos** (18/12/2026). É por ele que o Worker
    # sabe que a corrida acabou, mesmo que o objecto tenha reiniciado e ninguém tenha recebido o
    # fim do `exec` — e na noite de 17/12 isso foi a regra, e não a excepção: 4 das 5 corridas do
    # ao vivo ficaram no histórico sem pedidos nem tipos, porque esses números só iam na última
    # linha do `stdout`. `numeros` é o `main()` a contar as `Fonte`.
    if numeros:
        medida.update(numeros())
    avisar(medida)
    return medida


#: quando o ciclo trabalhou pela última vez — um pedido à fonte ou uma volta avisada. O pulso
#: leva a idade disto ao Worker, que assim distingue um processo encravado de um passo longo:
#: a ronda depois dos jogos pede de segundo a segundo, um processo encravado não pede nada.
_ATIVIDADE = {"em": time.monotonic()}


def _mexeu() -> None:
    _ATIVIDADE["em"] = time.monotonic()


def _avisar_o_worker(estado: dict) -> None:
    """O progresso de cada volta, para o `/estado` do Worker. Uma corrida de horas não pode
    depender de o Worker ficar à espera da saída do `exec` até ao fim."""
    _mexeu()
    base, chave = os.environ.get("WORKER"), os.environ.get("CHAVE")
    if not (base and chave):
        return
    try:
        httpx.post(f"{base}/progresso", json=estado, timeout=10,
                   headers={"Authorization": f"Bearer {chave}"})
    except httpx.HTTPError:
        pass                                    # o progresso é um aviso; a volta seguinte repete


#: de quanto em quanto tempo o contentor dá sinal de vida ao Worker, enquanto o ciclo ao vivo corre
PULSO_S = 30


def _pulso_ao_worker() -> None:
    base, chave = os.environ.get("WORKER"), os.environ.get("CHAVE")
    if not (base and chave):
        return
    try:
        httpx.post(f"{base}/pulso", timeout=10, headers={"Authorization": f"Bearer {chave}"},
                   json={"parado_s": round(time.monotonic() - _ATIVIDADE["em"])})
    except httpx.HTTPError:
        pass                                    # o seguinte vem daqui a 30 s


def _pulsar(parar: threading.Event, *, enviar=_pulso_ao_worker, cada: float = PULSO_S) -> None:
    """**Um sinal de vida ao Worker de 30 em 30 s, num fio à parte** (19/12/2026).

    O objecto do Worker é despejado ao fim de 70 a 140 s sem pedidos, e o contentor pára com ele.
    Os avisos de cada volta bastavam enquanto as voltas eram curtas; a ronda depois dos jogos leva
    2 a 3 min dentro do ciclo e não avisa ninguém. Medido a 19/12: as 6 corridas do ao vivo de sábado,
    19/12, morreram todas no minuto em que essa ronda arrancava — ver `pulso` no
    `worker/raspador/src/index.js`. Num fio à parte, o pulso chega a meio de qualquer passo longo.
    Não é um pedido à APL: vai ao nosso Worker, e não passa pela `Fonte`.
    """
    while not parar.wait(cada):
        enviar()


def _numeros(contagem: dict) -> dict:
    """Os pedidos à fonte e a memória da tarefa até agora: na linha de medida, e no aviso final do
    ao vivo (ver `aovivo`)."""
    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # somados: no ciclo ao vivo há uma `Fonte` por volta
    return {"pedidos": contagem["pedidos"], "por_tipo": dict(contagem["por_tipo"]),
            "memoria_pico_mib": round(pico / 2**20 if sys.platform == "darwin" else pico / 2**10, 1)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="hoquei.contentor", description=__doc__.splitlines()[0])
    p.add_argument("tarefa", choices=["ronda", "aovivo", "semear", "trazer", "intervalos"])
    p.add_argument("--raiz", default="/tmp/static")
    p.add_argument("--jogos", default="", help="no `aovivo`: os ids a seguir, separados por vírgulas")
    p.add_argument("--noite", action="store_true",
                   help="na `ronda`: a da noite do modo automático, com os boletins e o Mérito a rever")
    p.add_argument("--rondas", action="store_true",
                   help="no `aovivo`: fazer a ronda depois dos jogos (modo automático)")
    p.add_argument("--intervalo", type=float, default=INTERVALO_PILOTO,
                   help="no `aovivo`: segundos entre pedidos à fonte (DEV 2, produção 1)")
    p.add_argument("--por-cima", action="store_true",
                   help="no `semear`: pôr o arquivo do git por cima do que o balde tem")
    p.add_argument("--todos", action="store_true",
                   help="no `aovivo`: seguir todos os jogos do dia, e não só os da lista (produção)")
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
    obter = cli.Fonte._obter

    def obter_e_mexer(self, *args, **kwargs):
        try:
            return obter(self, *args, **kwargs)
        finally:
            _mexeu()
    cli.Fonte._obter = obter_e_mexer  # type: ignore[method-assign]
    _mexeu()
    parar = threading.Event()
    if a.tarefa == "aovivo":
        threading.Thread(target=_pulsar, args=(parar,), kwargs={"enviar": _pulso_ao_worker},
                         daemon=True, name="pulso").start()
    try:
        if a.tarefa == "semear":
            medida = semear(r2._balde_do_ambiente(), raiz, por_cima=a.por_cima)
        elif a.tarefa == "trazer":
            medida = trazer(r2._balde_do_ambiente(), raiz)
        elif a.tarefa == "intervalos":
            medida = medir_intervalos(r2._balde_do_ambiente(), raiz)
        elif a.tarefa == "ronda":
            medida = ronda(r2._balde_do_ambiente(), raiz, noite=a.noite)
        else:
            ids = [int(x) for x in a.jogos.split(",") if x.strip()]
            medida = (aovivo(r2._balde_do_ambiente(), raiz, ids, avisar=_avisar_o_worker,
                              rondas=a.rondas, intervalo=a.intervalo, todos=a.todos,
                              numeros=lambda: _numeros(contagem)) if ids
                      else {"codigo": 2, "erro": "sem jogos escolhidos"})
    except Exception as e:                      # rede, credenciais, R2: a linha de medida diz o quê
        falha = _a_falha(e, tarefa=a.tarefa)
        _registar_falha(raiz, falha)
        medida = {"codigo": 1, "erro": falha["erro"], "onde": falha["onde"]}
        if a.tarefa == "aovivo":
            # o aviso final também quando o ciclo rebenta: se o objecto tiver reiniciado, o fim
            # do `exec` não chega a ninguém, e sem isto a corrida ficava "a correr" (19/12/2026)
            _avisar_o_worker({**medida, "fim": "erro", **_numeros(contagem)})
    finally:
        parar.set()
        cli.Fonte.__exit__ = sair  # type: ignore[method-assign]
        cli.Fonte._obter = obter  # type: ignore[method-assign]
    medida.update(_numeros(contagem))
    medida["origem_ronda"] = os.environ.get("ORIGEM_RONDA")
    # a última linha é a medida, que o Worker lê (`medidaDoEnsaio`, em `worker/raspador`)
    print(json.dumps({a.tarefa: medida}, ensure_ascii=False))
    return medida["codigo"]


if __name__ == "__main__":
    raise SystemExit(main())
