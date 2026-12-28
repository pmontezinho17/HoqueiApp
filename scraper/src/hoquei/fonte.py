"""Cliente HTTP para a plataforma Assys Software.

Responsabilidades: ser educado com um servidor pequeno (IIS num Plesk partilhado),
identificar-se, e resolver a inconsistência de encoding entre endpoints.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

from . import agente

# O contacto é o site e não o repositório, desde 10/12/2026: ver `agente.py` para o porquê.
UA = agente.ua("hoqueiAPP/0.1")
BASE = "https://{tenant}.assyssoftware.es/intranet/web/"

# id_modal=1 é hóquei em patins. Outros valores são artística, velocidade, etc.
MODALIDADE_HOQUEI = 1


@dataclass(frozen=True)
class Resposta:
    url: str
    html: str
    bruto: bytes


#: As respostas em que vale a pena tentar outra vez: o servidor a pedir que se abrande (429)
#: e os erros passageiros do lado dele. Um 4xx qualquer é definitivo, e repeti-lo é só custo.
REPETIR = {429, 500, 502, 503, 504}

#: Acima disto, um `Retry-After` faz desistir do pedido em vez de esperar: uma ronda ao vivo
#: tem 30 s, e prendê-la minutos por um pedido atrasa todos os outros jogos.
ESPERA_MAXIMA = 60


def _segundos_de_espera(valor: str | None) -> float | None:
    """O `Retry-After` em segundos, ou `None`. A forma em data HTTP também é válida na norma,
    mas um IIS manda segundos; uma data que não se lê conta como "não disse"."""
    if not valor:
        return None
    try:
        return max(0.0, float(valor.strip()))
    except ValueError:
        return None


class Fonte:
    """Um pedido de cada vez, com intervalo mínimo garantido entre pedidos.

    O intervalo é deliberadamente conservador: a fonte é o servidor de uma federação,
    não uma API pensada para tráfego automatizado.
    """

    #: Pedidos feitos à fonte, **incluindo retentativas**, e quantos falharam de vez.
    #:
    #: Existe porque a regra do projecto manda contar o custo antes de acrescentar pedidos, e
    #: até 08/10/2026 esse custo era estimado em comentários ("~75 por corrida") e nunca
    #: medido. Uma retentativa conta como pedido: do lado do servidor da federação é
    #: exactamente isso que ela é.
    #:
    #: Vive no objecto e não num global porque cada comando abre a sua `Fonte` e o que
    #: interessa é o custo daquela ronda.

    def __init__(self, tenant: str, intervalo: float = 1.0, tentativas: int = 3,
                 timeout: float = 30.0):
        self.tenant = tenant
        self.intervalo = intervalo
        self.tentativas = tentativas
        self.pedidos = 0
        self.falhados = 0
        #: pedidos por tipo de página: `competiciones`, `calendario`, `clasificacion`, `ficha`
        self.por_tipo: dict[str, int] = {}
        self._ultimo = 0.0
        self._cliente = httpx.Client(
            base_url=BASE.format(tenant=tenant),
            headers={"User-Agent": UA},
            timeout=timeout,
            follow_redirects=True,
        )

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._cliente.close()
        # **Aqui, e não no fim de cada comando**: todos os comandos abrem a fonte com `with`,
        # e o `__exit__` corre também quando a ronda rebenta a meio — os pedidos que ela já
        # fez contam na mesma, porque do lado da APL foram feitos. Ver `registo.py`.
        from .registo import registar
        registar(self.por_tipo, self.falhados, tenant=self.tenant)

    def _esperar(self) -> None:
        falta = self.intervalo - (time.monotonic() - self._ultimo)
        if falta > 0:
            time.sleep(falta)
        self._ultimo = time.monotonic()

    def _obter(self, caminho: str, params: dict | None = None,
               tipo: str = "outro") -> Resposta:
        """Um pedido, repetido **só** quando repetir pode dar outra resposta.

        Até 29/11/2026 repetia-se tudo: um `except Exception` apanhava o `raise_for_status()`,
        e um 404 — uma página que não existe, e que não vai passar a existir daqui a um
        segundo — custava três pedidos ao servidor da associação, com pausas de 1, 2 e 4 s, a
        última depois da última tentativa, sem servir para nada. Um 429, que é o servidor a
        pedir que se abrande, era tratado como uma falha qualquer, e o `Retry-After` dele
        ignorado. Apontado pela auditoria externa desse dia (T14 em `docs/03-backlog.md`).
        Toca na postura com a fonte, e por isso não esperou pela reestruturação.

        Repete-se o que é passageiro: a rede (`TransportError`) e as respostas de
        `REPETIR`. Um 429 com `Retry-After` espera o que o servidor pede; se pedir mais do que
        `ESPERA_MAXIMA`, desiste-se deste pedido em vez de prender a ronda — é a forma de
        respeitar o pedido sem parar tudo. A pausa entre tentativas continua a ser 1, 2, … s,
        e já não há pausa depois da última.
        """
        erro: Exception | None = None
        for tentativa in range(self.tentativas):
            self._esperar()
            self.pedidos += 1
            self.por_tipo[tipo] = self.por_tipo.get(tipo, 0) + 1
            pausa = 2**tentativa
            try:
                r = self._cliente.get(caminho, params=params)
            except httpx.TransportError as e:  # rede instável, tempo esgotado
                erro = e
            else:
                if r.status_code < 400:
                    return Resposta(url=str(r.url), html=descodificar(caminho, r.content),
                                    bruto=r.content)
                erro = httpx.HTTPStatusError(f"HTTP {r.status_code}", request=r.request, response=r)
                if r.status_code not in REPETIR:
                    break
                pedida = _segundos_de_espera(r.headers.get("Retry-After"))
                if pedida is not None:
                    if pedida > ESPERA_MAXIMA:
                        break
                    pausa = max(pausa, pedida)
            if tentativa + 1 < self.tentativas:
                time.sleep(pausa)
        self.falhados += 1
        raise RuntimeError(f"falhou: {caminho} {params} ({erro})") from erro

    # --- endpoints -------------------------------------------------------

    def seccao(self, seccion: str, **params) -> Resposta:
        """Páginas `?seccion=...`. Atenção: uma secção desconhecida devolve 200 com a
        lista de competições (fallback silencioso), por isso o 200 não prova nada."""
        return self._obter("", {"seccion": seccion, "id_modal": MODALIDADE_HOQUEI, **params},
                           tipo=seccion)

    def jogo(self, id_jogo: int) -> Resposta:
        """Ficha de jogo. Usar sempre partido.asp — o partido2.asp é um alias que só
        existe nalguns tenants (404 na FPP)."""
        return self._obter("partido.asp", {"id": id_jogo}, tipo="ficha")


def a_fonte_esta_mal(erro: BaseException) -> bool:
    """A falha é da fonte inteira (rede, tempo esgotado, 429, 5xx) e não só desta página? Com a
    fonte mal, pedir as páginas seguintes da mesma volta é só acrescentar carga a um servidor que
    já não responde."""
    causa = erro.__cause__ or erro
    if isinstance(causa, httpx.TransportError):
        return True
    return isinstance(causa, httpx.HTTPStatusError) and causa.response.status_code in REPETIR


def descodificar(caminho: str, bruto: bytes) -> str:
    """A fonte mistura encodings: as páginas `?seccion=` vêm em UTF-8 e o `partido.asp`
    vem em Windows-1252. Sem isto, "PAÇO ARCOS" chega partido."""
    codec = "cp1252" if "partido" in caminho else "utf-8"
    return bruto.decode(codec, errors="replace")
