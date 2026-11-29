"""Motor de classificação: calcular a tabela a partir dos resultados.

Existe por uma razão concreta: **198 jogos da APL não têm tabela nenhuma**. Os Escolares
(5 provas), os Benjamins (3) e os Torneios Particulares (2) não publicam classificação, e
quem acompanha um filho nesses escalões anda a fazer as contas à mão.

**Os Escolares e os Benjamins deixaram de passar por aqui a 10/10/2026** — a tabela deles é a
do Mérito da Formação, no `merito.py`. Ver `vale_calcular` para o porquê, que é de regulamento
e não de arrumação.

As regras aqui não foram assumidas — foram **medidas** contra as 42 tabelas que a fonte
publica (ver `tests/test_tabela.py`, que volta a medi-las a cada execução):

* **3 pontos por vitória, 1 por empate.** Ajustado contra 151 linhas publicadas: `3V+1E`
  acerta em 151, `2V+1E` em 65.
* **A tabela conta só a fase de grupos.** Numa prova com séries, os jogos a eliminar
  (quartos, meias, final) vêm com a coluna de grupo vazia e **não** contam para lado nenhum.
* **Prova de série única deixa a coluna de grupo vazia em todos os jogos.** Aí contam todos
  os da fase de grupos, numa só tabela sem nome — mas a eliminatória continua de fora, e aí
  quem a reconhece é a **jornada** e não a coluna de grupo. Ver `_ELIMINATORIA`: esta regra
  chegou a 18/10/2026, e até lá a TAÇA PROF. JOAO CAMPELO levava com as meias-finais dentro
  da tabela.
* **A ordem é a do Artigo 7.º do regulamento da APL** — confronto directo primeiro, e
  quociente no fim. Ver `_ordenar`.

Sobre a ordem, o que mudou a 10/10/2026 e porquê. Até esse dia a ordem aqui era
`pontos → diferença de golos → golos marcados → nome`, e este comentário dizia, por escrito,
que o regulamento "quase de certeza manda ver o confronto directo primeiro" mas que não havia
caso que distinguisse as duas regras. O regulamento chegou — o dono recebeu-o de um amigo
treinador — e manda mesmo: o confronto directo é o primeiro critério e **golos marcados não
é critério nenhum**, o último é o quociente. As tabelas que nós publicamos passaram a seguir
o regulamento; o `_como_a_fonte` guarda a regra da fonte, que só o teste de reprodução usa, e
mede em quantas tabelas publicadas as duas discordam (duas, a 10/10).

O desempate final por **nome** continua a não ser regra: o Artigo 7.º 6 manda jogar um jogo
de desempate, e uma tabela tem de sair ordenada de qualquer maneira.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import ROUND_HALF_EVEN, Decimal

from .modelos import GrupoClassificacao, Jogo, LinhaClassificacao

PONTOS_VITORIA = 3
PONTOS_EMPATE = 1

# a fonte usa "-" no calendário quando o apuramento ainda não definiu a equipa
_POR_DEFINIR = {"", "-", "--"}


class _Acumulador:
    __slots__ = ("jogos", "vitorias", "empates", "derrotas", "marcados", "sofridos")

    def __init__(self) -> None:
        self.jogos = self.vitorias = self.empates = self.derrotas = 0
        self.marcados = self.sofridos = 0

    def somar(self, marcados: int, sofridos: int) -> None:
        self.jogos += 1
        self.marcados += marcados
        self.sofridos += sofridos
        if marcados > sofridos:
            self.vitorias += 1
        elif marcados == sofridos:
            self.empates += 1
        else:
            self.derrotas += 1

    @property
    def pontos(self) -> int:
        return self.vitorias * PONTOS_VITORIA + self.empates * PONTOS_EMPATE


def _real(equipa: str | None) -> bool:
    return bool(equipa) and equipa.strip() not in _POR_DEFINIR


def _racio(marcados: int, sofridos: int) -> float | None:
    """A fonte mostra "-" quando ainda não sofreu golos; nós pomos None.

    **Arredondamento bancário sobre o valor exacto**, e não `round(m / s, 2)`. O empate
    exacto a meio decide-se para o par, que é o que o `Round()` do Classic ASP faz — e a
    fonte corre em ASP. Diferem num caso em 137: `1/40 = 0.025`, onde a fonte diz `0.02` e
    o `round()` do Python diz `0.03`, porque em binário 0.025 fica um fio acima de meio.
    Foi o teste de reprodução (B9.13) que apanhou isto, com dados novos.
    """
    if sofridos == 0:
        return None
    return float((Decimal(marcados) / Decimal(sofridos))
                 .quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))


def _quociente(a: _Acumulador) -> float:
    """O "quociente" do Artigo 7.º: golos marcados a dividir pelos sofridos.

    Não é o `racio` que a app mostra — este serve para ordenar e não para ler, por isso não
    arredonda. Quem não sofreu golos fica à frente de todos (`inf`); quem não marcou nem
    sofreu não tem informação nenhuma e fica atrás, que é o caso de uma equipa sem jogos.
    """
    if a.sofridos == 0:
        return float("inf") if a.marcados else 0.0
    return a.marcados / a.sofridos


def _entre(equipas: set[str], jogos: list[Jogo]) -> dict[str, _Acumulador] | None:
    """A mini-tabela dos jogos **realizados entre** estas equipas — ou `None`.

    É o que o Artigo 7.º 4.1 e 5.1 pedem: no desempate "só serão considerados os resultados
    obtidos nessa fase" e, dentro dela, os jogos entre as empatadas.

    O `None` é a parte que custou a aprender. O Artigo 7.º 4 abre com "no caso de empate
    pontual entre duas equipas **no final de qualquer fase**": o confronto directo é um
    critério de fim de fase, e a meio da fase as equipas empatadas ainda não jogaram todas
    entre si. Medido a 10/10/2026 contra as tabelas publicadas, com a época em duas jornadas:
    na série F do campeonato regional de sub-17, aplicar a mini-tabela a meio **tirava o CD
    BOLIQUEIME do 1.º para o 3.º lugar com 12-0 de diferença**, só porque ainda não tinha
    jogado com os outros três empatados, enquanto o HC VASCO GAMA subia a 1.º por ter ganho
    a um deles. Não é o regulamento a dizer isso — é o critério a ser usado onde ele não se
    aplica.
    
    Por isso: só devolve mini-tabela quando as empatadas já fizeram **todos os jogos marcados
    entre si** — as duas mãos, numa prova a duas voltas. Enquanto faltar um, o critério não é
    determinável e a ordem cai para o seguinte (a diferença de golos na fase, 4.3/5.3), que é
    também o que a fonte mostra.

    **Até 29/11/2026 bastava um jogo por par**, e isso estava errado numa prova a duas voltas.
    Viu-se quando as segundas mãos começaram: nos Sub-19 série B o APAC TOJAL ganhou 3-2 ao CD
    PAÇO ARCOS B na primeira, e nós subíamo-lo por isso, enquanto a fonte o deixava atrás pela
    diferença de golos — a segunda mão era nesse mesmo dia. Nos Sub-13 série A e nos Sub-15
    série B, com as duas mãos jogadas, a fonte já aplica o confronto directo. Medido contra as
    42 tabelas publicadas: com "todos os jogos marcados" reproduzem-se todas. Um jogo ainda sem
    resultado, ou a decorrer, conta como por jogar.
    """
    acc = {e: _Acumulador() for e in equipas}
    disputados: set[frozenset[str]] = set()
    for j in jogos:
        if not (j.casa in equipas and j.fora in equipas):
            continue
        if j.golos_casa is None or j.golos_fora is None or getattr(j, "ao_vivo", False):
            return None
        acc[j.casa].somar(j.golos_casa, j.golos_fora)
        acc[j.fora].somar(j.golos_fora, j.golos_casa)
        disputados.add(frozenset((j.casa, j.fora)))
    pares = len(equipas) * (len(equipas) - 1) // 2
    return acc if len(disputados) == pares else None


def _como_a_fonte(acc: dict[str, _Acumulador], jogos: list[Jogo]) -> list[tuple[str, _Acumulador]]:
    """A ordem que a **fonte** usa: pontos → confronto directo → diferença → golos marcados → nome.

    **O confronto directo entrou aqui a 29/11/2026.** Até lá esta ordem era só pontos →
    diferença → marcados, medida a 10/10 com a época em duas jornadas, quando nenhum par
    empatado tinha ainda feito as duas mãos — e por isso nenhuma tabela distinguia as duas
    hipóteses. Com as segundas mãos jogadas, a fonte pôs o SC TORRES à frente do APAC TOJAL
    nos Sub-13 série A (4-5 e 3-1: sete golos contra seis entre eles) com pior diferença na
    fase, e o teste de reprodução abriu a issue "A fonte discorda de si mesma" durante uma
    semana — sem a fonte discordar de nada. O confronto directo aplica-se como no `_entre`:
    só com todos os jogos entre as empatadas já disputados.

    O que continua a separar as duas ordens é o fim: aqui os golos marcados, no regulamento o
    quociente.

    Não é a do regulamento, e isso foi medido: ver `_ordenar`. Existe por uma razão só —
    o `test_reproduz_as_tabelas_publicadas` recalcula as 42 tabelas que a fonte publica e
    exige igualdade linha a linha, e é esse teste que nos dá o direito de publicar as que
    ela não publica. Se ele passasse a usar a ordem do regulamento, deixava de validar a
    nossa contagem e passava a medir a diferença entre dois regulamentos.
    """
    por_pontos: dict[int, list[str]] = {}
    for equipa, a in acc.items():
        por_pontos.setdefault(a.pontos, []).append(equipa)

    saida: list[tuple[str, _Acumulador]] = []
    for pontos in sorted(por_pontos, reverse=True):
        empatadas = por_pontos[pontos]
        mini = _entre(set(empatadas), jogos) if len(empatadas) > 1 else None
        for equipa in sorted(empatadas, key=lambda e: (
            -(mini[e].pontos if mini else 0),
            -((mini[e].marcados - mini[e].sofridos) if mini else 0),
            -(acc[e].marcados - acc[e].sofridos),
            -acc[e].marcados,
            e,
        )):
            saida.append((equipa, acc[equipa]))
    return saida


def _ordenar(acc: dict[str, _Acumulador], jogos: list[Jogo]) -> list[tuple[str, _Acumulador]]:
    """A ordem da tabela, pelo **Artigo 7.º** do regulamento da APL (pontos 3 a 5).

    Até 10/10/2026 a ordem aqui era `pontos → diferença de golos → golos marcados → nome`,
    e os golos marcados eram um palpite: o comentário deste módulo dizia-o por escrito, que
    o regulamento "quase de certeza manda ver o confronto directo primeiro" e que ainda não
    havia caso que distinguisse as duas regras. O regulamento chegou, e manda:

    * **4.1 / 5.1** — pontos nos jogos realizados entre as empatadas (confronto directo);
    * **4.2 / 5.2** — diferença de golos nesses mesmos jogos;
    * **4.3 / 5.3** — diferença de golos em toda a fase da prova;
    * **5.4** — quociente (marcados/sofridos) entre as que ainda estão empatadas;
    * **4.4 / 5.5** — quociente geral na fase da prova.

    **Golos marcados não é critério nenhum.** Era o nosso, não o do regulamento.

    Os pontos 4 (duas equipas) e 5 (três ou mais) parecem regras diferentes e dão a mesma
    chave: para um par, se o confronto directo empata em pontos *e* em diferença, então a
    diferença entre ambas é zero dos dois lados, logo marcaram o mesmo e o quociente entre
    elas é 1 para as duas. O critério 5.4 é vazio num par — e por isso uma chave só serve
    para os dois casos, em vez de dois caminhos que divergiriam com o tempo.

    O que o regulamento **não** resolve fica por resolver: o ponto 6 manda jogar um jogo de
    desempate. Como a tabela tem de sair ordenada de qualquer maneira, o último critério
    continua a ser o nome — e continua a não ser regra, é só determinismo.

    ### A fonte não faz isto, e medi-o

    Das 42 tabelas que a fonte publica há **uma** onde as duas regras discordam, e ela
    resolve a dúvida toda. TORNEIO ABERTURA APL SUB-17, série C, a 10/10/2026:

        1  AD OEIRAS B        4 pts  12-6  dif +6  racio 2.00
        2  CD PAÇO ARCOS B    4 pts  10-4  dif +6  racio 2.50

    Empatam em pontos; o confronto directo foi 4-4, logo empatam também aí e na diferença;
    a diferença na fase é +6 para as duas. Pelo 4.4 do regulamento decide o quociente, e o
    quociente do Paço de Arcos é melhor — 2.50 contra 2.00. A fonte põe o Oeiras à frente,
    que é o que marcou mais golos. **A fonte ordena por golos marcados**, o critério que nós
    tínhamos por palpite e que o regulamento não tem. E ordena assim enquanto publica, na
    linha ao lado, o rácio que a contradiz.

    Por isso há duas ordens neste módulo e não uma: a do regulamento, para as tabelas que
    **nós** publicamos — onde a fonte não publica nenhuma, e a regra que vale é a escrita —
    e a `_como_a_fonte`, que só o teste de reprodução usa.
    """
    por_pontos: dict[int, list[str]] = {}
    for equipa, a in acc.items():
        por_pontos.setdefault(a.pontos, []).append(equipa)

    saida: list[tuple[str, _Acumulador]] = []
    for pontos in sorted(por_pontos, reverse=True):
        empatadas = por_pontos[pontos]
        mini = _entre(set(empatadas), jogos) if len(empatadas) > 1 else None
        for equipa in sorted(empatadas, key=lambda e: (
            -(mini[e].pontos if mini else 0),
            -((mini[e].marcados - mini[e].sofridos) if mini else 0),
            -(acc[e].marcados - acc[e].sofridos),
            -(_quociente(mini[e]) if mini else 0.0),
            -_quociente(acc[e]),
            e,
        )):
            saida.append((equipa, acc[equipa]))
    return saida


def _linhas(jogos: list[Jogo], como_a_fonte: bool = False) -> list[LinhaClassificacao]:
    # as equipas vêm de **todos** os jogos do grupo, disputados ou não: uma prova por
    # começar tem tabela, com todos a zero, e sem isto ela sairia vazia
    acc: dict[str, _Acumulador] = {}
    for j in jogos:
        for equipa in (j.casa, j.fora):
            if _real(equipa):
                acc.setdefault(equipa, _Acumulador())

    for j in jogos:
        if j.golos_casa is None or j.golos_fora is None:
            continue
        # Um jogo a decorrer tem resultado e não conta. Apareceu quando a ronda ao vivo
        # começou a escrever resultados no ficheiro da competição: um 0-0 ao primeiro
        # minuto entrava na tabela como empate, com um ponto para cada equipa. Foi o teste
        # de reprodução (B9.13) que o apanhou, terceira vez que se paga.
        if getattr(j, "ao_vivo", False):
            continue
        if not (_real(j.casa) and _real(j.fora)):
            continue
        acc[j.casa].somar(j.golos_casa, j.golos_fora)
        acc[j.fora].somar(j.golos_fora, j.golos_casa)

    ordenadas = _como_a_fonte(acc, jogos) if como_a_fonte else _ordenar(acc, jogos)
    return [
        LinhaClassificacao(
            posicao=i,
            equipa=equipa,
            logo=None,
            jogos=a.jogos,
            vitorias=a.vitorias,
            empates=a.empates,
            derrotas=a.derrotas,
            golos_marcados=a.marcados,
            golos_sofridos=a.sofridos,
            diferenca=a.marcados - a.sofridos,
            racio=_racio(a.marcados, a.sofridos),
            pontos=a.pontos,
        )
        for i, (equipa, a) in enumerate(ordenadas, start=1)
    ]


#: Uma jornada que é **eliminatória** e não fase de grupos.
#:
#: A coluna de grupo não chega para as separar, e isso só se viu a 18/10/2026. Numa prova com
#: séries, a eliminatória vem com a coluna de grupo vazia e o `calcular` já a deixava de fora
#: por aí. Mas a **prova de série única deixa a coluna vazia em todos os jogos**, e aí o ramo
#: do "entram todos" engolia também as meias-finais.
#:
#: Medido nas 37 competições publicadas: das dez com eliminatória, nove não se enganam — cinco
#: têm séries (a TAÇA JESUS CORREIA e os quatro TORNEIO ABERTURA) e as outras quatro são
#: Supertaças, eliminatórias puras sem tabela nenhuma. **A TAÇA PROF. JOAO CAMPELO - SENIORES
#: FEMININOS é a única que é série única *e* tem eliminatória**, e era a única das 42 tabelas
#: publicadas que não reproduzíamos: contávamos as duas meias-finais de 11/10 e dávamos quatro
#: jogos a cada equipa onde a fonte dá três — 23 campos errados, e 12 pontos ao A STUART HCM
#: onde a fonte dá 9.
#:
#: O `JORNADA` ganha à palavra de eliminatória de propósito: a fonte escreve
#: `1ª JORNADA - 1ª FASE`, e um dia pode escrever `1ª JORNADA - FASE FINAL`. Uma jornada
#: numerada é fase de grupos, diga o resto o que disser.
_ELIMINATORIA = re.compile(r"\b(FINAL|MEIA|QUARTOS|OITAVOS)\b", re.IGNORECASE)


def _de_grupos(j: Jogo) -> bool:
    jornada = (getattr(j, "jornada", None) or "").upper()
    return "JORNADA" in jornada or not _ELIMINATORIA.search(jornada)


def calcular(jogos: Iterable[Jogo], como_a_fonte: bool = False) -> list[GrupoClassificacao]:
    """A classificação de uma prova, um grupo por série.

    Só conta a fase de grupos, e isso decide-se por **duas** coisas: numa prova com séries, os
    jogos sem grupo são a fase a eliminar e ficam de fora; e em qualquer prova, uma jornada de
    eliminatória fica de fora — ver `_ELIMINATORIA`, que é o que apanha a prova de série única,
    onde *nenhum* jogo traz grupo e o teste da coluna não distingue nada.

    Uma equipa que só apareça na eliminatória deixa de ter linha, e é o que deve ser: ela não
    disputou a fase de grupos que esta tabela classifica.

    `como_a_fonte` troca o desempate do regulamento pelo da fonte e serve **só** ao teste de
    reprodução — ver `_como_a_fonte` para o porquê e para o caso que separa os dois.
    """
    jogos = [j for j in jogos if _de_grupos(j)]
    series = sorted({j.grupo for j in jogos if j.grupo})
    if not series:
        return [GrupoClassificacao(nome=None, linhas=_linhas(jogos, como_a_fonte))]
    return [
        GrupoClassificacao(
            # a fonte escreve "SERIE A" na classificação e só "A" no calendário
            nome=f"SERIE {s}",
            linhas=_linhas([j for j in jogos if j.grupo == s], como_a_fonte),
        )
        for s in series
    ]


#: As provas onde uma tabela calculada **quer dizer alguma coisa**.
#:
#: Inventariado a 07/10/2026, e não adivinhado: das 37 competições da época, **14** não têm
#: tabela publicada pela fonte, e dividem-se em três grupos muito diferentes.
#:
#:    8×  Encontros Distritais (5 Escolares + 3 Benjamins)  → **não levam tabela de pontos**
#:    4×  Supertaça APL (sub-13 a sub-19)                   → eliminatória, uma tabela não diz nada
#:    2×  Torneios Particulares (JOGO TREINO, ZECA PINTO)   → jogos-treino de pré-época
#:
#: Calcular a classificação de uma eliminatória produziria uma tabela onde o vencedor de uma
#: meia-final aparece à frente do vencedor da final. Por isso a regra não é "sempre que falta",
#: é "sempre que falta **e** a prova é disputada por pontos".
#:
#: ## Os Encontros Distritais saíram daqui a 10/10/2026, e foi uma correcção
#:
#: Durante três dias calculámos-lhes uma tabela de 3/1/0 e publicámo-la com o rótulo de "não
#: oficial". **Essa tabela não existe em lado nenhum.** A APL não publica classificação nesses
#: escalões de propósito, e o Artigo 92.º do regulamento diz o que se escalona ali: o Mérito da
#: Formação, que pontua levar a equipa completa e pôr toda a gente a jogar. Nós tínhamos
#: inventado uma ordem por vitórias para uma prova que não é disputada por vitórias.
#:
#: O dono apanhou-o depois de ler o regulamento: *"a única tabela que vamos ter de
#: classificação é a do Mérito"*. Ver `merito.py` — é lá que a tabela desses escalões vive.
#:
#: `CAMP. REG.` fica, por coerência, e nunca chega a ser usado: a fonte publica a tabela de
#: todos os campeonatos regionais. Se algum dia deixar de publicar uma, nós preenchemos.
_POR_PONTOS = re.compile(r"^\s*(CAMP\.?\s*REG)", re.IGNORECASE)


def vale_calcular(nome_da_prova: str, publicada: list | None) -> bool:
    """Se devemos calcular a tabela desta prova.

    **Nunca quando a fonte publica uma.** Não é só evitar trabalho: duas tabelas para a mesma
    prova divergiriam no dia em que a nossa regra e a dela discordassem, e a app passava a
    mostrar duas verdades. Onde a fonte publica, a dela é a que manda.
    """
    if publicada:
        return False
    return bool(_POR_PONTOS.match(nome_da_prova or ""))


class _JogoDeJson:
    """Um jogo lido do nosso próprio JSON, com a forma que o motor espera.

    Serve a ronda ao vivo: ela já escreveu o resultado no ficheiro da competição — ver
    `_actualizar_calendario` — e recalcular dali não custa um único pedido à fonte, que para
    estas provas não tem tabela nenhuma para dar.
    """

    __slots__ = ("casa", "fora", "golos_casa", "golos_fora", "grupo", "jornada", "ao_vivo")

    def __init__(self, d: dict) -> None:
        self.casa = d.get("casa")
        self.fora = d.get("fora")
        self.golos_casa = d.get("golos_casa")
        self.golos_fora = d.get("golos_fora")
        self.grupo = d.get("grupo")
        # a `jornada` entrou a 18/10/2026: é ela que separa a eliminatória da fase de
        # grupos numa prova de série única — ver `_ELIMINATORIA`
        self.jornada = d.get("jornada")
        self.ao_vivo = bool(d.get("ao_vivo"))


def calcular_de_json(jogos: Iterable[dict]) -> list[GrupoClassificacao]:
    """A mesma conta, a partir dos jogos como estão no nosso JSON."""
    return calcular(_JogoDeJson(j) for j in jogos)
