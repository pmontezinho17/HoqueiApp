"""**O ensaio de avarias: o ciclo ao vivo verdadeiro, com uma APL simulada e avarias marcadas.**

Nasceu a 20/12/2026, depois do sábado 19/12 em que 13 dos 19 jogos ficaram 12 a 21 min sem
actualizações. O DEV validava código diferente do de produção, e nada provava o que acontece
quando alguma coisa avaria a meio de um jogo. Decisão do dono nesse dia: a entrega de segunda
espera por este ensaio.

O que corre é o de sempre — o Durable Object do Worker, o despertador e o vigia, o contentor, o
`contentor.aovivo` e o `cli aovivo` — numa **segunda instância** do objecto do DEV
(`ensaio-avarias`), com o seu contentor, e por isso ao lado dos jogos que o DEV esteja a seguir.
Só três coisas mudam, e mudam aqui:

* **a APL é simulada** (`FonteSimulada`): as fichas dos jogos do ensaio evoluem com o relógio de
  parede — por começar, 1ª parte, intervalo, 2ª parte, terminado —, o relógio do jogo muda a
  cada leitura, e por isso cada volta que lê um jogo escreve-o. As outras páginas são as gravadas
  em `data-samples/paginas/`. **Zero pedidos à APL**, e não é promessa: o `_vedar_a_apl` recusa
  qualquer pedido ao anfitrião dela;
* **o balde tem outro prefixo** (`BaldeDoEnsaio`): tudo fica debaixo de `ensaio-avarias/`, que
  a Function do site de testes não serve. O arquivo de partida é o do DEV, lido e nunca escrito;
* **as avarias**, marcadas em minutos desde o início: uma ficha que não vem, uma ficha lenta, a
  APL em baixo, o R2 a recusar, o processo morto, o ciclo encravado. As da plataforma — o
  contentor destruído e o objecto reiniciado — pede-as o `scripts/ensaio_avarias.py` ao Worker.

O veredicto não é daqui: é o `veredictoDoEnsaio` do Worker, que mede o buraco de cada jogo a
partir dos avisos de cada volta (`lidos`, `por_ler`, `por_enviar`).
"""
from __future__ import annotations

import json
import os
import pathlib
import signal
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx

from .fonte import Fonte, Resposta, descodificar
from .modelos import FichaJogo

PREFIXO_BALDE = "ensaio-avarias/"
LISBOA = ZoneInfo("Europe/Lisbon")
PAGINAS = pathlib.Path(__file__).resolve().parents[3] / "data-samples" / "paginas"
GRAVADAS = {
    "competiciones": "apl-competicoes-t5.html",
    "calendario": "apl-calendario-432.html",
    "clasificacion": "apl-classificacao-432.html",
    "agenda": "apl-agenda-2026-12-16.html",
}
#: o anfitrião da APL (`fonte.BASE`): nenhum pedido do ensaio pode lá chegar
ANFITRIAO_DA_APL = "assyssoftware.es"
#: as avarias que o contentor faz a si próprio; as outras (`destruir`, `reiniciar`) são da plataforma
DO_CONTENTOR = {"ficha_erro", "ficha_lenta", "apl_em_baixo", "r2_falha", "morrer", "encravar"}


def config_do_ambiente() -> dict | None:
    bruto = os.environ.get("ENSAIO_AVARIAS")
    return json.loads(bruto) if bruto else None


def _t(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def activas(config: dict, agora: datetime, tipo: str) -> list[dict]:
    """As avarias deste tipo cuja janela [de, ate) contém `agora` (minutos desde `t0`)."""
    t0 = _t(config["t0"])
    fora = []
    for a in config.get("avarias", []):
        if a.get("tipo") != tipo:
            continue
        de = t0 + timedelta(minutes=a["de_min"])
        ate = t0 + timedelta(minutes=a.get("ate_min", a["de_min"] + 1))
        if de <= agora < ate:
            fora.append(a)
    return fora


# ─── o jogo simulado ──────────────────────────────────────────────────────────────────────────

def estado_do_jogo(jogo: dict, agora: datetime) -> dict:
    """O que a ficha diz num instante: metade do jogo para cada parte, o último minuto da 1ª
    é o intervalo. Golos certos no tempo (casa de 4 em 4 min, fora de 6 em 6), para dois
    ambientes que leiam ao mesmo tempo verem o mesmo resultado."""
    inicio, dur = _t(jogo["inicio"]), float(jogo.get("duracao_min", 30))
    passou = (agora - inicio).total_seconds() / 60
    if passou < 0:
        return {"estado": None, "situacao": "Jogo sem começar", "periodo": None, "relogio": None,
                "golos": (0, 0)}
    jogado = min(passou, dur)
    golos = (int(jogado // 4), int(jogado // 6))
    if passou >= dur:
        return {"estado": "Jogo Terminado", "situacao": "Jogo Terminado", "periodo": None,
                "relogio": None, "golos": golos}
    meia = dur / 2
    if meia - 1 <= passou < meia:
        return {"estado": None, "situacao": "Intervalo", "periodo": "Intervalo", "relogio": None,
                "golos": golos}
    parte, fim = ("1ª Parte", meia - 1) if passou < meia else ("2ª Parte", dur)
    falta = max(0, int((fim - passou) * 60))
    relogio = f"{falta // 60}:{falta % 60:02d}"
    return {"estado": None, "situacao": f"{parte} ({relogio})", "periodo": parte,
            "relogio": relogio, "golos": golos}


def ficha_simulada(html: str, id_jogo: int) -> FichaJogo:
    """O `cli.ficha` do ensaio: a página simulada já é o estado, em JSON."""
    e = json.loads(html)
    gc, gf = e["golos"]
    # sem equipas, "", como a ficha verdadeira de um jogo sem convocatória: o ciclo põe-lhe os nomes do
    # calendário (`cli._nomes_do_calendario`). Era "CASA" e "FORA", e no site do ensaio (23/12/2026)
    # a ficha de cada jogo dizia "CASA 3 – 2 FORA"
    return FichaJogo(id=id_jogo, competicao=e.get("prova"), casa=e.get("casa") or "",
                     fora=e.get("fora") or "", golos_casa=gc, golos_fora=gf,
                     estado=e["estado"], data=datetime.fromisoformat(e["data"]).date(),
                     hora=None, recinto=None, situacao=e["situacao"], periodo=e["periodo"],
                     relogio=e["relogio"])


def _erro(tipo: str, url: str) -> RuntimeError:
    """O erro como a `Fonte` verdadeira o levanta: um `RuntimeError` com a causa do `httpx`."""
    pedido = httpx.Request("GET", url)
    if tipo == "ficha_erro":
        # um 404, e não um 500: um 5xx diz que a APL inteira está mal, e a volta salta o resto
        # (`fonte.a_fonte_esta_mal`); esta avaria é a de **uma** ficha que não vem
        causa: Exception = httpx.HTTPStatusError("HTTP 404", request=pedido,
                                                 response=httpx.Response(404, request=pedido))
    elif tipo == "ficha_lenta":
        causa = httpx.ReadTimeout("simulado: a ficha não respondeu a tempo", request=pedido)
    else:
        causa = httpx.ConnectError("simulado: a APL não responde", request=pedido)
    e = RuntimeError(f"falhou: {url} ({causa})")
    e.__cause__ = causa
    return e


def fonte_simulada(config: dict, balde, *, agora=lambda: datetime.now(timezone.utc),
                   dormir=time.sleep, matar=lambda: os.kill(os.getpid(), signal.SIGKILL)):
    """A classe `Fonte` do ensaio, fechada sobre a configuração e o balde (para as marcas de
    "já feita" das avarias que só acontecem uma vez, que sobrevivem ao processo morto)."""
    jogos = {int(j["id"]): j for j in config["jogos"]}

    def uma_vez(a: dict) -> bool:
        """Verdadeiro na primeira vez, em qualquer processo: a marca fica no balde."""
        marca = f"feitas/{a['nome']}"
        if balde.obter(marca) is not None:
            return False
        balde.por(marca, agora().isoformat().encode(), "text/plain")
        return True

    class FonteSimulada(Fonte):
        def __exit__(self, *_):
            # sem o `registar` da `Fonte`: os pedidos simulados não entram na consola
            self._cliente.close()

        def _obter(self, caminho: str, params: dict | None = None, tipo: str = "outro") -> Resposta:
            self._esperar()
            self.pedidos += 1
            self.por_tipo[tipo] = self.por_tipo.get(tipo, 0) + 1
            url = f"ensaio:{caminho}?{json.dumps(params or {}, sort_keys=True)}"
            t = agora()
            for a in activas(config, t, "morrer"):
                if uma_vez(a):
                    matar()
            for a in activas(config, t, "encravar"):
                if uma_vez(a):
                    dormir(float(a.get("segundos", 400)))
            if activas(config, t, "apl_em_baixo"):
                self.falhados += 1
                raise _erro("apl_em_baixo", url)
            if tipo == "ficha":
                id_jogo = int((params or {}).get("id", 0))
                for nome in ("ficha_erro", "ficha_lenta"):
                    if any(int(a.get("jogo", 0)) == id_jogo for a in activas(config, t, nome)):
                        if nome == "ficha_lenta":
                            # o tempo que a `Fonte` verdadeira espera antes de desistir
                            dormir(self._cliente.timeout.read or 10)
                        self.falhados += 1
                        raise _erro(nome, url)
                j = jogos.get(id_jogo)
                if j is None:
                    raise _erro("ficha_erro", url)
                e = estado_do_jogo(j, t)
                html = json.dumps({**e, "data": _t(j["inicio"]).astimezone(LISBOA).date().isoformat(),
                                   "casa": j.get("casa"), "fora": j.get("fora")}, ensure_ascii=False)
                return Resposta(url=url, html=html, bruto=html.encode())
            nome = GRAVADAS.get(tipo)
            if nome is None:
                raise _erro("ficha_erro", url)
            bruto = (PAGINAS / nome).read_bytes()
            return Resposta(url=url, html=descodificar(caminho, bruto), bruto=bruto)

    return FonteSimulada


# ─── o balde ──────────────────────────────────────────────────────────────────────────────────

def prefixo_do_ensaio(config: dict) -> str:
    """**Cada ensaio no seu prefixo** (20/12/2026): o segundo ensaio do dia encontrava o arquivo do
    primeiro ("já semeado", com os jogos acabados) e as marcas `feitas/` das avarias de uma vez, e
    o processo morto e o encravamento nunca aconteciam."""
    return f"{PREFIXO_BALDE}{str(config['t0'])[:16].replace(':', '')}/"


class BaldeDoEnsaio:
    """O balde do DEV com tudo debaixo do prefixo deste ensaio, e o R2 a recusar quando a
    configuração o manda (`r2_falha`, para as chaves que acabam em `chave`)."""

    def __init__(self, balde, config: dict, *, agora=lambda: datetime.now(timezone.utc)):
        self._b, self._config, self._agora = balde, config, agora
        self._p = prefixo_do_ensaio(config)

    def por(self, chave: str, corpo: bytes, tipo: str) -> None:
        for a in activas(self._config, self._agora(), "r2_falha"):
            if chave.endswith(a.get("chave", "")):
                raise RuntimeError(f"PUT {chave}: 500 simulado pelo ensaio ({a['nome']})")
        self._b.por(self._p + chave, corpo, tipo)

    def obter(self, chave: str) -> bytes | None:
        return self._b.obter(self._p + chave)

    def apagar(self, chave: str) -> None:
        self._b.apagar(self._p + chave)

    def etiquetas(self, prefixo: str) -> dict[str, str]:
        n = len(self._p)
        return {k[n:]: v for k, v in self._b.etiquetas(self._p + prefixo).items()}


def semear(balde_real, balde_ensaio: BaldeDoEnsaio, config: dict, *, estado: str, prefixo: str,
           abrir, fechar) -> str:
    """O arquivo de partida do ensaio: o do DEV, **lido e nunca escrito**, com os jogos do ensaio
    marcados para hoje às horas da configuração e sem ficha nem resultado. Só se o ensaio ainda
    não tiver o seu — um contentor relançado a meio continua do que o anterior deixou."""
    if balde_ensaio.obter(estado) is not None:
        return "já semeado"
    original = balde_real.obter(estado)
    if original is None:
        raise RuntimeError(f"o balde do DEV não tem {estado}: nada de onde partir")
    with tempfile.TemporaryDirectory() as tmp:
        raiz = pathlib.Path(tmp)
        abrir(original, raiz)
        destino = raiz / prefixo
        f = destino / "agenda.json"
        agenda = json.loads(f.read_text())
        ids = {int(j["id"]): j for j in config["jogos"]}
        marcados = 0
        for j in agenda["jogos"]:
            c = ids.get(j.get("id"))
            if c is None:
                continue
            inicio = _t(c["inicio"]).astimezone(LISBOA)
            j.update(data=inicio.date().isoformat(), hora=inicio.strftime("%H:%M"), gc=None, gf=None)
            for k in ("ao_vivo", "fase", "minuto"):
                j.pop(k, None)
            marcados += 1
        if marcados != len(ids):
            raise RuntimeError(f"só {marcados} de {len(ids)} jogos do ensaio estão na agenda do DEV")
        f.write_text(json.dumps(agenda, ensure_ascii=False))
        # o calendário das provas com a mesma hora e sem resultado (23/12/2026, `semearCalendario` no
        # `ensaio.js`): sem isto o fecho reescrevia a página da prova com os jogos de hoje na data
        # verdadeira deles, e o site do ensaio mostrava-os a 9/01 com o resultado ao vivo
        for c in sorted((destino / "comp").glob("*.json")) if (destino / "comp").is_dir() else []:
            comp = json.loads(c.read_text())
            tocou = False
            for j in comp.get("jogos") or []:
                cj = ids.get(j.get("id"))
                if cj is None:
                    continue
                inicio = _t(cj["inicio"]).astimezone(LISBOA)
                j.update(data=inicio.date().isoformat(), hora=inicio.strftime("%H:%M:00"),
                         golos_casa=None, golos_fora=None, ao_vivo=False)
                tocou = True
            if tocou:
                c.write_text(json.dumps(comp, ensure_ascii=False, indent=1))
        for i in ids:                           # cada jogo do ensaio começa sem ficha
            (destino / "match" / f"{i}.json").unlink(missing_ok=True)
        balde_ensaio.por(estado, fechar(raiz), "application/gzip")
    return f"semeado com {marcados} jogos"


def _vedar_a_apl() -> None:
    """Qualquer pedido ao anfitrião da APL rebenta. O R2 e o Worker continuam abertos."""
    original = httpx.HTTPTransport.handle_request

    def so_fora_da_apl(self, request):
        if request.url.host.endswith(ANFITRIAO_DA_APL):
            raise RuntimeError(f"o ensaio não pede nada à APL: {request.url}")
        return original(self, request)
    httpx.HTTPTransport.handle_request = so_fora_da_apl  # type: ignore[method-assign]


def preparar(cli, balde_real, config: dict, *, estado: str, prefixo: str, abrir, fechar):
    """Troca a fonte, o leitor da ficha e o balde pelos do ensaio. Devolve o balde a usar."""
    _vedar_a_apl()
    balde = BaldeDoEnsaio(balde_real, config)
    print(f"ensaio de avarias: {semear(balde_real, balde, config, estado=estado, prefixo=prefixo, abrir=abrir, fechar=fechar)}",
          file=sys.stderr)
    cli.Fonte = fonte_simulada(config, balde)
    cli.ficha = ficha_simulada
    return balde
