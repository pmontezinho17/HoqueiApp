"""Cada ida à APL, contada por quem a fez — e não pelo que publicámos (B9.31).

**O defeito que isto corrige.** Até 30/10/2026 a consola só sabia dos pedidos à fonte pelo
`meta.json` que publicamos: o observador lia-o, fazia a diferença para a leitura anterior e
somava-a à hora. Uma ronda que não encontrava nada de novo não publicava, e por isso não
existia. Nessa madrugada a ronda das 00:30 pediu ~40 páginas à APL, não publicou, e a consola
deu **zero pedidos** no dia. O ciclo ao vivo era pior: uma ronda sem golos nem escrevia o
`meta.json`, e a sonda nunca teve contador nenhum.

O dono pediu dois gráficos separados: *"um para todas as chamadas [...] à APL
(independentemente de ter atualizações), e outro para informar o número de atualizações"*.
Este módulo é o primeiro: no fim de cada processo que falou com a fonte, diz ao observador o
que pediu. O segundo já existia — são as publicações que o observador vê no nosso CDN.

**Só stdlib, e fica assim.** A razão era a sonda (`scripts/sondar_atualizacao.py`), que corria
com o `python3` da máquina e importava isto pelo caminho. Foi apagada a 24/11/2026; o módulo
não precisa de mais do que a stdlib, e não ganha nada em passar a precisar.

**Nunca falha a ronda.** Uma medição perdida não pode atrasar um golo: sem configuração não
faz nada, e com ela tem cinco segundos e engole o erro.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

#: Quem pede à APL. Uma origem nova é um processo novo a pedir — e a regra do projecto manda
#: contar o custo antes de o acrescentar. O observador recusa o que não estiver aqui.
#:
#: A `medicao` era a do atraso da "Jogos do Dia" da FPP, a 21/11/2026 (`medir_direto.py`), e a
#: `sonda` a do `sonda.yml`. Os dois processos foram apagados a 24/11/2026, e as origens ficam: a
#: consola ainda mostra as rondas antigas com elas, e o observador recusaria essas linhas.
#:
#: As `_fpp` são as mesmas três com a FPP (`docs/11-ligas-nacionais.md`). O servidor é um só e
#: por isso o total junta tudo, mas o dono quer ver quanto é de cada fonte: numa terça sem
#: jogos nacionais a FPP não pede nada, e num sábado de Placard pede mais do que a APL.
ORIGENS = ("producao", "aovivo", "testes", "sonda", "medicao",
           "producao_fpp", "aovivo_fpp", "testes_fpp",
           # **o `hp.fpp.pt`, que é outro servidor** (21/11/2026): a "Jogos do Dia", a página de
           # cada jogo e a timeline dele. Origens à parte para a consola não os somar às idas ao
           # servidor que a FPP partilha com a APL — ver `contar_hp`
           "aovivo_hp", "testes_hp")


def origem_da_fonte(origem: str, tenant: str | None) -> str:
    """`producao` + FPP → `producao_fpp`. A `medicao` já é da FPP e fica como está."""
    if tenant == "fpp" and f"{origem}_fpp" in ORIGENS:
        return f"{origem}_fpp"
    return origem

UA = "hoqueiAPP-registo/1.0 (+https://github.com/pmontezinho17/HoqueiApp)"


def carga(por_tipo: dict | None, falhados: int, origem: str, quando: datetime,
          corrida: str | None = None) -> dict | None:
    """O que se envia ao observador, ou `None` quando não há nada a contar.

    Um processo que não pediu nada — a corrida que a agenda manda sair, um comando local que
    só leu ficheiros — não manda linha nenhuma. Uma linha de zeros era uma "ronda" que não
    foi à fonte, e é precisamente a diferença entre as duas coisas que o gráfico mostra.
    """
    pedidos = {t: n for t, n in (por_tipo or {}).items() if n}
    if not pedidos or origem not in ORIGENS:
        return None
    return {
        "origem": origem,
        "quando": quando.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "por_tipo": pedidos,
        "falhados": falhados,
        "corrida": corrida,
    }


def registar(por_tipo: dict | None, falhados: int = 0, *, ambiente=None, abrir=None,
             agora: datetime | None = None, tenant: str | None = None,
             servidor: str | None = None) -> bool:
    """Envia a contagem ao observador. `True` só se ele a aceitou.

    Liga-se por três variáveis, que só os workflows põem: `OBSERVADOR` (o endereço),
    `CHAVE_RONDAS` (o segredo partilhado) e `ORIGEM_RONDA`. Em desenvolvimento e nos testes
    não há nenhuma, e por isso nada sai daqui.
    """
    ambiente = os.environ if ambiente is None else ambiente
    base = ambiente.get("OBSERVADOR")
    chave = ambiente.get("CHAVE_RONDAS")
    origem = ambiente.get("ORIGEM_RONDA")
    if not (base and chave and origem):
        return False
    corrida = ambiente.get("GITHUB_RUN_ID")
    quando = agora or datetime.now(timezone.utc)
    final = f"{origem}_hp" if servidor == "hp" else origem_da_fonte(origem, tenant)
    c = carga(por_tipo, falhados, final, quando, corrida)
    if c is None:
        return False
    estado = _enviar(c, base, chave, abrir)
    # **O `hp.fpp.pt` não volta para a origem de sempre**: somava-se às idas ao servidor da APL
    # e a tabela de quem lá foi mentia. Fica só no resumo da corrida até o observador a conhecer.
    if estado == 400 and c["origem"] != origem and servidor != "hp":
        # **Um observador antigo recusa a origem nova, e a contagem não se perde por isso.** O
        # observador só aprende as `_fpp` quando chega ao `main`, e o botão do site de testes
        # corre no `dev` antes disso: sem isto, os ~300 pedidos da primeira leitura das ligas
        # nacionais não apareciam na consola. Volta a mandar com a origem de sempre, junta à
        # da APL — certa no total, que é o que o servidor sente.
        estado = _enviar({**c, "origem": origem}, base, chave, abrir)
    return estado is not None and 200 <= estado < 300


def _enviar(c: dict, base: str, chave: str, abrir) -> int | None:
    """Manda uma contagem. Devolve o estado HTTP, ou `None` se nem chegou a haver resposta."""
    pedido = urllib.request.Request(
        f"{base.rstrip('/')}/ronda",
        data=json.dumps(c).encode(),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {chave}",
            "User-Agent": UA,
        },
    )
    try:
        with (abrir or urllib.request.urlopen)(pedido, timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        print(f"registo da ronda no observador recusado: HTTP {e.code}", file=sys.stderr)
        return e.code
    except Exception as e:  # observador em baixo, rede, 401 — nada disto pára uma ronda
        print(f"registo da ronda no observador falhou: {e}", file=sys.stderr)
        return None


#: De quanto em quanto tempo o ciclo ao vivo manda a contagem do `hp.fpp.pt`. A ronda é de 30 s,
#: e uma linha por ronda eram ~2 900 envios por dia ao observador — que contam para os 100 000
#: pedidos diários da conta Workers, os mesmos que se esgotaram a 13/10/2026.
ENVIO_HP_S = 600


def contar_hp(caminho, novos: dict[str, int], agora: float, *, forcar: bool = False,
              enviar=None) -> bool:
    """Junta `novos` ao que está em `caminho` e manda tudo se já passaram `ENVIO_HP_S`.

    O ficheiro guarda as contas por enviar e a hora do último envio. Um envio recusado ou sem
    resposta não apaga as contas: vão no seguinte. `forcar` é o fim da corrida. Devolve se
    enviou.
    """
    import pathlib
    caminho = pathlib.Path(caminho)
    estado = json.loads(caminho.read_text()) if caminho.exists() else {}
    contas = estado.get("contas", {})
    for t, n in novos.items():
        if n:
            contas[t] = contas.get(t, 0) + n
    desde = estado.get("enviado", agora)
    enviou = False
    if contas and (forcar or agora - desde >= ENVIO_HP_S):
        if (enviar or (lambda c: registar(c, servidor="hp")))(contas):
            contas, desde, enviou = {}, agora, True
    caminho.write_text(json.dumps({"contas": contas, "enviado": desde}))
    return enviou
