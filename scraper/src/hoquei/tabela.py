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

**A 21/11/2026 corrigiu-se o que se dizia da fonte.** Escrevemos a 10/10 que ela não aplicava
o Artigo 7.º; aplica o confronto directo, mas só **com a fase acabada** — e nós aplicávamos
cedo de mais, assim que as empatadas tinham jogado entre si. As duas regras discordam agora
só no fim: a fonte desempata por golos marcados, o regulamento pelo quociente. Ver `_entre`.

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


def _disputado(j: Jogo) -> bool:
    return (j.golos_casa is not None and j.golos_fora is not None
            and not getattr(j, "ao_vivo", False))


def _fase_acabada(jogos: list[Jogo]) -> bool:
    """Se todos os jogos da fase — os do grupo, com as duas equipas definidas — têm resultado.

    Um jogo adiado sem data deixa a fase por acabar, e com ela o confronto directo por aplicar.
    É o preço de seguir a fonte, e ela paga-o igual.
    """
    reais = [j for j in jogos if _real(j.casa) and _real(j.fora)]
    return bool(reais) and all(_disputado(j) for j in reais)


def _entre(equipas: set[str], jogos: list[Jogo]) -> dict[str, _Acumulador] | None:
    """A mini-tabela dos jogos **realizados entre** estas equipas — ou `None`.

    É o que o Artigo 7.º 4.1 e 5.1 pedem: no desempate "só serão considerados os resultados
    obtidos nessa fase" e, dentro dela, os jogos entre as empatadas. `jogos` são os da fase
    — os do grupo, que é o que o `_linhas` recebe.

    O `None` é a parte que custou a aprender, e custou duas vezes. O Artigo 7.º 4 abre com
    "no caso de empate pontual entre duas equipas **no final de qualquer fase**": o confronto
    directo é um critério de fim de fase.

    **A 10/10/2026** ignorei essa frase, e os dados apanharam-me com a época em duas jornadas:
    na série F do campeonato regional de sub-17, aplicar a mini-tabela a meio **tirava o CD
    BOLIQUEIME do 1.º para o 3.º lugar com 12-0 de diferença**, só porque ainda não tinha
    jogado com os outros três empatados. A correcção foi um atalho: exigir que **todos os
    pares** das empatadas já tivessem jogado entre si.

    **A 21/11/2026** o atalho partiu-se, e foi a fonte que o mostrou. No campeonato regional
    de sub-15, série B, o PAREDE FC e a UD VILAFRANQUENSE A estavam empatados a 10 pontos com
    as duas mãos jogadas entre eles (0-2 e 4-4: quatro pontos a um para o Vilafranquense) e
    com a última jornada por jogar. A fonte pôs o Parede à frente, pela diferença geral (-1
    contra -7); nós, pelo atalho, púnhamos o Vilafranquense. No mesmo dia, na série A de
    sub-13, a **fase acabou** com o SC TORRES e a APAC TOJAL a 9 pontos — e aí a fonte
    aplicou o confronto directo (4-5 e 3-1, +1 para o Torres) contra a diferença geral, que
    dava o Tojal (-68 contra -96).

    Medido nas 49 tabelas publicadas a 21/11/2026 (42 da APL, 7 da FPP), a ordem da fonte
    com cada condição para o confronto directo: **nunca** falha uma (a de sub-13); **todos os
    pares jogados uma vez** falha três; **todos os jogos entre elas jogados** falha uma (a de
    sub-15); **fase acabada** falha zero. É também, palavra por palavra, o que o 7.4 diz.

    O que ainda não se mediu: com três ou mais empatadas numa fase acabada, a fonte nunca
    teve de escolher; e o caso de sub-13 não separa a diferença de golos entre elas (+1) dos
    golos marcados entre elas (7 contra 6). Seguimos o regulamento nos dois.

    Os pares continuam a ser exigidos além da fase acabada: numa fase que não seja uma volta
    completa, duas empatadas podem não se ter cruzado, e aí não há confronto para ver.
    """
    if not _fase_acabada(jogos):
        return None
    acc = {e: _Acumulador() for e in equipas}
    disputados: set[frozenset[str]] = set()
    for j in jogos:
        if not _disputado(j):
            continue
        if j.casa in equipas and j.fora in equipas:
            acc[j.casa].somar(j.golos_casa, j.golos_fora)
            acc[j.fora].somar(j.golos_fora, j.golos_casa)
            disputados.add(frozenset((j.casa, j.fora)))
    pares = len(equipas) * (len(equipas) - 1) // 2
    return acc if len(disputados) == pares else None


def _por_pontos(acc: dict[str, _Acumulador], jogos: list[Jogo],
                chave) -> list[tuple[str, _Acumulador]]:
    """Ordena por pontos e desempata cada patamar com `chave(equipa, acumulador, mini)`.

    `mini` é o acumulador da equipa na mini-tabela das empatadas, ou `None` quando o
    confronto directo não se aplica — ver `_entre`.
    """
    patamares: dict[int, list[str]] = {}
    for equipa, a in acc.items():
        patamares.setdefault(a.pontos, []).append(equipa)

    saida: list[tuple[str, _Acumulador]] = []
    for pontos in sorted(patamares, reverse=True):
        empatadas = patamares[pontos]
        mini = _entre(set(empatadas), jogos) if len(empatadas) > 1 else None
        for equipa in sorted(empatadas, key=lambda e: chave(
                e, acc[e], mini[e] if mini else None)):
            saida.append((equipa, acc[equipa]))
    return saida


def _como_a_fonte(acc: dict[str, _Acumulador],
                  jogos: list[Jogo]) -> list[tuple[str, _Acumulador]]:
    """A ordem que a **fonte** usa: pontos → confronto directo (com a fase acabada) →
    diferença → golos marcados → nome.

    Não é a do regulamento, e isso foi medido: ver `_ordenar`. Existe por uma razão só —
    o `test_reproduz_as_tabelas_publicadas` recalcula as tabelas que a fonte publica e
    exige igualdade linha a linha, e é esse teste que nos dá o direito de publicar as que
    ela não publica. Se ele passasse a usar a ordem do regulamento, deixava de validar a
    nossa contagem e passava a medir a diferença entre dois regulamentos.

    O confronto directo entrou aqui a 21/11/2026 — até lá esta função dizia que a fonte não
    o via, e via: ver `_entre` para a tabela de sub-13 que o mostrou.
    """
    return _por_pontos(acc, jogos, lambda e, a, h: (
        -(h.pontos if h else 0),
        -((h.marcados - h.sofridos) if h else 0),
        -(a.marcados - a.sofridos),
        -a.marcados,
        e,
    ))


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

    ### Onde a fonte se afasta, e medi-o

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

    Até 21/11/2026 este título dizia "a fonte não faz isto", e estava errado na metade de
    cima: a fonte **aplica** o confronto directo, só que com a fase acabada (ver `_entre`).
    Onde ela se afasta do regulamento é só no fim, golos marcados em vez de quociente.
    """
    return _por_pontos(acc, jogos, lambda e, a, h: (
        -(h.pontos if h else 0),
        -((h.marcados - h.sofridos) if h else 0),
        -(a.marcados - a.sofridos),
        -(_quociente(h) if h else 0.0),
        -_quociente(a),
        e,
    ))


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
