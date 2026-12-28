"""**O que se pede à APL, e quando** — as leituras seguem os jogos, e não o relógio.

Decisão do dono a 16/12/2026, a partir da pergunta dele na véspera: *"se fosse um humano a fazer
isto, só quereria ver o resultado das tabelas de um escalão após todos os jogos desse escalão
terem terminado"*. A análise por cenários está em `docs/03-backlog.md` ("As leituras à APL passam a
seguir os jogos"), e as regras que saíram dela vivem aqui, numa função pura cada, pela razão de
sempre neste projecto: uma decisão enterrada no `cli.py` ou no ciclo do contentor não se testa.

| quando | o que se pede | regra |
|---|---|---|
| à noite (23:30) | **1** pedido à agenda da fonte; os calendários só das provas que ela aponta | `da_noite` |
| segunda-feira à noite | tudo: a lista, os calendários, as tabelas | `da_noite` |
| no início de cada bloco de jogos | **1** pedido à agenda; o calendário só das provas com mudanças **hoje** | `do_bloco` |
| em cada jogo | a ficha de 30 em 30 s, como até aqui (`cli._vale_a_ficha`) | — |
| quando acaba o último jogo de uma prova | **1** pedido à tabela dela | `tabela_agora` |
| depois de cada jogo | a ficha de 10 em 10 min até chegar o boletim, **4 no máximo** | `fichas_devidas` |

**O que isto tirou**, contado a 16/12/2026: a ronda da noite lia os 65 calendários (77 pedidos a
17/12); um dia sem jogos passa a 1. A ronda completa 40 min depois de cada bloco (~59 a 77 pedidos)
sai, e no lugar dela ficam 1 a 4 fichas por jogo e uma tabela por prova. Ver `custo_do_dia`.

**Em dúvida, pede-se** — a regra de `vale_pedir` e de `provas_a_pedir`, que aqui quer dizer: uma
agenda que não se lê, ou que vem estranha (`agenda_da_fonte.confiavel`), faz a noite ler os
calendários todos, como antes. Durante o dia não: aí fica a agenda da noite, que é o que havia até
hoje, e uma ronda inteira a meio da tarde era exactamente o que se quis tirar.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .provas_a_pedir import e_dia_de_varredura

#: os estados em que um jogo já não vai acabar hoje — o último jogo de uma prova é o último dos
#: outros. Os mesmos do `cli` (`PARADOS`) mais o fim normal.
FECHADOS = ("Jogo Terminado", "Jogo Adiado", "Jogo Suspendido")

#: de quanto em quanto tempo se pede a ficha de um jogo acabado à espera do boletim, e quantas
#: vezes. O boletim chega uns minutos depois do apito (ver `cli._boletim_por_chegar`), e até
#: 17/12/2026 ia buscá-lo uma ronda completa 40 min depois do fim; quatro fichas cobrem os mesmos
#: 40 min por 1 a 4 pedidos em vez de ~60. O que não chegar aí apanha-o a noite (`--rever-boletins`).
FICHA_CADA_S = 10 * 60
FICHA_TENTATIVAS = 4


@dataclass(frozen=True)
class Leitura:
    """O que uma ronda pede: que calendários (`None` = todos) e se pede a lista das provas."""
    calendarios: frozenset[int] | None
    competicoes: bool
    porque: str
    #: nomes de provas que a agenda da fonte mostra e nós não conhecemos — uma prova nova
    desconhecidas: tuple[str, ...] = ()

    def argumentos(self) -> list[str]:
        """As opções do `cli publicar` que fazem esta leitura."""
        a = []
        if self.calendarios is not None:
            a += ["--calendarios", ",".join(str(i) for i in sorted(self.calendarios)) or "nenhum"]
        if not self.competicoes:
            a.append("--competicoes-do-disco")
        return a + ["--porque", self.porque]


TODOS = "lêem-se todos os calendários, como antes"


def _provas(nomes, ids_por_nome: dict[str, int]) -> tuple[frozenset[int], tuple[str, ...]]:
    conhecidas = frozenset(ids_por_nome[n] for n in nomes if n in ids_por_nome)
    return conhecidas, tuple(sorted(n for n in nomes if n not in ids_por_nome))


def da_noite(comparacao: dict | None, confiavel: bool, hoje: date,
             ids_por_nome: dict[str, int]) -> Leitura:
    """A ronda das 23:30: a agenda da fonte diz que provas mudaram nos próximos dias, e só essas se
    lêem. `comparacao` é a de `agenda_da_fonte.comparar`; `None` quando o pedido falhou."""
    if e_dia_de_varredura(hoje):
        # a rede de segurança semanal: o que muda fora da janela da agenda (um jogo de janeiro
        # remarcado, um resultado antigo corrigido) chega aqui, no máximo seis dias depois
        return Leitura(None, True, f"varredura de segunda-feira — {TODOS}")
    if comparacao is None:
        return Leitura(None, True, f"a agenda da fonte não se leu — {TODOS}")
    if not confiavel:
        return Leitura(None, True, f"a agenda da fonte veio estranha — {TODOS}")
    ids, novas = _provas(comparacao["provas_a_confirmar"], ids_por_nome)
    if not ids and not novas:
        return Leitura(frozenset(), False, "a agenda da fonte bate com a nossa")
    porque = f"a agenda da fonte aponta {len(ids) + len(novas)} prova(s)"
    if novas:
        porque += f", {len(novas)} que não conhecemos — pede-se a lista"
    return Leitura(ids, bool(novas), porque, novas)


def _de_hoje(comparacao: dict, hoje: date) -> set[str]:
    """As provas com uma mudança que toca o dia de hoje; as dos outros dias esperam pela noite."""
    h = hoje.isoformat()
    nomes = {d["prova"] for d in comparacao.get("novos", []) if d.get("data") == h}
    nomes |= {d["prova"] for d in comparacao.get("mudaram", [])
              if h in ((d.get("antes") or [None])[0], (d.get("depois") or [None])[0])}
    nomes |= {d["prova"] for d in comparacao.get("sumiram", []) if d.get("data") == h}
    nomes |= {d["prova"] for d in comparacao.get("resultados", []) if d.get("data") == h}
    return {n for n in nomes if n}


def do_bloco(comparacao: dict | None, confiavel: bool, hoje: date,
             ids_por_nome: dict[str, int]) -> Leitura | None:
    """No início de cada bloco de jogos: `None` quando não há nada a ler além da agenda.

    É o que o dono escolheu a 16/12/2026 em vez de uma ronda ao meio-dia. Medido nas 200 versões
    da agenda de 01/10 a 13/12: depois da ronda da noite, 1 jogo entrou no próprio dia, 2 saíram e
    0 mudaram de hora. Por isso só conta o que toca **hoje**, e o resto fica para a noite.
    """
    if comparacao is None or not confiavel:
        return None
    ids, novas = _provas(sorted(_de_hoje(comparacao, hoje)), ids_por_nome)
    if not ids and not novas:
        return None
    return Leitura(ids, bool(novas), f"a agenda da fonte mudou hoje em {len(ids) + len(novas)} prova(s)", novas)


def tabela_agora(estados_de_hoje: list[str | None]) -> bool:
    """**Se o jogo que acabou era o último da prova hoje** — e só aí se pede a tabela (A5).

    `estados_de_hoje`: o estado da ficha de cada jogo de hoje dessa prova, incluindo o que acabou;
    `None` para um que ainda não tem ficha. Um jogo das 18:00 da mesma prova adia a tabela do das
    10:00 para depois das 18:00 — a decisão do dono a 16/12/2026, *"depois do último jogo de cada
    prova"*, que custa o mesmo que pedir no fim do dia e fica certa mais cedo. A tabela **nossa**
    (Escolares e Benjamins) não espera: é uma conta, e anda com cada resultado, a zero pedidos.
    """
    return all(e in FECHADOS for e in estados_de_hoje)


def fichas_devidas(fins: dict[int, float], tentativas: dict[int, int], concluidos: set[int],
                   agora: float) -> list[int]:
    """Os jogos acabados cuja ficha se pede agora, à espera do boletim (A6). `fins`: quando cada um
    acabou, no relógio do ciclo; `concluidos`: os que já têm o que precisam."""
    return sorted(i for i, t in fins.items()
                  if i not in concluidos and tentativas.get(i, 0) < FICHA_TENTATIVAS
                  and agora >= t + FICHA_CADA_S * (tentativas.get(i, 0) + 1))


def fichas_por_fazer(fins: dict[int, float], tentativas: dict[int, int], concluidos: set[int]) -> bool:
    """Se ainda falta alguma ficha depois dos jogos — a corrida não sai com uma por pedir."""
    return any(i not in concluidos and tentativas.get(i, 0) < FICHA_TENTATIVAS for i in fins)


# --- o custo de um dia, para os cenários ------------------------------------------------------

#: **O ao vivo de um jogo, com o pré-jogo, medido**: 95 a 135 pedidos por jogo no piloto de 08/12/2026,
#: depois da regra dos 5 em 5 min antes do apito (`cli._vale_a_ficha`). Usa-se o de baixo: é o
#: valor da análise de 16/12 em que o dono decidiu, e a banda inteira está escrita ao lado.
VIVO_POR_JOGO = 95
#: as fichas depois do jogo que se contam por jogo: o boletim chega quase sempre à primeira ou à
#: segunda (o tecto é `FICHA_TENTATIVAS`)
FICHAS_DEPOIS = 2
#: quanto dura um jogo do apito ao último pedido, para juntar os jogos em blocos
DURACAO_MIN = 100
#: o Worker lança o contentor 30 min antes (`ANTES_MS`), e uma corrida espera dentro dele por um
#: jogo que começa daqui a menos de 35 min (`contentor.ESPERA_MAX_MIN`)
ANTES_MIN, ESPERA_MIN = 30, 35


def blocos(inicios: list[datetime]) -> int:
    """Quantas corridas do contentor faz um dia com jogos a estas horas — cada uma pede a agenda."""
    n, fim = 0, None
    for t in sorted(inicios):
        arranque = t - timedelta(minutes=ANTES_MIN)
        if fim is None or arranque > fim + timedelta(minutes=ESPERA_MIN):
            n += 1
        acaba = t + timedelta(minutes=DURACAO_MIN + FICHA_CADA_S // 60 * FICHA_TENTATIVAS)
        fim = acaba if fim is None else max(fim, acaba)
    return n


def custo_do_dia(jogos: list[tuple[datetime, int]], noite: Leitura) -> dict:
    """Os pedidos de um dia com estes jogos (`(início, prova)`), a seguir as regras acima.

    Conta exacto o que estas regras decidem — a noite, as agendas dos blocos, as tabelas, as fichas
    depois — e usa o valor medido para o ao vivo, que é ~95% do total. É o que os cenários de
    `test_leituras.py` fixam: se alguém voltar a pôr uma ronda completa no meio do dia, ou a tabela
    a cada jogo, o número do cenário salta e o teste diz porquê.
    """
    calendarios = noite.calendarios
    contas = {
        "noite": 1 + (len(calendarios) if calendarios is not None else 65) + (2 if noite.competicoes else 0),
        "agenda_dos_blocos": blocos([t for t, _ in jogos]),
        "ao_vivo": VIVO_POR_JOGO * len(jogos),
        "fichas_depois": FICHAS_DEPOIS * len(jogos),
        "tabelas": len({p for _, p in jogos}),
    }
    return {**contas, "total": sum(contas.values())}
