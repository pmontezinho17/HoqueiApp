"""Enviar para o R2 só os ficheiros de dados que mudaram — fase 1 de "GitHub só código".

    # antes de mexer nos dados: a impressão digital de cada ficheiro
    uv run python -m hoquei.r2 retrato --raiz ../web/static --prefixo v1/aplisboa/2026-27 \\
        --saida /tmp/antes.json
    # depois: envia os que mudaram ou nasceram desde o retrato
    uv run python -m hoquei.r2 enviar --raiz ../web/static --prefixo v1/aplisboa/2026-27 \\
        --desde /tmp/antes.json
    # a primeira vez, ou para reparar: compara com o que o R2 tem e envia a diferença
    uv run python -m hoquei.r2 enviar --raiz ../web/static --prefixo v1/aplisboa/2026-27 --tudo

## Porque é que isto existe

Até 30/11/2026 os dados iam dentro de cada publicação do Pages, e cada publicação leva a árvore
inteira de quem publica. Dois publicadores — a ronda e o ciclo ao vivo — tinham árvores diferentes
e apagavam-se um ao outro: a 29/11 o merge de seis PRs pôs no ar, duas vezes, os resultados de hora
e meia antes. E um golo custava ~17 s de publicação dentro de uma volta de 30 s.

**Cada escritor envia só o que ele próprio mudou**, e é por isso que o modo normal é o `--desde`
e não o `--tudo`. Comparar com o R2 diria "este ficheiro é diferente" também quando o R2 tem uma
versão **mais nova** — a do ciclo ao vivo, escrita há dez segundos — e o escritor mais lento
punha a dele por cima. Comparar com o retrato que o próprio escritor tirou antes de trabalhar só
apanha o que ele fez.

## Como fala com o R2

Pela API compatível com S3 do R2, assinada à mão (AWS Signature V4, `region=auto`), com o `httpx`
que o raspador já usa: uma dependência a menos para manter, e a assinatura tem teste com o exemplo
publicado pela AWS. As credenciais são uma chave do R2 limitada aos baldes de dados, criada pelo
dono no painel:

- `R2_CONTA` — o id da conta Cloudflare;
- `R2_CHAVE_ID`, `R2_CHAVE_SEGREDO` — a chave S3 do R2;
- `R2_BALDE` — `ok4sticks-dados` em produção, `ok4sticks-dados-testes` no site de testes.

**Não pede nada a nenhuma fonte.** Só escreve no nosso balde.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import hmac
import json
import os
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import httpx

TIPOS = {".json": "application/json; charset=utf-8", ".ics": "text/calendar; charset=utf-8"}
VAZIO = hashlib.sha256(b"").hexdigest()
#: oito envios ao mesmo tempo: a primeira carga são ~2 100 ficheiros, e um a um levava minutos
EM_PARALELO = 8
TENTATIVAS = 3


# ─── a assinatura ─────────────────────────────────────────────────────────────────────────────

def _hmac(chave: bytes, texto: str) -> bytes:
    return hmac.new(chave, texto.encode(), hashlib.sha256).digest()


def canonica_da_consulta(consulta: dict[str, str]) -> str:
    return "&".join(f"{quote(k, safe='-_.~')}={quote(v, safe='-_.~')}"
                    for k, v in sorted(consulta.items()))


def assinar(metodo: str, anfitriao: str, caminho: str, consulta: dict[str, str],
            cabecalhos: dict[str, str], corpo_sha256: str, quando: dt.datetime, *,
            chave_id: str, segredo: str, regiao: str = "auto", servico: str = "s3") -> str:
    """O cabeçalho `Authorization` da AWS Signature V4 — função pura, para ter teste.

    `caminho` já vem codificado; `cabecalhos` são os que se assinam, além do `host`.
    """
    data_hora = quando.strftime("%Y%m%dT%H%M%SZ")
    dia = quando.strftime("%Y%m%d")
    assinados = {"host": anfitriao, **{k.lower(): v.strip() for k, v in cabecalhos.items()}}
    nomes = sorted(assinados)
    canonica = "\n".join([
        metodo,
        caminho,
        canonica_da_consulta(consulta),
        "".join(f"{n}:{assinados[n]}\n" for n in nomes),
        ";".join(nomes),
        corpo_sha256,
    ])
    ambito = f"{dia}/{regiao}/{servico}/aws4_request"
    para_assinar = "\n".join(["AWS4-HMAC-SHA256", data_hora, ambito,
                              hashlib.sha256(canonica.encode()).hexdigest()])
    k = _hmac(f"AWS4{segredo}".encode(), dia)
    for parte in (regiao, servico, "aws4_request"):
        k = _hmac(k, parte)
    assinatura = hmac.new(k, para_assinar.encode(), hashlib.sha256).hexdigest()
    return (f"AWS4-HMAC-SHA256 Credential={chave_id}/{ambito}, "
            f"SignedHeaders={';'.join(nomes)}, Signature={assinatura}")


class Balde:
    """Um balde do R2, pela API S3. Só o que os escritores precisam: pôr, listar e ler um."""

    def __init__(self, conta: str, chave_id: str, segredo: str, balde: str,
                 cliente: httpx.Client | None = None):
        self.anfitriao = f"{conta}.r2.cloudflarestorage.com"
        self.balde = balde
        self._id, self._segredo = chave_id, segredo
        self._cliente = cliente or httpx.Client(timeout=30)

    def _pedir(self, metodo: str, chave: str = "", consulta: dict[str, str] | None = None,
               corpo: bytes = b"", tipo: str | None = None) -> httpx.Response:
        caminho = "/" + quote(self.balde) + ("/" + quote(chave, safe="/-_.~") if chave else "")
        consulta = consulta or {}
        sha = hashlib.sha256(corpo).hexdigest() if corpo else VAZIO
        agora = dt.datetime.now(dt.timezone.utc)
        cab = {"x-amz-content-sha256": sha, "x-amz-date": agora.strftime("%Y%m%dT%H%M%SZ")}
        cab["Authorization"] = assinar(metodo, self.anfitriao, caminho, consulta, cab, sha, agora,
                                       chave_id=self._id, segredo=self._segredo)
        if tipo:
            cab["Content-Type"] = tipo
        # a pergunta escreve-se à mão, com a mesma codificação da assinatura: o `httpx` codifica
        # `params` à maneira dele, e uma barra no `prefix` codificada de outra forma é uma
        # assinatura que não bate
        qs = canonica_da_consulta(consulta)
        url = f"https://{self.anfitriao}{caminho}" + (f"?{qs}" if qs else "")
        for tentativa in range(TENTATIVAS):
            try:
                r = self._cliente.request(metodo, url, content=corpo or None, headers=cab)
                if r.status_code < 500:
                    return r
            except httpx.TransportError:
                if tentativa == TENTATIVAS - 1:
                    raise
            # sem espera depois da última: dentro de uma volta de 30 s, 3 s a mais contam
            if tentativa < TENTATIVAS - 1:
                time.sleep(1 + tentativa)
        return r

    def por(self, chave: str, corpo: bytes, tipo: str) -> None:
        r = self._pedir("PUT", chave, corpo=corpo, tipo=tipo)
        if r.status_code != 200:
            raise RuntimeError(f"PUT {chave}: {r.status_code} {r.text[:200]}")

    def obter(self, chave: str) -> bytes | None:
        """O conteúdo de um objecto, ou `None` se não existir. Para o contentor ler o estado dos
        dados do site de testes (etapa 2c, 04/12/2026), que é um arquivo só."""
        r = self._pedir("GET", chave)
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise RuntimeError(f"GET {chave}: {r.status_code} {r.text[:200]}")
        return r.content

    def apagar(self, chave: str) -> None:
        r = self._pedir("DELETE", chave)
        if r.status_code not in (200, 204):
            raise RuntimeError(f"DELETE {chave}: {r.status_code} {r.text[:200]}")

    def etiquetas(self, prefixo: str) -> dict[str, str]:
        """Chave → md5 (o ETag de um objecto enviado de uma vez é o md5 do conteúdo)."""
        fora: dict[str, str] = {}
        seguinte = None
        while True:
            q = {"list-type": "2", "prefix": prefixo}
            if seguinte:
                q["continuation-token"] = seguinte
            r = self._pedir("GET", consulta=q)
            if r.status_code != 200:
                raise RuntimeError(f"listar {prefixo}: {r.status_code} {r.text[:200]}")
            ns = {"s": "http://s3.amazonaws.com/doc/2006-03-01/"}
            raiz = ET.fromstring(r.text)
            for c in raiz.findall("s:Contents", ns):
                fora[c.findtext("s:Key", "", ns)] = c.findtext("s:ETag", "", ns).strip('"')
            if raiz.findtext("s:IsTruncated", "false", ns) != "true":
                return fora
            seguinte = raiz.findtext("s:NextContinuationToken", "", ns)


# ─── o que mudou ──────────────────────────────────────────────────────────────────────────────

def retrato(raiz: Path, prefixo: str) -> dict[str, str]:
    """Chave (relativa a `raiz`) → md5, de cada ficheiro debaixo de `raiz/prefixo`."""
    base = raiz / prefixo
    if not base.exists():
        return {}
    return {p.relative_to(raiz).as_posix(): hashlib.md5(p.read_bytes()).hexdigest()
            for p in sorted(base.rglob("*")) if p.is_file() and p.suffix in TIPOS}


def a_enviar(agora: dict[str, str], antes: dict[str, str]) -> list[str]:
    """Os que nasceram ou mudaram — os apagados não se apagam no R2 (ver `main`)."""
    return sorted(k for k, md5 in agora.items() if antes.get(k) != md5)


def enviar(balde: Balde, raiz: Path, chaves: list[str]) -> list[str]:
    """Envia, em paralelo; devolve as que falharam."""
    def um(chave: str) -> str | None:
        try:
            balde.por(chave, (raiz / chave).read_bytes(), TIPOS[Path(chave).suffix])
            return None
        except Exception as e:                  # rede, credenciais, R2 — conta-se e segue
            print(f"  falhou {chave}: {e}", file=sys.stderr)
            return chave
    with ThreadPoolExecutor(EM_PARALELO) as ex:
        return [c for c in ex.map(um, chaves) if c]


def _balde_do_ambiente() -> Balde:
    falta = [v for v in ("R2_CONTA", "R2_CHAVE_ID", "R2_CHAVE_SEGREDO", "R2_BALDE")
             if not os.environ.get(v)]
    if falta:
        raise SystemExit(f"faltam as variáveis {', '.join(falta)} — nada enviado")
    return Balde(os.environ["R2_CONTA"], os.environ["R2_CHAVE_ID"],
                 os.environ["R2_CHAVE_SEGREDO"], os.environ["R2_BALDE"])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for nome in ("retrato", "enviar"):
        s = sub.add_parser(nome)
        s.add_argument("--raiz", required=True, help="a pasta de onde as chaves são relativas")
        s.add_argument("--prefixo", required=True, action="append",
                       help="v1/aplisboa/2026-27; pode repetir-se")
        if nome == "retrato":
            s.add_argument("--saida", required=True)
        else:
            g = s.add_mutually_exclusive_group(required=True)
            g.add_argument("--desde", help="o retrato tirado antes de mexer nos dados")
            g.add_argument("--tudo", action="store_true", help="compara com o que o R2 tem")
            s.add_argument("--apagar", action="store_true",
                           help="com --tudo: apaga do R2 o que não existe aqui (um escritor só)")
    a = p.parse_args(argv)
    raiz = Path(a.raiz)
    agora: dict[str, str] = {}
    for pref in a.prefixo:
        agora.update(retrato(raiz, pref))

    if a.cmd == "retrato":
        Path(a.saida).write_text(json.dumps(agora))
        print(f"retrato: {len(agora)} ficheiros", file=sys.stderr)
        return 0

    balde = _balde_do_ambiente()
    if a.tudo:
        antes: dict[str, str] = {}
        for pref in a.prefixo:
            antes.update(balde.etiquetas(pref))
    else:
        antes = json.loads(Path(a.desde).read_text())
    chaves = a_enviar(agora, antes)
    # **O que o próprio escritor apagou apaga-se no R2** (revisão de 30/11/2026): um `prejogo/` de
    # um jogo que saiu da agenda, ou o `.ics` de uma equipa que saiu da época, eram 404 no estático
    # e ficavam a ser servidos do balde. No `--desde` os sumidos são os que **este** escritor
    # tinha no retrato e já não tem — os dele. No `--tudo` são os que o balde tem a mais, que
    # podem ser de outro escritor, e por isso só com `--apagar`, onde há um escritor só.
    sumidos = sorted(set(antes) - set(agora))
    t0 = time.monotonic()
    falhadas = enviar(balde, raiz, chaves)
    apagados = 0
    if a.desde or a.apagar:
        for chave in sumidos:
            try:
                balde.apagar(chave)
                apagados += 1
            except Exception as e:
                print(f"  falhou apagar {chave}: {e}", file=sys.stderr)
                falhadas.append(chave)
    print(f"r2 {balde.balde}: {len(chaves)} a enviar, {apagados} apagados, {len(falhadas)} falharam, "
          f"em {time.monotonic() - t0:.1f}s")
    return 1 if falhadas else 0


if __name__ == "__main__":
    raise SystemExit(main())
