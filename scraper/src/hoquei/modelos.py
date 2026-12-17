"""Modelo normalizado. Os IDs da fonte são preservados de propósito: permitem
re-verificar qualquer valor à mão, abrindo o URL original."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import date, time


@dataclass(frozen=True)
class Temporada:
    id: int
    rotulo: str          # "2026/27"


@dataclass(frozen=True)
class Competicao:
    id: int
    nome: str
    categoria: str       # "SENIORES MASCULINOS", "SUB-15", ...


@dataclass(frozen=True)
class Equipa:
    id: int
    nome: str
    logo: str | None


@dataclass(frozen=True)
class Jogo:
    id: int | None       # id do partido.asp; None se a fonte ainda não o atribuiu
    numero: str | None   # nº do jogo na prova
    grupo: str | None
    jornada: str
    data: date | None
    hora: time | None
    casa: str
    fora: str
    golos_casa: int | None
    golos_fora: int | None
    recinto: str | None
    #: posto pela ronda ao vivo. Um jogo a decorrer **tem** resultado mas ainda não conta
    #: para a classificação — sem isto, um 0-0 ao primeiro minuto entrava como empate.
    ao_vivo: bool = False

    @property
    def disputado(self) -> bool:
        return self.golos_casa is not None and self.golos_fora is not None

    @property
    def equipas_definidas(self) -> bool:
        """Quadros de taça têm jogos com as equipas ainda por apurar."""
        return self.casa not in ("", "-") and self.fora not in ("", "-")


@dataclass
class Calendario:
    competicao_id: int
    temporada_id: int
    equipas: list[Equipa] = field(default_factory=list)
    jogos: list[Jogo] = field(default_factory=list)


def para_dicionario(obj) -> dict:
    """asdict + datas em ISO, pronto para json.dump."""
    def converter(v):
        if isinstance(v, (date, time)):
            return v.isoformat()
        if isinstance(v, dict):
            return {k: converter(x) for k, x in v.items()}
        if isinstance(v, list):
            return [converter(x) for x in v]
        return v
    return converter(asdict(obj))


# --- ficha de jogo (partido.asp) -------------------------------------------

@dataclass(frozen=True)
class EventoJogo:
    """Uma linha da cronologia (`#desarrollo`).

    O relógio da fonte é decrescente dentro de cada parte ("25:00" = início da parte,
    "0:00" = fim). `minuto` é a conversão para minuto corrido de jogo, para se poder
    desenhar uma timeline sem ter de conhecer as regras do escalão.
    """
    ordem: int                    # 0 = primeiro acontecimento do jogo
    tipo: str                     # golo | falta_equipa | cartao | desconto_tempo |
                                  # penalti_falhado | livre_direto_falhado |
                                  # inicio_parte | fim_parte | fim_jogo | desconhecido
    relogio: str | None           # como a fonte mostra: "3:23"; None em FIN
    parte: int | None
    minuto: int | None            # minuto corrido do jogo (B1.9b)
    equipa: str | None
    jogador: str | None
    assistencia: str | None
    variante: str | None          # livre_direto | penalti | amarelo | azul | vermelho
    numero: int | None            # nº da falta de equipa, ou ordem do cartão
    golos_casa: int | None        # resultado imediatamente após o evento
    golos_fora: int | None
    texto: str                    # texto original, para nada se perder em silêncio


@dataclass(frozen=True)
class LinhaJogador:
    numero: str | None
    nome: str
    titular: bool                 # coluna "5I" (cinco inicial)
    golos: int | None
    assistencias: int | None
    defesas: int | None
    penalidades: str | None       # "1/2" (marcadas/tentadas)
    livres_diretos: str | None
    # as três últimas colunas da ficha, identificadas na fonte pelos ícones
    # tamarilla / tazul / troja
    cartoes_amarelos: int = 0
    cartoes_azuis: int = 0
    cartoes_vermelhos: int = 0
    papel: str | None = None      # None = jogador; D/T/T2/MAS para equipa técnica


@dataclass
class EquipaFicha:
    nome: str
    jogadores: list[LinhaJogador] = field(default_factory=list)


@dataclass
class FichaJogo:
    id: int
    competicao: str | None
    casa: str
    fora: str
    golos_casa: int | None
    golos_fora: int | None
    estado: str | None            # "Jogo Terminado", "Jogo Suspendido", None se por disputar
    data: date | None
    hora: time | None
    recinto: str | None
    arbitros: list[str] = field(default_factory=list)
    faltas: tuple[int | None, int | None] = (None, None)
    #: o que a fonte diz estar a acontecer: "1ª Parte (13:26)", "Intervalo",
    #: "Jogo Terminado", "Jogo sem começar". É daqui que sai tudo o resto.
    situacao: str | None = None
    #: só num jogo a decorrer: "2ª Parte" ou "Intervalo", e o relógio quando há
    periodo: str | None = None
    relogio: str | None = None
    equipas: list[EquipaFicha] = field(default_factory=list)
    cronologia: list[EventoJogo] = field(default_factory=list)
    #: `None` quando a fonte ainda não anexou o boletim, ou nunca o anexa (ver `Boletim`)
    boletim: "Boletim | None" = None

    @property
    def tem_cronologia(self) -> bool:
        """B1.9d: a app usa isto para não abrir uma tab vazia."""
        marcadores = {"fim_jogo", "inicio_parte", "fim_parte", "por_iniciar"}
        return any(e.tipo not in marcadores for e in self.cronologia)


@dataclass(frozen=True)
class Parcial:
    """O resultado num momento do jogo: cada parte, o prolongamento, os grandes penalidades."""
    nome: str
    casa: int | None
    fora: int | None


@dataclass(frozen=True)
class Boletim:
    """O boletim oficial (`#acta`) — o documento que as equipas assinam no fim.

    Existe quase sempre — 207 das 216 fichas publicadas a 03/10, **em todos os escalões** —
    mas não desde o início: **só aparece depois do apito final**, e nem logo. Medido a 02/10
    com a sonda: a ficha saltou 41 915 bytes **seis minutos** depois do "Jogo Terminado".
    Das nove que faltam, seis são jogos que a fonte nunca fechou.

    Por isso o parser devolve `None` em vez de um objecto vazio: quem consome tem de decidir
    o que mostrar, e "não há" é diferente de "está tudo a zeros".
    """
    #: papel → nome, só os que estão preenchidos (cronometrista, delegado técnico, …)
    oficiais: dict[str, str] = field(default_factory=dict)
    parciais: list[Parcial] = field(default_factory=list)
    #: faltas de equipa por parte, que a ficha só dá somadas
    faltas_casa: list[int] = field(default_factory=list)
    faltas_fora: list[int] = field(default_factory=list)
    inicio: list[str] = field(default_factory=list)
    termo: list[str] = field(default_factory=list)
    capitao_casa: str | None = None
    capitao_fora: str | None = None


# --- classificação ---------------------------------------------------------

@dataclass(frozen=True)
class LinhaClassificacao:
    posicao: int
    equipa: str
    logo: str | None
    jogos: int
    vitorias: int
    empates: int
    derrotas: int
    golos_marcados: int
    golos_sofridos: int
    diferenca: int
    racio: float | None       # GM/GS; None quando ainda não sofreu golos (a fonte põe "-")
    pontos: int


@dataclass
class GrupoClassificacao:
    nome: str | None          # "SERIE A"; None quando a prova tem um só grupo
    linhas: list[LinhaClassificacao] = field(default_factory=list)


@dataclass
class Classificacao:
    competicao_id: int
    temporada_id: int
    grupos: list[GrupoClassificacao] = field(default_factory=list)


#: O que a fonte escreve em `situacao` quando o jogo **não** está a decorrer.
#: "Jogo sem começar" e "Jogo não iniciado" são a mesma coisa em dois sítios da página.
FECHADO = frozenset({"Jogo Terminado", "Jogo Suspendido", "Jogo Adiado",
                     "Jogo sem começar", "Jogo não iniciado"})


#: O que a fonte escreve numa ficha de um jogo que **ainda não começou**. O cabeçalho dessa
#: ficha traz "0 - 0", e esses zeros não são resultado nenhum — ver `por_comecar`.
POR_COMECAR = ("Jogo sem começar", "Jogo não iniciado")


def por_comecar(situacao: str | None) -> bool:
    """A ficha diz que o jogo ainda não começou, e os golos dela não contam.

    A ronda ao vivo vai buscar cada ficha 25 minutos antes do apito, para apanhar a
    convocatória, e o cabeçalho de um jogo por disputar diz "0 - 0". Até 07/12/2026 esses
    zeros iam para a agenda como resultado: no sábado de 05/12 foram nove jogos, cada um entre
    22 e 36 minutos a mostrar "0 0" na lista antes de começar. Pelo começo do texto, como o
    `em_curso`, pela mesma razão: a fonte já acrescentou coisas a um estado fechado.
    """
    return bool(situacao) and situacao.strip().startswith(POR_COMECAR)


def em_curso(situacao: str | None) -> bool:
    """O jogo está a decorrer, segundo o campo que a fonte publica na ficha.

    A regra é por exclusão e não por reconhecimento: durante o jogo a `situacao` é
    `"2ª Parte (13:26)"` ou `"Intervalo"`, e ao intervalo não há sequer relógio. Reconhecer
    os textos de jogo a decorrer deixaria de fora o primeiro que a fonte inventasse; excluir
    os de jogo fechado falha do lado seguro — um jogo a mais marcado como a decorrer corrige-se
    na ronda seguinte, um jogo a menos deixa o utilizador sem nada durante todo o jogo.

    Um estado fechado conta pelo **começo** do texto, e não pelo texto inteiro. A 31/10/2026 a
    APL escreveu `"Jogo Terminado (Jogo Suspendido)"` num sub-15 das 15:45 (UD Vilafranquense
    A–APAC Tojal, 6–1): não estava em `FECHADO` à letra, e o jogo ficou marcado "ao vivo" até à
    noite, com a ronda ao vivo a perguntar por ele de cinco em cinco minutos. O dono viu-o no
    telemóvel às 21:51 e a consola dizia "ao vivo preso em 1". E não se corrigiu "na ronda
    seguinte", como diz acima: a ficha não mudava, e a ronda ao vivo só mexia na marca quando
    a ficha mudava — ver `comando_aovivo`.
    """
    if not situacao:
        return False
    s = situacao.strip()
    return not any(s.startswith(f) for f in FECHADO) and "come" not in s.lower()


def _como_data(valor) -> date | None:
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor)[:10]) if valor else None
    except ValueError:
        return None


def ficha_de_outro_dia(data_da_ficha, data_do_jogo, hoje: date) -> bool:
    """**A ficha é de um dia anterior ao do jogo, e o jogo ainda está para vir**: o que ela traz
    não é o resultado deste jogo, e o jogo conta como por disputar.

    Nasceu do 10121 (CRIAR-T GD–SC TORRES), a 11/12/2026: marcado para as 21:00 desse dia, tinha
    na APL a ficha de quando estivera marcado, 01/12 às 11:00, com "Jogo Terminado" 0–0 — um jogo
    adiado cuja ficha ficou como estava. O calendário da APL dava o mesmo 0–0. A agenda mostrou
    0–0 antes do apito, o ciclo ao vivo não o seguiu (julgava-o terminado) e o planeador do modo
    automático deixou-o fora do plano. O resultado verdadeiro, 3–2, só entrou na ronda seguinte.

    Medido a 17/12/2026 nas 67 versões diárias da agenda de 01/10 a 13/12: **dois** jogos com a
    ficha de outro dia — o 9817 (ficha de 08/11, jogo a 18/11) e o 10121 —, ambos com a ficha
    **anterior** ao jogo, ambos 0–0, ambos com o jogo ainda por vir. Nenhum caso do contrário, um
    resultado verdadeiro com a data do calendário mudada depois do jogo.

    Por isso as duas condições, e não "datas diferentes" só:

    * **a ficha é anterior ao jogo** — um jogo movido para trás depois de jogado (a ficha é de
      depois do calendário) é um calendário corrigido, e o resultado é bom;
    * **o jogo é hoje ou mais tarde** — passado o dia, uma ficha que a APL não actualizou volta a
      contar como antes, em vez de esconder um resultado para sempre. É também o que limita o
      estrago de um calendário mudado por engano para a frente: o resultado volta no dia seguinte.
    """
    ficha, jogo = _como_data(data_da_ficha), _como_data(data_do_jogo)
    return ficha is not None and jogo is not None and ficha < jogo and jogo >= hoje
