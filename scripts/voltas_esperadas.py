"""**O que uma volta do ao vivo escreve, segundo o Python**, para a volta em JavaScript se comparar.

A volta passa para dentro do Durable Object (passo 2b da Decisão 9 em
`docs/02-arquitetura-e-stack.md`): o objecto pede as fichas e escreve ele próprio a ficha do jogo,
a agenda, a linha do calendário da competição e o `meta.json`. Duas voltas só são seguras se
escreverem o mesmo, **byte a byte** — o objecto compara o texto do ficheiro para decidir se o
troca, e uma vírgula diferente era uma escrita a cada 30 s em cada jogo.

Cada caso monta uma árvore pequena, dá ao `cli aovivo` verdadeiro uma fonte falsa que responde com
fichas da APL gravadas em `data-samples/paginas/` (às vezes com um texto trocado, para fazer de um
jogo terminado um jogo a decorrer), e guarda em `data-samples/voltas-esperadas/` o que estava antes,
o que ficou depois e as linhas que a volta escreveu. O `worker/ficha/teste-volta.mjs` exige que a de
JavaScript dê o mesmo; o `scraper/tests/test_voltas_esperadas.py`, que estes ficheiros sejam o que o
Python dá hoje.

**Fica de fora, de propósito, o fecho do jogo**: a tabela da fonte, a tabela calculada e os
marcadores, quando uma prova fecha, continuam no contentor (opção 2 do passo 2b, decisão do dono a
20/12/2026). Por isso os casos usam provas que não calculam tabela, e os `scorers/` não se comparam.

    cd scraper && uv run python ../scripts/voltas_esperadas.py
"""
from __future__ import annotations

import contextlib
import io
import json
import pathlib
import tempfile
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from hoquei import cli

RAIZ = pathlib.Path(__file__).resolve().parents[1]
AMOSTRAS = RAIZ / "data-samples" / "paginas"
ESPERADAS = RAIZ / "data-samples" / "voltas-esperadas"
LISBOA = ZoneInfo("Europe/Lisbon")

#: o que a volta escreve e o objecto também vai escrever; o resto é do contentor
DO_OBJECTO = ("agenda.json", "meta.json", "match/", "comp/")


def pagina(p: dict) -> str:
    html = (AMOSTRAS / p["amostra"]).read_bytes().decode("cp1252")
    for antes, depois in p.get("trocas", []):
        assert antes in html, f"{p['amostra']} não tem {antes!r}"
        html = html.replace(antes, depois)
    return html


class FonteFalsa:
    """A `Fonte` do `cli`, a responder com fichas gravadas e a falhar como a verdadeira falha."""

    def __init__(self, paginas: dict, *_a, **_k):
        self.paginas, self.pedidos, self.falhados, self.por_tipo = paginas, 0, 0, {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def jogo(self, id_jogo: int):
        self.pedidos += 1
        self.por_tipo["ficha"] = self.por_tipo.get("ficha", 0) + 1
        p = self.paginas.get(str(id_jogo))
        if p is None or "falha" in p:
            self.falhados += 1
            pedido = httpx.Request("GET", f"https://fonte/partido.asp?id={id_jogo}")
            if p and p["falha"] == "rede":
                causa = httpx.ConnectTimeout("tempo esgotado", request=pedido)
            else:
                codigo = int((p or {}).get("falha", 404))
                causa = httpx.HTTPStatusError(f"HTTP {codigo}", request=pedido,
                                              response=httpx.Response(codigo, request=pedido))
            raise RuntimeError(f"falhou: partido.asp {{'id': {id_jogo}}} ({causa})") from causa
        return type("Resposta", (), {"html": pagina(p)})()

    def seccao(self, seccion, **_):
        # o fecho do jogo é do contentor: aqui a tabela falha, e o Python segue sem ela
        self.pedidos += 1
        self.falhados += 1
        self.por_tipo[seccion] = self.por_tipo.get(seccion, 0) + 1
        raise RuntimeError("a tabela não se pede nestes casos")


# --- a árvore de partida ---------------------------------------------------------------------

def _jogo_agenda(id_, hora, casa, fora, comp=50, data="2026-09-19", gc=None, gf=None, **mais):
    return {"id": id_, "data": data, "hora": hora, "casa": casa, "fora": fora, "gc": gc, "gf": gf,
            "recinto": "PAV. MUNICIPAL", "comp": comp, "prova": "CAMP. REG. SENIORES - SERIE A",
            "cat": "SENIORES MASCULINOS", "jornada": "3ª JORNADA", "grupo_id": "seniores--camp-reg",
            "grupo_nome": "CAMP. REG. SENIORES", "serie": "A", **mais}


def _comp(id_, jogos, nome="CAMP. REG. SENIORES - SERIE A"):
    return {"competicao": {"id": id_, "nome": nome, "categoria": "SENIORES MASCULINOS"},
            "competicao_id": id_, "temporada_id": 5, "equipas": [],
            "jogos": [{"id": j["id"], "numero": str(n + 1), "grupo": "A", "jornada": "3ª JORNADA",
                       "data": j["data"], "hora": j["hora"] + ":00", "casa": j["casa"], "fora": j["fora"],
                       "golos_casa": j["gc"], "golos_fora": j["gf"], "recinto": j["recinto"],
                       "ao_vivo": bool(j.get("ao_vivo"))} for n, j in enumerate(jogos)],
            # a fonte publica tabela nesta prova: a volta não calcula a nossa (ver o docstring). **Com
            # decimais, como as verdadeiras** (20/12/2026): o `racio` vem como `2.75` e como `0.0`, e
            # 36 dos 57 calendários publicados nesse dia tinham-nos. Os casos não os tinham, e a volta
            # em JavaScript passou a paridade a rebentar em todos esses calendários — só se viu a ler
            # os ficheiros verdadeiros, já com o #390 no `dev`.
            "classificacao": [{"grupo": "A", "linhas": [
                {"posicao": 1, "equipa": jogos[0]["casa"], "jogos": 5, "pontos": 15, "racio": 2.75},
                {"posicao": 2, "equipa": jogos[0]["fora"], "jogos": 5, "pontos": 0, "racio": 0.0},
                {"posicao": 3, "equipa": "CD TERCEIRO", "jogos": 4, "pontos": 4, "racio": 0.33},
                {"posicao": 4, "equipa": "CD QUARTO", "jogos": 4, "pontos": 1, "racio": 1e-07}]}]}


META = {"generated_at": "2026-09-19T17:00:00+00:00", "tenant": "aplisboa", "temporada_id": 5,
        "pedidos_fonte": 3, "pedidos_falhados": 0, "pedidos_por_tipo": {"ficha": 3},
        "pedidos_dia": {"dia": "2026-09-19", "por_tipo": {"calendario": 40, "ficha": 12}, "total": 52},
        "tabelas_incompletas": []}


def _arvore(agenda: list[dict], comps: dict[int, list[dict]], fichas: dict[int, dict] | None = None) -> dict:
    f = {"agenda.json": json.dumps({"jogos": agenda}, ensure_ascii=False),
         "meta.json": json.dumps(META, ensure_ascii=False, indent=1),
         "competitions.json": json.dumps({"temporada_id": 5, "competicoes": []}, ensure_ascii=False)}
    for c, jogos in comps.items():
        f[f"comp/{c}.json"] = json.dumps(_comp(c, jogos), ensure_ascii=False, indent=1)
    for i, d in (fichas or {}).items():
        f[f"match/{i}.json"] = json.dumps(d, ensure_ascii=False, indent=1)
    return f


SENIORES = "apl-ficha-seniores-terminado.html"
POR_DISPUTAR = "apl-ficha-por-disputar.html"
A_DECORRER = [["<b>Jogo Terminado</b>", "<b>2ª Parte (13:26)</b>"], ["<b>2 - 6</b>", "<b>2 - 5</b>"]]
INTERVALO = [["<b>Jogo Terminado</b>", "<b>Intervalo</b>"], ["<b>2 - 6</b>", "<b>1 - 3</b>"]]

J1 = _jogo_agenda(1001, "18:00", "FSE/AJ SALESIANA", "GRF MURCHES")
J2 = _jogo_agenda(1002, "19:00", "CD MAFRA", "HC TURQUEL")
#: um jogo da mesma prova mais tarde no dia: com ele por jogar, a prova não fecha nesta volta (o
#: fecho, com o pedido da tabela, é do contentor)
J3 = _jogo_agenda(1004, "21:00", "SL BENFICA", "SPORTING CP")


def correr(antes: dict, paginas: dict, agora: str, ronda: int = 1, so: list[int] | None = None) -> dict:
    """O `cli aovivo` verdadeiro sobre a árvore `antes`. Devolve o que mudou e as linhas."""
    with tempfile.TemporaryDirectory() as t:
        destino = pathlib.Path(t)
        (destino / "match").mkdir()             # existe sempre numa árvore publicada
        for k, v in antes.items():
            (destino / k).parent.mkdir(parents=True, exist_ok=True)
            (destino / k).write_text(v)
        instante = datetime.fromisoformat(agora).astimezone(LISBOA)
        saida = io.StringIO()
        with contextlib.ExitStack() as repor:
            # o `meta.json` leva a hora do relógio, e não a do `_agora`: fixa-se também, senão cada
            # corrida dava um ficheiro diferente
            relogio = type("Relogio", (datetime,), {"now": classmethod(lambda c, tz=None: instante.astimezone(tz))})
            for nome, valor in (("Fonte", lambda *a, **k: FonteFalsa(paginas)), ("_agora", lambda: instante),
                                ("datetime", relogio)):
                repor.callback(setattr, cli, nome, getattr(cli, nome))
                setattr(cli, nome, valor)
            with contextlib.redirect_stdout(saida), contextlib.redirect_stderr(io.StringIO()):
                codigo = cli.main(["aovivo", "--tenant", "aplisboa", "--destino", str(destino),
                                   "--ronda", str(ronda), "--intervalo", "0", "--id-temp", "5",
                                   *(["--so-jogos", ",".join(map(str, so))] if so else [])])
        depois = {}
        for f in sorted(destino.rglob("*.json")):
            k = f.relative_to(destino).as_posix()
            if k.startswith(DO_OBJECTO) and antes.get(k) != (texto := f.read_text()):
                depois[k] = texto
        linhas = dict(l.split("=", 1) for l in saida.getvalue().splitlines() if "=" in l)
        return {"codigo": codigo, "depois": depois, "linhas": linhas}


def _depois(caso: dict) -> dict:
    """A árvore depois de um caso já corrido — para encadear o seguinte."""
    return {**caso["antes"], **caso["depois"]}


def casos() -> dict[str, dict]:
    feitos: dict[str, dict] = {}

    def caso(nome, descricao, antes, paginas, agora, **k):
        r = correr(antes, paginas, agora, **k)
        assert r["codigo"] == 0, f"{nome}: o aovivo saiu com {r['codigo']}"
        feitos[nome] = {"descricao": descricao, "agora": agora, "opcoes": {"ronda": k.get("ronda", 1),
                        "so_jogos": k.get("so")}, "paginas": paginas, "antes": antes, **r}
        return feitos[nome]

    um = caso("01-primeira-ficha",
              "Um jogo a decorrer sem ficha guardada, e outro por começar daqui a 20 min: as duas "
              "fichas escrevem-se, a agenda e o calendário ficam com o resultado e a marca.",
              _arvore([J1, J2], {50: [J1, J2]}),
              {"1001": {"amostra": SENIORES, "trocas": A_DECORRER}, "1002": {"amostra": POR_DISPUTAR}},
              "2026-09-19T18:40:00+01:00")
    caso("02-nada-mudou",
         "A volta seguinte com as mesmas fichas: nada se escreve, nem o meta.",
         _depois(um), {"1001": {"amostra": SENIORES, "trocas": A_DECORRER}, "1002": {"amostra": POR_DISPUTAR}},
         "2026-09-19T18:40:30+01:00", ronda=2)
    golo = caso("03-golo",
                "Um golo: muda a ficha, o resultado da agenda e o do calendário.",
                _depois(um), {"1001": {"amostra": SENIORES, "trocas": [A_DECORRER[0]]},
                              "1002": {"amostra": POR_DISPUTAR}},
                "2026-09-19T18:41:00+01:00", ronda=3)
    caso("04-intervalo",
         "Ao intervalo: período sem relógio, e a marca de a decorrer continua acesa.",
         _depois(um), {"1001": {"amostra": SENIORES, "trocas": INTERVALO}, "1002": {"amostra": POR_DISPUTAR}},
         "2026-09-19T18:41:00+01:00", ronda=3)
    caso("05-terminou",
         "O apito final: a marca apaga-se na agenda e no calendário. A tabela e os marcadores "
         "ficam para o contentor.",
         _depois(golo), {"1001": {"amostra": SENIORES}, "1002": {"amostra": POR_DISPUTAR}},
         "2026-09-19T19:50:00+01:00", ronda=4)
    caso("06-a-fonte-em-baixo",
         "A primeira ficha dá tempo esgotado: a volta não pede mais nada à APL e os dois ficam por ler.",
         _depois(um), {"1001": {"falha": "rede"}, "1002": {"amostra": POR_DISPUTAR}},
         "2026-09-19T18:42:00+01:00", ronda=11)
    caso("07-uma-ficha-falha",
         "A primeira ficha dá 404: só ela fica por ler, e a segunda trata-se.",
         _depois(um), {"1001": {"falha": 404}, "1002": {"amostra": POR_DISPUTAR, "trocas": []}},
         "2026-09-19T19:01:00+01:00", ronda=6)
    caso("08-ficha-de-outro-dia",
         "O jogo é hoje e a APL ainda serve a ficha de quando ele estava marcado: nada se escreve.",
         _arvore([{**J1, "data": "2026-09-26"}], {50: [{**J1, "data": "2026-09-26"}]}),
         {"1001": {"amostra": SENIORES}}, "2026-09-26T18:30:00+01:00")
    caso("09-antes-do-apito-fora-de-vez",
         "Um jogo por começar daqui a 20 min, já com ficha guardada, numa volta que não é a de 5 em "
         "5 min: não se pede, e conta como a decorrer.",
         # a volta 6, e não outra: com a cadência de 10 em 10 não se pede, com 5 em 5 pedia-se —
         # é o que prende o `PREJOGO_CADA` dos dois lados
         _depois(um), {"1002": {"amostra": POR_DISPUTAR}}, "2026-09-19T18:40:00+01:00",
         ronda=6, so=[1002])
    caso("10-atrasado",
         "Um jogo das 13:00 sem resultado às 18:40, fora da janela de 3 h: a recolha dos atrasados "
         "pede-o na volta de 5 em 5 min.",
         _arvore([_jogo_agenda(1003, "13:00", "FSE/AJ SALESIANA", "GRF MURCHES"), J3],
                 {50: [_jogo_agenda(1003, "13:00", "FSE/AJ SALESIANA", "GRF MURCHES"), J3]}),
         {"1003": {"amostra": SENIORES}}, "2026-09-19T18:40:00+01:00", ronda=11)
    mer = {**json.loads(_depois(golo)["match/1001.json"]), "merito": {"casa": 3, "fora": 1}, "em_pista": []}
    caso("11-merito-fica",
         "O Mérito e a grelha que a ronda completa escreveu ficam, mesmo com a ficha a mudar.",
         _arvore([J1, J3], {50: [J1, J3]}, {1001: mer}),
         {"1001": {"amostra": SENIORES}}, "2026-09-19T19:50:00+01:00", ronda=4)
    caso("12-so-os-escolhidos",
         "O piloto do DEV com --so-jogos: só o jogo escolhido se pede.",
         _arvore([J1, J2], {50: [J1, J2]}),
         {"1001": {"amostra": SENIORES, "trocas": A_DECORRER}, "1002": {"amostra": POR_DISPUTAR}},
         "2026-09-19T18:40:00+01:00", so=[1001])
    return feitos


def main() -> None:
    ESPERADAS.mkdir(parents=True, exist_ok=True)
    for f in ESPERADAS.glob("*.json"):
        f.unlink()
    feitos = casos()
    for nome, d in feitos.items():
        (ESPERADAS / f"{nome}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(feitos)} voltas em {ESPERADAS}")


if __name__ == "__main__":
    main()
