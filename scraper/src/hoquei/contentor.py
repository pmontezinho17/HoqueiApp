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

from . import avarias, cli, intervalos, leituras, r2
from .agenda_da_fonte import comparar, confiavel
from .merito import vale_merito
from .modelos import ficha_de_outro_dia
from .parsers import agenda as pagina_da_agenda

#: a chave do arquivo no balde de testes — fora do `v1/`, que é o que a Function serve
ESTADO = "estado/v1.tar.gz"
PREFIXO = "v1/aplisboa/2026-27"


def abrir(arquivo: bytes, raiz: pathlib.Path) -> None:
    """Abre o arquivo do estado em `raiz`, recusando o que sair dela."""
    with tarfile.open(fileobj=io.BytesIO(arquivo), mode="r:gz") as t:
        t.extractall(raiz, filter="data")


def trazer_do_objecto(balde, raiz: pathlib.Path, ambiente=None) -> list[str]:
    """**O que as voltas do objecto escreveram, trazido do balde para a árvore antes de trabalhar**
    (20/12/2026, passo 2b.2 da Decisão 9 em `docs/02-arquitetura-e-stack.md`).

    No DEV, as voltas correm no objecto e escrevem só no balde: o arquivo (`estado/v1.tar.gz`) fica
    com as fichas de antes dos jogos. Uma tarefa que abrisse só o arquivo trabalhava sobre elas, e o
    `reconciliar` — que manda para o balde tudo o que lá estiver diferente — **punha os resultados
    para trás**. Por isso o objecto diz quais escreveu (`DO_OBJECTO`, relativas ao `PREFIXO`), e elas
    vêm do balde por cima do arquivo: para essas chaves, o balde é a verdade.

    Custo: zero pedidos à APL; um GET ao R2 por ficheiro, ~30 num dia cheio. Um GET que falhe faz
    falhar a tarefa, de propósito — trabalhar sem ele era voltar a escrever o que estava errado.
    Devolve as chaves trazidas; o objecto só as tira da lista quando o arquivo as leva.
    """
    lista = (ambiente if ambiente is not None else os.environ).get("DO_OBJECTO", "")
    levados = []
    for k in sorted({k for k in lista.split(",") if k}):
        destino = (raiz / PREFIXO / k).resolve()
        # só debaixo do prefixo: uma chave com `..` ou absoluta não sai da árvore
        if not destino.is_relative_to((raiz / PREFIXO).resolve()):
            continue
        corpo = balde.obter(f"{PREFIXO}/{k}")
        if corpo is None:
            continue
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(corpo)
        levados.append(k)
    return levados


#: os ficheiros que o objecto também escreve a cada volta: o fecho não os envia, devolve o que mudou neles
PARTILHADOS = ("agenda.json", "meta.json")


def _partilhado(chave: str) -> bool:
    """`chave` relativa ao `PREFIXO`."""
    return chave in PARTILHADOS or (chave.startswith("comp/") and chave.count("/") == 1)


def remendos(antes: dict[str, dict], depois: dict[str, dict]) -> dict:
    """**O que o fecho mudou nos ficheiros partilhados, campo a campo.** Função pura.

    `antes` e `depois`: chave → conteúdo lido, só dos partilhados. Num calendário, os campos de topo
    que mudaram menos os `jogos`, que são do objecto; na agenda, os campos de cada jogo que mudaram
    (o Mérito, o boletim); no `meta.json`, só as `tabelas_incompletas`. Um campo que desaparece não
    se remenda: nenhum passo do fecho apaga campos.
    """
    fora: dict = {}
    for k, d in depois.items():
        a = antes.get(k) or {}
        if k == "agenda.json":
            velhos = {j.get("id"): j for j in a.get("jogos") or []}
            por_jogo = {}
            for j in d.get("jogos") or []:
                v = velhos.get(j.get("id")) or {}
                mud = {c: x for c, x in j.items() if v.get(c) != x}
                if mud and j.get("id") is not None:
                    por_jogo[str(j["id"])] = mud
            if por_jogo:
                fora[k] = {"jogos": por_jogo}
        elif k == "meta.json":
            if d.get("tabelas_incompletas") != a.get("tabelas_incompletas"):
                fora[k] = {"tabelas_incompletas": d.get("tabelas_incompletas")}
        else:
            mud = {c: x for c, x in d.items() if c != "jogos" and a.get(c) != x}
            if mud:
                fora[k] = mud
    return fora


def fecho(balde, raiz: pathlib.Path, provas: list[int], fichas: list[int], *, acabados=(),
          intervalo: float = 2.0, correr=None) -> dict:
    """**O fecho dos jogos que acabaram, chamado pelo objecto** (20/12/2026, passo 2b.3 da Decisão 9).

    Com as voltas no objecto, o contentor arranca só quando um jogo acaba: o fecho das provas desses
    jogos (`cli fechar` — a tabela da fonte depois do último jogo da prova hoje, a nossa e os
    marcadores) e as fichas à espera do boletim (`cli fichas`, de 10 em 10 min, quatro vezes no
    máximo, como no ciclo longo). Decisão do dono a 20/12: os marcadores só no fim do jogo, e não a
    cada golo como no ciclo longo — ficam na ficha, que continua ao vivo.

    **Dois escritores, e nenhum apaga o outro.** Enquanto isto corre, o objecto continua a fazer
    voltas aos jogos que ainda decorrem, e escreve o calendário da prova, a agenda e o `meta.json`.
    Por isso estes três não se enviam daqui: devolvem-se os campos que mudaram (`remendos`), e é o
    objecto que os aplica por cima do que está no balde, entre duas voltas. O resto — os marcadores, o
    Mérito, as fichas dos jogos acabados — é só deste passo, e vai directo ao balde. **O arquivo não
    se guarda**: as voltas escrevem durante o fecho, e só a ronda, que corre sozinha, o pode guardar
    sem ficar para trás. Por isso as chaves enviadas voltam ao objecto, para a lista dele.

    Custo para a APL: no máximo uma tabela por prova (depois do último jogo dela hoje, onde a fonte
    publica) e uma ficha por jogo acabado de cada vez — o que o ciclo longo já pedia.
    """
    correr = correr or cli.main
    t0 = time.monotonic()
    arquivo = balde.obter(ESTADO)
    if arquivo is None:
        return {"codigo": 3, "erro": f"o balde não tem {ESTADO}", "onde": "fecho: arranque"}
    abrir(arquivo, raiz)
    trazer_do_objecto(balde, raiz)
    destino = raiz / PREFIXO

    def partilhados() -> dict[str, dict]:
        lidos = {}
        for k in [*PARTILHADOS, *(f"comp/{c.name}" for c in sorted((destino / "comp").glob("*.json")))]:
            try:
                lidos[k] = json.loads((destino / k).read_text())
            except (OSError, json.JSONDecodeError):
                continue
        return lidos

    antes_dos = partilhados()
    antes = r2.retrato(raiz, PREFIXO)
    codigo = 0
    if provas:
        codigo = correr(["fechar", "--tenant", "aplisboa", "--destino", str(destino),
                         "--provas", ",".join(str(p) for p in provas), "--intervalo", str(intervalo)])
    if fichas and codigo == 0:
        codigo = correr(["fichas", "--tenant", "aplisboa", "--destino", str(destino),
                         "--ids", ",".join(str(i) for i in fichas), "--intervalo", str(intervalo)])
    # as tabelas incompletas mudam quando muda uma tabela, e é aqui que elas mudam (ver `cli`)
    meta_f = destino / "meta.json"
    if meta_f.exists():
        from . import tabelas_incompletas
        meta = json.loads(meta_f.read_text())
        meta["tabelas_incompletas"] = tabelas_incompletas.no_disco(destino)
        meta_f.write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    mudaram = [k[len(PREFIXO) + 1:] for k in r2.a_enviar(r2.retrato(raiz, PREFIXO), antes)]
    proprios = [k for k in mudaram if not _partilhado(k)]
    falhados = r2.enviar(balde, raiz, [f"{PREFIXO}/{k}" for k in proprios])
    falhados_rel = sorted(k[len(PREFIXO) + 1:] for k in falhados)
    return {
        "codigo": codigo if codigo else (1 if falhados else 0),
        **({"erro": f"o cli saiu com {codigo}", "onde": "contentor: fecho"} if codigo else {}),
        "provas": provas, "fichas": fichas,
        "enviados": sorted(set(proprios) - set(falhados_rel)), "por_enviar": falhados_rel,
        "remendos": remendos(antes_dos, partilhados()),
        # os que já têm o boletim (e o Mérito, onde há) não se pedem mais: os acabados agora também,
        # que às vezes já o trazem na última ficha da volta
        "concluidos": sorted(_concluidos(destino, {*fichas, *acabados})),
        "segundos": round(time.monotonic() - t0, 1),
    }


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
          noite: bool = False, agora=None, ler_agenda=None) -> dict:
    """A ronda inteira. `publicar` e `prejogo` são o `cli.main`, trocáveis nos testes.

    `noite` é a ronda das 23:30 do modo automático: a mesma que o fecho de produção faz, com o
    `--rever-boletins` e o `--rever-merito`. É dela que sai o `plano` de amanhã (ver
    `plano_da_agenda`).

    **Desde 17/12/2026 a noite lê a agenda da fonte, e não os 65 calendários** (A4 em
    `docs/03-backlog.md`): 1 pedido diz que provas mudaram nos próximos sete dias, e só essas se
    lêem. À segunda-feira, ou com a agenda estranha, lêem-se todos — ver `leituras.da_noite`. Os
    pedidos da ronda da noite de 15 e 17/12 foram 79 e 77; num dia em que a agenda bate com a nossa
    passam a 1, mais as fichas e as tabelas que a noite tenha de rever.
    """
    arquivo = balde.obter(ESTADO)
    if arquivo is None:
        # **Nunca começar do vazio**: uma ronda normal por cima de nada lia a época inteira,
        # ~560 pedidos, e o arquivo a guardar seria o de uma árvore incompleta.
        return {"codigo": 3, "erro": f"o balde não tem {ESTADO} — corre primeiro o botão do site de testes"}
    abrir(arquivo, raiz)
    levados = trazer_do_objecto(balde, raiz)
    agora = (agora or cli._agora)()
    extra, leitura = [], None
    if noite:
        lida = ler_agenda_da_fonte(raiz, "noite", agora, ler=ler_agenda)
        leitura = leituras.da_noite(lida["comparacao"], lida["confiavel"], agora.date(), lida["ids_por_nome"])
        extra = leitura.argumentos()
        _registar_agenda(raiz, lida, leitura)
    medida = ronda_na_arvore(balde, raiz, publicar, prejogo, noite=noite, extra=extra)
    if leitura is not None:
        medida["leitura"] = leitura.porque
        medida["calendarios"] = "todos" if leitura.calendarios is None else len(leitura.calendarios)
    if medida["codigo"] in (0, 1):
        medida["plano"] = plano_da_agenda(raiz / PREFIXO, agora)
        medida["reconciliado"] = reconciliar(balde, raiz)
    if levados:
        # `no_arquivo`: o arquivo guardado já os tem, e o objecto pode tirá-los da lista dele
        medida["do_objecto"] = {"levados": levados, "no_arquivo": medida["codigo"] in (0, 1)}
    return medida


def reconciliar(balde, raiz: pathlib.Path) -> dict:
    """**O R2 igual ao arquivo: o que falta ou difere lá, envia-se** (19/12/2026).

    Cada escritor envia só o que ele próprio mudou, contra o retrato do início da volta. Um ficheiro
    cujo envio falhasse — ou que ficasse por enviar porque o contentor morreu entre o arquivo e os
    ficheiros — já estava no arquivo, e por isso nenhuma volta seguinte o voltava a ver como
    mudado: um `comp/<id>.json` com a tabela velha, ou um jogo "a decorrer" para sempre no site,
    até à próxima jornada daquela prova. Foi o ponto 4 da revisão independente de 19/12.

    Corre no arranque de cada corrida do ao vivo e no fim de cada ronda. **0 pedidos à APL**: ~3
    pedidos de listagem ao R2 (2 732 ficheiros, 1 000 por página) e o md5 do disco (0,35 s medido no
    portátil). O ETag de um objecto enviado de uma vez é o md5 do conteúdo, e é assim que enviamos.
    Nunca apaga: um ficheiro que só exista no R2 fica, como em `ronda_na_arvore`.
    """
    try:
        no_r2 = balde.etiquetas(PREFIXO + "/")
    except Exception as e:                      # a reconciliação é uma rede; nunca pára a tarefa
        return {"erro": f"não se listou o balde: {e}"[:300]}
    falta = r2.a_enviar(r2.retrato(raiz, PREFIXO), no_r2)
    falhados = r2.enviar(balde, raiz, falta) if falta else []
    return {"reenviados": len(falta) - len(falhados), "falhados": len(falhados),
            **({"exemplos": falta[:5]} if falta else {})}


def ronda_na_arvore(balde: r2.Balde, raiz: pathlib.Path, publicar=None, prejogo=None, *,
                    noite: bool = False, extra: list[str] | tuple = ()) -> dict:
    """A ronda sobre a árvore que já está aberta em `raiz` — a da `ronda`, ou a do ciclo ao vivo,
    que a abriu no arranque e a foi mudando volta a volta. `extra`: as opções do `publicar` que
    dizem o que se lê (ver `leituras.Leitura.argumentos`)."""
    publicar = publicar or cli.main
    prejogo = prejogo or cli.main
    t0 = time.monotonic()
    destino = raiz / PREFIXO
    antes = r2.retrato(raiz, PREFIXO)

    codigo = publicar(["publicar", "--tenant", "aplisboa", "--destino", str(destino),
                       "--rondas", str(raiz / "rondas.jsonl"),
                       *(["--rever-boletins", "--rever-merito"] if noite else []), *extra])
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


#: onde fica cada leitura da agenda da fonte e o que se decidiu com ela, dentro do arquivo (com as
#: `medicoes`, que não são públicas): é por aqui que se vê, depois, se ela falhou alguma coisa
REGISTO_AGENDA = "medicoes/agenda_da_fonte.jsonl"
#: duas corridas do mesmo bloco não pedem a agenda duas vezes: um contentor relançado pelo
#: despertador dez minutos depois não tem nada de novo a perguntar
AGENDA_ENTRE_S = 60 * 60


def _ler_da_fonte(id_temp: int | None, intervalo: float = 1.0) -> str:
    with cli.Fonte("aplisboa", intervalo=intervalo) as fonte:
        return fonte.seccao("agenda", **({"id_temp": id_temp} if id_temp else {})).html


def ler_agenda_da_fonte(raiz: pathlib.Path, momento: str, agora, *, ler=None) -> dict:
    """**1 pedido** à agenda da fonte, comparado com a nossa. Nunca levanta: uma agenda que não se
    lê devolve `comparacao` a `None`, e quem decide (`leituras`) lê os calendários todos à noite,
    ou fica com a agenda da noite durante o dia. `ler(id_temp) -> html` troca-se nos testes."""
    destino = raiz / PREFIXO
    try:
        nossos = json.loads((destino / "agenda.json").read_text())["jogos"]
    except (OSError, json.JSONDecodeError, KeyError):
        nossos = []
    try:
        provas = json.loads((destino / "competitions.json").read_text())["competicoes"]
        ids_por_nome = {c["nome"]: c["id"] for c in provas}
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        ids_por_nome = {}
    # as provas da nossa agenda também valem, se a lista em disco falhar
    for j in nossos:
        if j.get("prova") and j.get("comp"):
            ids_por_nome.setdefault(j["prova"], j["comp"])
    hoje = agora.date()
    fora = {"t": datetime.now(timezone.utc).isoformat(timespec="seconds"), "momento": momento,
            "comparacao": None, "confiavel": False, "ids_por_nome": ids_por_nome}
    try:
        html = (ler or _ler_da_fonte)(cli._temporada_em_disco(destino))
        lidos, ignoradas = pagina_da_agenda.agenda(html)
        comparacao = comparar(lidos, nossos, hoje)
        ate = comparacao["janela"][1] if lidos else (hoje + timedelta(days=6)).isoformat()
        esperados = sum(1 for j in nossos if hoje.isoformat() <= (j.get("data") or "") <= ate)
        fora.update(comparacao=comparacao, lidos=len(lidos), ignoradas=ignoradas,
                    confiavel=confiavel(pagina_da_agenda.vazia(html), lidos, ignoradas, esperados))
    except Exception as e:                      # a rede, a fonte, o parser: em dúvida, pede-se
        falha = _a_falha(e, tarefa=f"agenda ({momento})")
        _registar_falha(raiz, falha)
        fora.update(erro=falha["erro"], onde=falha["onde"])
    return fora


def _registar_agenda(raiz: pathlib.Path, lida: dict, leitura) -> None:
    """Uma linha por leitura da agenda: o que mudou, e o que se decidiu ler por causa disso."""
    c = lida.get("comparacao") or {}
    linha = {"t": lida["t"], "momento": lida["momento"], "confiavel": lida["confiavel"],
             **{k: lida[k] for k in ("lidos", "ignoradas", "erro", "onde") if k in lida},
             **{k: c[k] for k in ("janela", "iguais", "novos", "mudaram", "sumiram", "resultados") if k in c},
             "decisao": None if leitura is None else {
                 "porque": leitura.porque,
                 "calendarios": None if leitura.calendarios is None else sorted(leitura.calendarios),
                 "competicoes": leitura.competicoes, "desconhecidas": list(leitura.desconhecidas)}}
    try:
        caminho = raiz / REGISTO_AGENDA
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with caminho.open("a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _agenda_lida_ha(raiz: pathlib.Path) -> float | None:
    """Há quantos segundos se leu a agenda da fonte pela última vez; `None` se nunca."""
    try:
        ultima = (raiz / REGISTO_AGENDA).read_text().strip().splitlines()[-1]
        t = datetime.fromisoformat(json.loads(ultima)["t"])
    except (OSError, IndexError, ValueError, KeyError, json.JSONDecodeError):
        return None
    return (datetime.now(timezone.utc) - t).total_seconds()


def _plano_mesmo_sem_ronda(medida: dict, raiz: pathlib.Path) -> None:
    """**Uma ronda que falha deixa o plano na mesma, tirado da agenda que já estava no arquivo**
    (19/12/2026). Até aqui uma ronda da noite que falhasse — a APL em baixo, uma excepção como a de
    13/12 — não deixava plano nenhum, o despertador ficava com o de ontem, e **o dia seguinte
    inteiro passava sem ao vivo**, sem aviso. A agenda em disco tem os jogos de amanhã desde a
    ronda anterior (acertou em 691 de 692, medido de 01/10 a 06/12): 0 pedidos. Sem arquivo
    aberto não há agenda, e aí não se inventa nada."""
    if "plano" in medida:
        return
    destino = raiz / PREFIXO
    if not (destino / "agenda.json").exists():
        return
    medida["plano"] = plano_da_agenda(destino, cli._agora())
    medida["plano_de"] = "a agenda que já estava no arquivo — a ronda não acabou bem"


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
        if j["id"] in _terminados(destino, [j["id"]], agora.date()):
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
    fora = {"a_decorrer": 0, "por_vir": 0, "proximo": "", "por_ler": [], "lidos": []}
    for l in saida.splitlines():
        k, _, v = l.partition("=")
        if k in ("a_decorrer", "por_vir"):
            fora[k] = int(v or 0)
        elif k in ("por_ler", "lidos"):
            # as fichas que esta volta não conseguiu ler (19/12/2026): ficam para a seguinte, e o
            # `/estado` mostra-as nos erros
            fora[k] = [int(x) for x in v.split(",") if x.strip().isdigit()]
        elif k == "proximo":
            fora[k] = v.strip()
    return fora


def _minutos_ate(hora: str, agora) -> float | None:
    try:
        h, m = (int(x) for x in hora.split(":"))
    except ValueError:
        return None
    return h * 60 + m - (agora.hour * 60 + agora.minute + agora.second / 60)


def _terminados(destino: pathlib.Path, ids: list[int], hoje: date | None = None) -> list[int]:
    """Os jogos cuja ficha guardada diz "Jogo Terminado" — **e é do dia do jogo**.

    Desde 17/12/2026 uma ficha de outro dia não conta (ver `modelos.ficha_de_outro_dia`): a 11/12
    o 10121 tinha a ficha de 01/12, terminado 0–0, e por isso o planeador deixou-o fora do plano
    e o ao vivo do contentor dava-o por acabado antes de começar. A agenda só se lê quando há
    uma ficha terminada para confirmar, e uma vez por chamada.
    """
    fora, datas = [], None
    for i in ids:
        try:
            ficha = json.loads((destino / "match" / f"{i}.json").read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if ficha.get("estado") != "Jogo Terminado":
            continue
        if datas is None:
            datas = _datas_da_agenda(destino)
        if ficha_de_outro_dia(ficha.get("data"), datas.get(i), hoje or cli._agora().date()):
            continue
        fora.append(i)
    return fora


def _datas_da_agenda(destino: pathlib.Path) -> dict[int, str]:
    try:
        return {j["id"]: j.get("data") for j in json.loads((destino / "agenda.json").read_text())["jogos"]
                if j.get("id")}
    except (OSError, json.JSONDecodeError, KeyError, TypeError):
        return {}


def _concluidos(destino: pathlib.Path, ids) -> set[int]:
    """Os jogos acabados que já têm o que a ficha depois do jogo vai buscar: o boletim, e o Mérito
    nas provas que o têm (a chave, mesmo a `None`: foi lida com o boletim lá)."""
    try:
        prova = {j.get("id"): j.get("prova") or "" for j in json.loads((destino / "agenda.json").read_text())["jogos"]}
    except (OSError, json.JSONDecodeError, KeyError):
        prova = {}
    feitos = set()
    for i in ids:
        try:
            f = json.loads((destino / "match" / f"{i}.json").read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if f.get("boletim") and ("merito" in f or not vale_merito(prova.get(i, ""))):
            feitos.add(i)
    return feitos


def _enviar_o_que_mudou(balde, raiz: pathlib.Path, antes: dict) -> int:
    """O arquivo primeiro e depois os ficheiros que mudaram, como na `ronda`. Devolve quantos foram."""
    mudaram = r2.a_enviar(r2.retrato(raiz, PREFIXO), antes)
    if not mudaram:
        return 0
    balde.por(ESTADO, fechar(raiz), "application/gzip")
    return len(mudaram) - len(r2.enviar(balde, raiz, mudaram))


def inicio_do_bloco(balde, raiz: pathlib.Path, agora, *, ler=None, fazer_ronda=None) -> dict:
    """**A agenda da fonte no início de cada bloco de jogos** (17/12/2026, A3 em `docs/03-backlog.md`).

    1 pedido. Só o que muda **hoje** conta — um jogo que entrou, saiu ou mudou de hora, ou um
    resultado que a fonte tem e nós não —, e só a prova desse jogo se lê. É o que o dono escolheu a
    16/12 em vez de uma ronda ao meio-dia (ver `leituras.do_bloco`). Uma corrida relançada no mesmo
    bloco não pergunta outra vez (`AGENDA_ENTRE_S`).
    """
    ha = _agenda_lida_ha(raiz)
    if ha is not None and ha < AGENDA_ENTRE_S:
        return {"agenda": f"lida há {round(ha / 60)} min — não se pede outra vez"}
    lida = ler_agenda_da_fonte(raiz, "bloco", agora, ler=ler)
    leitura = leituras.do_bloco(lida["comparacao"], lida["confiavel"], agora.date(), lida["ids_por_nome"])
    _registar_agenda(raiz, lida, leitura)
    fora = {"agenda": "não se leu" if lida["comparacao"] is None
            else ("estranha" if not lida["confiavel"] else "lida")}
    if lida.get("erro"):
        fora["erro"] = lida["erro"]
    if leitura is None:
        # guarda-se o registo, para a corrida seguinte do bloco saber que já se perguntou
        balde.por(ESTADO, fechar(raiz), "application/gzip")
        return fora
    r = (fazer_ronda or ronda_na_arvore)(balde, raiz, extra=[
        *leitura.argumentos(), "--tabelas", "nenhuma", "--fichas", "so-reler"])
    return {**fora, "leitura": leitura.porque, "calendarios": sorted(leitura.calendarios),
            "ronda": r.get("codigo"), "plano": plano_da_agenda(raiz / PREFIXO, agora)}


def aovivo(balde, raiz: pathlib.Path, jogos: list[int], *, correr=None, avisar=None,
           relogio=time.monotonic, dormir=time.sleep, agora_lisboa=None,
           horas_max: float = HORAS_MAX, rondas: bool = False, fazer_ronda=None,
           intervalo: float = INTERVALO_PILOTO, todos: bool = False, ler_agenda=None,
           numeros=None) -> dict:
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

    **`rondas`: o modo automático**, que faz duas coisas além das voltas (17/12/2026, ver
    `leituras.py`):

    * **no arranque, a agenda da fonte** — 1 pedido, e o calendário só da prova que mudou hoje
      (`inicio_do_bloco`);
    * **depois de cada jogo, a ficha até chegar o boletim** — de 10 em 10 min, 4 no máximo
      (`leituras.fichas_devidas`), com o `cli fichas`. O boletim, de onde saem o Mérito e os
      árbitros, chega uns minutos depois do apito. De 06/12 a 17/12/2026 ia buscá-lo uma ronda
      completa 40 min depois de cada bloco, ~60 a 77 pedidos para uma ficha por jogo.

    A corrida não sai com uma ficha por pedir: as voltas seguintes não pedem nada por jogos
    terminados, e esperar custa só tempo de contentor.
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
    trazer_do_objecto(balde, raiz)
    destino = raiz / PREFIXO
    so = ",".join(str(i) for i in jogos)
    t0, volta, enviados, vazias = relogio(), 0, 0, 0
    # o que uma corrida anterior deixou por enviar (ver `reconciliar`)
    reconciliado = reconciliar(balde, raiz)
    # e o que esta não conseguir enviar volta a tentar-se na volta seguinte, em vez de se perder
    por_reenviar: set[str] = set()
    fim = "o tecto da corrida"
    # os que já vinham terminados de uma corrida anterior: essa tratou deles
    ja = set(_terminados(destino, jogos))
    fins: dict[int, float] = {}
    tentativas: dict[int, int] = {}
    falhas, seguidas, ultima_falha, codigo_final = 0, 0, None, 0
    bloco = None
    if rondas:
        try:
            bloco = inicio_do_bloco(balde, raiz, agora_lisboa(), ler=ler_agenda, fazer_ronda=fazer_ronda)
        except Exception as e:                  # a agenda é um extra: nunca impede o ao vivo
            falha = _a_falha(e, tarefa="início do bloco")
            _registar_falha(raiz, falha)
            bloco = {"erro": falha["erro"], "onde": falha["onde"]}
        avisar({"volta": 0, "inicio_do_bloco": {k: v for k, v in bloco.items() if k != "plano"}})

    def ficha_por_fazer() -> bool:
        return rondas and leituras.fichas_por_fazer(fins, tentativas, _concluidos(destino, fins))

    def volta_do_ciclo(volta: int):
        """Uma volta: o `cli aovivo`, o que mudou para o balde, e a ficha depois dos jogos."""
        nonlocal enviados, por_reenviar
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
        por_reenviar |= set(mudaram)
        if mudaram:
            balde.por(ESTADO, fechar(raiz), "application/gzip")
        if por_reenviar:
            tentar = sorted(k for k in por_reenviar if (raiz / k).exists())
            falhados = r2.enviar(balde, raiz, tentar)
            enviados += len(tentar) - len(falhados)
            por_reenviar = set(falhados)
        terminados = _terminados(destino, jogos)
        for i in terminados:
            if i not in ja and i not in fins:
                fins[i] = relogio()
        if rondas and (devidas := leituras.fichas_devidas(fins, tentativas, _concluidos(destino, fins),
                                                           relogio())):
            antes_f = r2.retrato(raiz, PREFIXO)
            # todas as devidas num só `cli fichas`: um pedido por jogo, a reescrita uma vez
            cf = correr(["fichas", "--tenant", "aplisboa", "--destino", str(destino),
                         "--ids", ",".join(str(i) for i in devidas), "--intervalo", str(intervalo)])
            for i in devidas:
                tentativas[i] = tentativas.get(i, 0) + 1
            enviados += _enviar_o_que_mudou(balde, raiz, antes_f)
            com_boletim = sorted(_concluidos(destino, devidas))
            avisar({"volta": volta, "fichas_depois_dos_jogos": devidas, "codigo": cf,
                    "com_boletim": com_boletim})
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
        # `por_enviar`: o que o R2 recusou nesta volta e se tenta na seguinte (20/12/2026) — até
        # aqui só se sabia no fim da corrida, e o `/estado` não o mostrava
        avisar({"volta": volta, "codigo": codigo, **linhas, "mudaram": len(mudaram),
                "terminados": terminados, "por_enviar": sorted(por_reenviar)[:20]})
        if ficha_por_fazer():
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
              "terminados": _terminados(destino, jogos),
              "fichas_depois_dos_jogos": sum(tentativas.values()),
              "sem_boletim": sorted(set(fins) - _concluidos(destino, fins)) if rondas else [],
              "segundos": round(relogio() - t0, 1), "falhas": falhas,
              "reconciliado": reconciliado, "por_enviar": sorted(por_reenviar)[:20]}
    if bloco:
        medida["inicio_do_bloco"] = {k: v for k, v in bloco.items() if k != "plano"}
        # a agenda mudou hoje: o despertador passa a seguir o plano novo (um jogo que entrou, um
        # que saiu de hoje) — ver `planoDaRonda` no Worker
        if "plano" in bloco:
            medida["plano"] = bloco["plano"]
    if ultima_falha:
        # o Worker copia `erro` e `onde` para o histórico (`resumoDaCorrida`), e o rasto está no
        # `medicoes/erros.jsonl` do arquivo
        medida.update(erro=ultima_falha["erro"], onde=ultima_falha["onde"], erro_na_volta=ultima_falha["volta"])
    # **O aviso final leva a medida inteira, com os pedidos** (18/12/2026). É por ele que o Worker
    # sabe que a corrida acabou, mesmo que o objecto tenha reiniciado e ninguém tenha recebido o
    # fim do `exec` — e na noite de 17/12 isso foi a regra, e não a excepção: 4 das 5 corridas do
    # ao vivo ficaram no histórico sem pedidos, sem tipos e sem o início do bloco, porque esses
    # números só iam na última linha do `stdout`. `numeros` é o `main()` a contar as `Fonte`.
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
    p.add_argument("tarefa", choices=["ronda", "aovivo", "volta", "fecho", "semear", "trazer", "intervalos"])
    p.add_argument("--raiz", default="/tmp/static")
    p.add_argument("--jogos", default="", help="no `aovivo`: os ids a seguir, separados por vírgulas")
    p.add_argument("--provas", default="", help="no `fecho`: as provas a fechar, separadas por vírgulas")
    p.add_argument("--fichas", default="", help="no `fecho`: os jogos cuja ficha se pede à espera do boletim")
    p.add_argument("--acabados", default="", help="no `fecho`: os jogos que acabaram agora (só se vê se já têm o boletim)")
    p.add_argument("--noite", action="store_true",
                   help="na `ronda`: a da noite do modo automático, com os boletins e o Mérito a rever")
    p.add_argument("--rondas", action="store_true",
                   help="no `aovivo`: o modo automático — a agenda da fonte no arranque e a ficha "
                        "depois de cada jogo até ao boletim (ver leituras.py)")
    p.add_argument("--intervalo", type=float, default=INTERVALO_PILOTO,
                   help="no `aovivo`: segundos entre pedidos à fonte (DEV 2, produção 1)")
    p.add_argument("--por-cima", action="store_true",
                   help="no `semear`: pôr o arquivo do git por cima do que o balde tem")
    p.add_argument("--todos", action="store_true",
                   help="no `aovivo`: seguir todos os jogos do dia, e não só os da lista (produção)")
    a = p.parse_args(argv)
    raiz = pathlib.Path(a.raiz)
    raiz.mkdir(parents=True, exist_ok=True)
    # **O ensaio de avarias** (20/12/2026, ver `avarias.py`): o mesmo ciclo, com a APL simulada e o
    # balde noutro prefixo. Antes de contar os pedidos, para a contagem apanhar a fonte simulada.
    balde_do_ensaio = None
    if (config := avarias.config_do_ambiente()) is not None:
        # o `fecho` desde 22/12/2026: com as voltas dentro do objecto, é a única tarefa do contentor
        # que o ensaio exercita, e sem a APL simulada pedia o calendário verdadeiro das provas
        if a.tarefa not in ("aovivo", "volta", "fecho") or os.environ.get("ORIGEM_RONDA") == "producao":
            print(json.dumps({a.tarefa: {"codigo": 2, "erro": "o ensaio de avarias só corre no ao vivo do DEV"}}, ensure_ascii=False))
            return 2
        try:
            balde_do_ensaio = avarias.preparar(cli, r2._balde_do_ambiente(), config, estado=ESTADO,
                                               prefixo=PREFIXO, abrir=abrir, fechar=fechar)
        except Exception as e:                  # sem arquivo de partida, sem jogos: diz-se porquê
            falha = _a_falha(e, tarefa="ensaio de avarias")
            medida = {"codigo": 1, "erro": falha["erro"], "onde": falha["onde"], "fim": "erro"}
            _avisar_o_worker(medida)
            print(json.dumps({a.tarefa: medida}, ensure_ascii=False))
            return 1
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
    # a ronda também: a da noite é a que deixa o plano de amanhã, e um objecto despejado a meio
    # perdia-o (19/12/2026)
    if a.tarefa in ("aovivo", "ronda"):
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
        elif a.tarefa == "fecho":
            numeros = lambda t: [int(x) for x in t.split(",") if x.strip()]  # noqa: E731
            medida = fecho(balde_do_ensaio or r2._balde_do_ambiente(), raiz, numeros(a.provas), numeros(a.fichas),
                           acabados=numeros(a.acabados), intervalo=a.intervalo)
        elif a.tarefa == "volta":
            # **uma volta só, e sai** (20/12/2026, ver `voltas.py`): o despertador do Worker lança a
            # seguinte. Sem pulso nem avisos: o Worker espera pelo fim do `exec` e lê a última linha.
            from . import voltas
            ids = [int(x) for x in a.jogos.split(",") if x.strip()]
            with voltas.trinco(raiz) as minha:
                if not ids:
                    medida = {"codigo": 2, "erro": "sem jogos escolhidos"}
                elif not minha:
                    medida = {"codigo": voltas.OCUPADO, "fim": "outra volta ainda está a correr"}
                else:
                    # as fichas brutas só no DEV, e não no ensaio de avarias, que as simula
                    medida = voltas.volta(balde_do_ensaio or r2._balde_do_ambiente(), raiz, ids,
                                          rondas=a.rondas, intervalo=a.intervalo, todos=a.todos,
                                          guardar_brutas=(balde_do_ensaio is None
                                                          and os.environ.get("ORIGEM_RONDA") == "testes"))
        else:
            ids = [int(x) for x in a.jogos.split(",") if x.strip()]
            medida = (aovivo(balde_do_ensaio or r2._balde_do_ambiente(), raiz, ids, avisar=_avisar_o_worker,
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
    if a.tarefa == "ronda":
        _plano_mesmo_sem_ronda(medida, raiz)
        # o plano vai também pelo aviso final, e não só pela última linha do `exec`: se o objecto
        # reiniciar durante a ronda, o fim do `exec` não chega a ninguém, e amanhã ficava sem
        # ao vivo. O Worker aplica o que chegar primeiro; o segundo é igual.
        _avisar_o_worker({**medida, "fim": "ronda"})
    # a última linha é a medida, que o Worker lê (`medidaDoEnsaio`, em `worker/raspador`)
    print(json.dumps({a.tarefa: medida}, ensure_ascii=False))
    return medida["codigo"]


if __name__ == "__main__":
    raise SystemExit(main())
