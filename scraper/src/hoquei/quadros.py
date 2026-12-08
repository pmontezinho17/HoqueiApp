"""Agregação de estatística individual por competição (B1.20).

Os números por jogador vivem espalhados por uma ficha de jogo cada. Somá-los no browser
obrigaria a app a descarregar dezenas de ficheiros de 10 KB para desenhar uma tabela, por
isso a soma é feita aqui e publicada já pronta.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Totais:
    nome: str
    equipa: str
    numero: str | None = None
    posicao: str | None = None          # GR (guarda-redes) ou JC (jogador de campo)
    jogos: int = 0
    golos: int = 0
    assistencias: int = 0
    defesas: int = 0
    amarelos: int = 0
    azuis: int = 0
    vermelhos: int = 0

    @property
    def pontos(self) -> int:
        """Golos + assistências, a medida habitual de contribuição ofensiva."""
        return self.golos + self.assistencias


@dataclass
class Quadro:
    competicao_id: int
    jogos_considerados: int = 0
    # TODOS os que alinharam, não só quem marcou: a página de equipa precisa do plantel
    # completo, e o quadro de marcadores filtra no cliente
    jogadores: list[dict] = field(default_factory=list)
    # há alguma defesa nesta prova? Sem nenhuma, a app não mostra o quadro de guarda-redes
    tem_defesas: bool = False
    # por equipa: os penáltis e livres directos que o adversário bateu, e quantos ela defendeu
    defesas_por_equipa: list[dict] = field(default_factory=list)


#: os lances que a mesa regista com quem bateu e, quando houve, quem defendeu
LANCES = ("penalti", "livre_direto")


def _lances_contra(ficha: dict) -> dict[str, int]:
    """Equipa → penáltis e livres directos que o adversário bateu contra ela neste jogo.

    Contam os golos e os falhados. O evento diz quem bateu ("Penálti para X"), e quem os
    sofre é a outra equipa do jogo: medido a 02/12/2026, as 691 equipas destes eventos nas
    fichas publicadas são todas a casa ou o visitante do seu jogo.
    """
    casa, fora = ficha.get("casa"), ficha.get("fora")
    contra: dict[str, int] = {}
    for e in ficha.get("cronologia") or []:
        lance = (e.get("tipo") == "golo" and e.get("variante") in LANCES) or \
            e.get("tipo") in ("penalti_falhado", "livre_direto_falhado")
        if not lance or e.get("equipa") not in (casa, fora):
            continue
        sofre = fora if e["equipa"] == casa else casa
        contra[sofre] = contra.get(sofre, 0) + 1
    return contra


def agregar(fichas: list[dict], competicao_id: int) -> Quadro:
    """Soma por (equipa, nome): o mesmo nome em clubes diferentes é outra pessoa.

    **As defesas são só as de penálti e de livre directo**, porque é só essas que a mesa
    regista: a coluna "Defesas" da ficha conta os "Defendido por" da cronologia. Medido a
    02/12/2026 nas 757 fichas publicadas: as 195 que têm defesas têm todas pelo menos um
    penálti ou livre directo falhado, e nenhum jogo tem mais defesas do que falhados (298
    defesas em 470 falhados e 665 batidos). A conclusão de 06/11 — "só 141 de 521 fichas
    registam defesas", lida como uma mesa que se esquecia — estava errada: uma ficha sem
    defesas é um jogo em que nenhum foi defendido.
    """
    por_jogador: dict[tuple[str, str], Totais] = {}
    por_equipa: dict[str, dict] = {}
    considerados = 0

    for ficha in fichas:
        if ficha.get("individuais_omitidos"):
            continue                                  # escalão sem dados individuais
        considerados += 1
        for nome_equipa, n in _lances_contra(ficha).items():
            por_equipa.setdefault(nome_equipa, {"equipa": nome_equipa, "contra": 0, "defendidos": 0})
            por_equipa[nome_equipa]["contra"] += n
        for equipa in ficha.get("equipas", []):
            for linha in equipa.get("jogadores", []):
                if linha.get("papel"):
                    continue                          # equipa técnica não é jogador
                nome = (linha.get("nome") or "").strip()
                if not nome:
                    continue
                chave = (equipa["nome"], nome)
                t = por_jogador.setdefault(chave, Totais(nome=nome, equipa=equipa["nome"]))
                # o número e a posição vêm da ficha mais recente em que apareceu
                t.numero = linha.get("numero") or t.numero
                t.jogos += 1
                t.golos += linha.get("golos") or 0
                t.assistencias += linha.get("assistencias") or 0
                t.defesas += linha.get("defesas") or 0
                if linha.get("defesas"):
                    por_equipa.setdefault(equipa["nome"], {"equipa": equipa["nome"], "contra": 0,
                                                           "defendidos": 0})
                    por_equipa[equipa["nome"]]["defendidos"] += linha["defesas"]
                t.amarelos += linha.get("cartoes_amarelos") or 0
                t.azuis += linha.get("cartoes_azuis") or 0
                t.vermelhos += linha.get("cartoes_vermelhos") or 0

    ordenados = sorted(
        por_jogador.values(),
        key=lambda t: (-t.golos, -t.assistencias, t.jogos, t.nome),
    )
    return Quadro(
        competicao_id=competicao_id,
        jogos_considerados=considerados,
        tem_defesas=any(t.defesas for t in ordenados),
        defesas_por_equipa=sorted(por_equipa.values(), key=lambda e: e["equipa"]),
        jogadores=[{
            "nome": t.nome, "equipa": t.equipa, "jogos": t.jogos,
            "numero": t.numero,
            "golos": t.golos, "assistencias": t.assistencias,
            "defesas": t.defesas, "pontos": t.pontos,
            "amarelos": t.amarelos, "azuis": t.azuis, "vermelhos": t.vermelhos,
        } for t in ordenados],
    )
