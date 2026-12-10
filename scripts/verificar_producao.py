#!/usr/bin/env python3
"""Confirma que o site publicado serve o que lhe mandámos — **depois** de publicar.

    python3 scripts/verificar_producao.py
    python3 scripts/verificar_producao.py --base https://testes.hoquei.pages.dev

Sai `0` se tudo passar e `1` se alguma coisa falhar, com a lista do que falhou no `stderr`.

## Porque é que isto existe, e porque é que os testes que já tínhamos não bastavam

A 12/10/2026 às 23:42 a ronda de fecho publicou. O log do `wrangler` diz, por extenso,
`Uploading Functions bundle`, `_headers` e `_redirects`. O alias daquela publicação servia as
três coisas. E o `hoquei.pages.dev` servia **só os ficheiros estáticos**, durante **18 horas**:

| | produção | o alias da mesma publicação |
|---|---|---|
| `/consola` | 404, 0 bytes | 200 |
| `/contar` | 404 | 204 |
| qualquer link directo de jogo | 404 | 200 |
| `meta.json` | `s-maxage=604800` | `max-age=20` |

O dono deu por ela pela consola. **A pior das três não era essa.** Sem o `_headers`, todo o
`/v1/*` passou a ser servido com a cache por omissão da Cloudflare: **sete dias** em vez dos
nossos 20 segundos. Naquele dia não havia jogos, por isso não se perdeu nada. Num sábado, os
resultados ao vivo ficavam congelados na borda durante uma semana — e ninguém daria por ela a
olhar para a app, porque a app mostrava números, só que os de antes.

**O CI não podia ter apanhado isto, e é esse o ponto.** Os 288 testes do raspador e os 294 da
app correram verdes no commit que produziu aquela publicação, e estavam certos: o código estava
bem, o build estava bem, o upload estava bem. O que falhou foi a Cloudflare a servir. A única
coisa que apanha esta classe de avaria é **pedir ao site publicado, depois de publicar**.

E nada no projecto o fazia. O `sonda.yml` (apagado a 24/11/2026) sondava o servidor da APL, não o nosso; a cadeia do
`vigia` e do `aviso` olha para o observador e para as Actions.

## Porque é que corre nos **dois** publicadores

Porque há dois, e é uma regra escrita do projecto: o `dados.yml` e o `scripts/aovivo.sh`. Um
teste só no `dados.yml` deixava de fora todas as publicações do ciclo ao vivo — que são as que
acontecem **durante os jogos**, exactamente quando esta avaria custa mais.

No ciclo ao vivo não corre a cada publicação: num dia de jogos houve 809 publicações (medido a
11/10/2026) e 809 × 5 pedidos ao nosso próprio CDN é ruído sem proveito. Corre na primeira e
depois a cada dez — ver o `aovivo.sh`.

## O que não faz

**Não reverte nada.** Quando isto falha, o site já está no ar e já está mal; o que se quer é um
aviso e não uma segunda publicação automática a adivinhar. Quem avisa é o `dados.yml`, pelo
registo com etiqueta `ronda` que já existe.

E **tenta três vezes antes de desistir**: um soluço de rede não pode pôr uma ronda vermelha.
"""
from __future__ import annotations

import argparse
import json
import re
import ssl
import pathlib
import sys
import time
import urllib.error
import urllib.request

PRODUCAO = "https://hoquei.pages.dev"
V1 = "/v1/aplisboa/2026-27"
#: A árvore das ligas nacionais (`docs/11-ligas-nacionais.md`): a mesma forma, outro sítio.
V1_FPP = "/v1/fpp/2026-27"
#: Onde está a cópia que esta publicação levou. Os dois publicadores correm a partir da raiz do
#: repositório, e é por ela que se sabe se a FPP foi no envio.
ARVORE_FPP = pathlib.Path(__file__).resolve().parent.parent / "web/static" / V1_FPP.lstrip("/")
# O contacto é o site e não o repositório, desde 10/12/2026 — ver `scraper/src/hoquei/agente.py`.
UA = "hoqueiAPP-verificacao (+https://hoquei.pages.dev)"

#: Três tentativas, com um segundo de intervalo. Um soluço de rede não é uma avaria do site, e
#: uma ronda vermelha por causa de um soluço ensina a ignorar rondas vermelhas.
TENTATIVAS = 3
ESPERA = 1.0


def _contexto_ssl() -> ssl.SSLContext:
    """O contexto de TLS, com as autoridades do sistema ou, se não as houver, as do `certifi`.

    Isto não é zelo: **sem ele esta ferramenta mente**. Corrido a 13/10/2026 com o
    `/usr/local/bin/python3`, as sete verificações falharam todas com
    `CERTIFICATE_VERIFY_FAILED` e o relatório dizia *"7 de 7 verificações falharam"* — produção
    estava perfeitamente bem. Medido a seguir: esse interpretador tem **zero** raízes no
    contexto por omissão (é a distribuição python.org, a que precisa do
    `Install Certificates.command`), e o `/usr/bin/python3` da mesma máquina tem 128. Qual
    deles corre depende do `PATH` de quem chama, e é por isso que isto passou despercebido até
    hoje. Uma verificação que grita "produção em baixo" quando o problema é o interpretador de
    quem a corre ensina a ignorá-la, que é exactamente o contrário do que ela existe para fazer.

    Nunca desliga a verificação do certificado. Ou há raízes, ou o pedido falha — e falhar
    aparece como *"não se conseguiu verificar"*, que já é uma frase diferente de *"está mal"*.
    """
    contexto = ssl.create_default_context()
    try:                                     # as raízes do sistema chegam? então é só isso.
        contexto.load_default_certs(ssl.Purpose.SERVER_AUTH)
        if contexto.get_ca_certs():
            return contexto
    except Exception:                        # pragma: no cover - depende da máquina
        pass
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:                      # pragma: no cover - depende da máquina
        return contexto


_SSL = _contexto_ssl()


def _pedir(url: str, metodo: str = "GET",
           corpo: bytes | None = None) -> tuple[int, dict[str, str], bytes]:
    cabecalhos = {"User-Agent": UA}
    if corpo is not None:
        cabecalhos["Content-Type"] = "application/json"
    pedido = urllib.request.Request(url, headers=cabecalhos, data=corpo, method=metodo)
    try:
        with urllib.request.urlopen(pedido, timeout=20, context=_SSL) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()


# --- as verificações, cada uma uma função que devolve o que está mal ou `None` -------------

def funcoes_vivas(base: str) -> str | None:
    """As Pages Functions respondem.

    **O `/contar` é a sonda boa para qualquer anfitrião**, e é por isso que é esta a que corre
    sempre: é um `fetch` e não uma navegação, logo a porta dos sites de ramo deixa-o passar.
    Um 404 aqui é o sintoma exacto da avaria de 12/10 — a Function não corre.
    """
    estado, _, _ = _pedir(f"{base}/contar?novo=0")
    if estado != 204:
        return f"/contar devolveu HTTP {estado} em vez de 204 — a Function não corre"
    return None


def consola_viva(base: str) -> str | None:
    """A consola responde com a caixa da chave.

    **Só em produção**, e não é uma excepção preguiçosa: a consola vive em
    `hoquei.pages.dev/consola` por decisão de 09/10/2026, e a `CHAVE_CONTAGENS` existe só no
    ambiente de Production. No site de testes ela devolve 503 — "não tem chave configurada" —
    e isso está certo. Verificá-la ali era ensinar-nos a ignorar esta verificação.

    Um 503 **em produção** é outra coisa: é a chave a ter desaparecido do painel.
    """
    if base.rstrip("/") != PRODUCAO:
        return None
    estado, _, corpo = _pedir(f"{base}/consola")
    if estado != 200 or b"chave" not in corpo.lower():
        return f"/consola devolveu HTTP {estado} com {len(corpo)} bytes"
    return None


def links_directos_abrem(base: str) -> str | None:
    """Um caminho que não existe como ficheiro devolve a app, e não um 404.

    É o `_redirects` a funcionar, e é o que faz um link de jogo partilhado no WhatsApp abrir.
    Sem ele, quem recebe o link vê um 404 — e foi uma das três coisas que se perderam.
    """
    estado, _, corpo = _pedir(f"{base}/jogo/999999")
    if estado != 200:
        return f"/jogo/999999 devolveu HTTP {estado} — o _redirects não está a ser aplicado"
    if b"<html" not in corpo.lower():
        return "/jogo/999999 devolveu 200 mas não é HTML"
    return None


def cache_dos_dados(base: str) -> str | None:
    """O `/v1/*` vem com os **nossos** 20 segundos, e não com a cache por omissão.

    **A verificação mais importante deste ficheiro.** É a que apanha o congelamento dos
    resultados ao vivo, e é a única das três que não dá sinal nenhum a quem usa a app.
    """
    estado, cab, _ = _pedir(f"{base}{V1}/meta.json")
    if estado != 200:
        return f"{V1}/meta.json devolveu HTTP {estado}"
    cc = cab.get("cache-control", "")
    if "max-age=20" not in cc:
        return (f"{V1}/meta.json veio com `cache-control: {cc or '(nada)'}` — "
                "o _headers não está a ser aplicado e os dados podem congelar na borda")
    return None


def contrato_intacto(base: str) -> str | None:
    """Os ficheiros do contrato `/v1` existem, são JSON, e têm as chaves que a app espera.

    Não é paranóia: o `AGENTS.md` diz que o contrato é público e que há builds antigos em cache
    nos telemóveis, e que renomear um campo deixa esses telefones com uma app vazia **e sem
    explicação**. Um erro desses não dá erro nenhum do nosso lado.
    """
    esperado = {
        "agenda.json": ("jogos",),
        "meta.json": ("generated_at", "temporada_id"),
        "competitions.json": ("competicoes",),
    }
    for nome, chaves in esperado.items():
        estado, _, corpo = _pedir(f"{base}{V1}/{nome}")
        if estado != 200:
            return f"{V1}/{nome} devolveu HTTP {estado}"
        try:
            d = json.loads(corpo)
        except json.JSONDecodeError as e:
            return f"{V1}/{nome} não é JSON válido: {e}"
        faltam = [c for c in chaves if c not in d]
        if faltam:
            return f"{V1}/{nome} não tem {', '.join(faltam)} — o contrato mudou"
        if nome == "agenda.json" and (mal := _merito_mal_formado(d.get("jogos") or [])):
            return f"{V1}/agenda.json: {mal} — o contrato mudou"
        if nome == "agenda.json" and (mal := _jornada_mal_formada(d.get("jogos") or [])):
            return f"{V1}/agenda.json: {mal} — o contrato mudou"
        if nome == "agenda.json" and (mal := _uma_ficha_com_merito(base, d.get("jogos") or [])):
            return mal
        if nome == "agenda.json" and (mal := _um_prejogo(base, d.get("jogos") or [])):
            return mal
    return None


def _publicou_ligas() -> bool:
    return (ARVORE_FPP / "meta.json").exists()


def ligas_nacionais_servidas(base: str) -> str | None:
    """**Se a publicação levou a FPP, o site serve-a.** Se não levou, não há nada prometido.

    A condição vem da cópia local e não do site, e de propósito: perguntar ao site se tem a
    FPP para decidir se a verifica não apanhava nunca o dia em que ela desaparece. Antes da
    primeira publicação com as ligas nacionais esta verificação passa sem pedir nada.
    """
    if not _publicou_ligas():
        return None
    for nome, chaves in (("agenda.json", ("jogos",)), ("meta.json", ("generated_at", "temporada_id")),
                         ("competitions.json", ("competicoes",))):
        estado, _, corpo = _pedir(f"{base}{V1_FPP}/{nome}")
        if estado != 200:
            return f"{V1_FPP}/{nome} devolveu HTTP {estado}"
        try:
            d = json.loads(corpo)
        except json.JSONDecodeError as e:
            return f"{V1_FPP}/{nome} não é JSON válido: {e}"
        faltam = [c for c in chaves if c not in d]
        if faltam:
            return f"{V1_FPP}/{nome} não tem {', '.join(faltam)} — o contrato mudou"
        if nome == "competitions.json" and not d["competicoes"]:
            return f"{V1_FPP}/competitions.json não tem competição nenhuma"
    return None


#: as chaves do `prejogo/<id>.json` que o separador "Antes do jogo" lê — ver `prejogo.py`
CHAVES_DO_PREJOGO = ("id", "na_serie", "casa", "fora", "confrontos")
CHAVES_DE_CADA_EQUIPA = ("equipa", "ultimos", "epoca", "lugares", "sequencias")


def _um_prejogo(base: str, jogos: list) -> str | None:
    """O `prejogo/` do **primeiro** jogo por disputar existe e tem a forma que o ecrã lê (#11).

    O primeiro e não um qualquer, porque é o que mais provavelmente apanha uma publicação que
    levou ao ar uma agenda nova com o `prejogo/` de antes: os dois publicadores fazem-no a
    partir do disco, e esta é a verificação de que o fizeram. Um pedido só, ao nosso CDN.
    Sem jogos por disputar — o fim da época — não há o que verificar.
    """
    por_disputar = [j for j in jogos if isinstance(j, dict) and "gc" in j and j["gc"] is None
                    and j.get("cat") and j["cat"] != "TORNEIOS PARTICULARES"]
    if not por_disputar:
        return None
    caminho = f"{V1}/prejogo/{por_disputar[0].get('id')}.json"
    estado, _, corpo = _pedir(f"{base}{caminho}")
    if estado != 200:
        return f"{caminho} devolveu HTTP {estado}, e a agenda diz que o jogo está por disputar"
    try:
        d = json.loads(corpo)
    except json.JSONDecodeError as e:
        return f"{caminho} não é JSON válido: {e}"
    faltam = [c for c in CHAVES_DO_PREJOGO if c not in d]
    for lado in ("casa", "fora"):
        if isinstance(d.get(lado), dict):
            faltam += [f"{lado}.{c}" for c in CHAVES_DE_CADA_EQUIPA if c not in d[lado]]
    if faltam:
        return f"{caminho} não tem {', '.join(faltam)} — o contrato mudou"
    return None


def _uma_ficha_com_merito(base: str, jogos: list) -> str | None:
    """A ficha de **um** jogo com Mérito, de preferência com `J`, tem a forma que o ecrã lê.

    O `regras_do_j` vive no `match/`, e até 02/11/2026 nenhuma verificação pedia um `match/`:
    a revisão da entrega desse dia reparou que o campo novo não tinha quem o vigiasse. Um
    pedido só, e ao nosso CDN, não à fonte. Escolhe-se um jogo com `com_j` porque é aí que o
    campo existe; sem nenhum, qualquer jogo com Mérito serve para verificar o resto.
    """
    com_merito = [j for j in jogos if isinstance(j, dict) and isinstance(j.get("merito"), dict)]
    if not com_merito:
        return None
    jogo = next((j for j in com_merito if j["merito"].get("com_j")), com_merito[0])
    caminho = f"{V1}/match/{jogo.get('id')}.json"
    estado, _, corpo = _pedir(f"{base}{caminho}")
    if estado != 200:
        return f"{caminho} devolveu HTTP {estado}, e a agenda diz que o jogo tem Mérito"
    try:
        ficha = json.loads(corpo)
    except json.JSONDecodeError as e:
        return f"{caminho} não é JSON válido: {e}"
    if mal := _ficha_mal_formada(ficha):
        return f"{caminho}: {mal} — o contrato mudou"
    return None


def _ficha_mal_formada(ficha: dict) -> str | None:
    """O `merito` de uma ficha é uma lista de equipas, e o `regras_do_j` de cada uma, quando
    existe, é uma lista de regras: o separador do Mérito faz-lhe um `.includes`."""
    merito = ficha.get("merito") if isinstance(ficha, dict) else None
    if merito is None:
        return None
    if not (isinstance(merito, list) and all(isinstance(m, dict) for m in merito)):
        return "o merito não é uma lista de equipas"
    for m in merito:
        regras = m.get("regras_do_j", [])
        if not (isinstance(regras, list) and all(isinstance(r, str) for r in regras)):
            return f"o regras_do_j de {m.get('equipa')} não é uma lista de regras"
    return _em_pista_mal_formado(ficha.get("em_pista"))


def _em_pista_mal_formado(em_pista) -> str | None:
    """O `em_pista` (07/11/2026) é o que a tabela das Equipas desenha: duas equipas, e em cada
    atleta quatro marcas em texto. Opcional — as fichas antigas enchem-se aos poucos —, mas
    quando existe tem de ter esta forma, senão o separador parte-se num `.map`."""
    if em_pista is None:
        return None
    if not (isinstance(em_pista, list) and len(em_pista) == 2
            and all(isinstance(e, dict) and isinstance(e.get("atletas"), list) for e in em_pista)):
        return "o em_pista não são duas equipas com atletas"
    for e in em_pista:
        for a in e["atletas"]:
            marcas = a.get("marcas") if isinstance(a, dict) else None
            if not (isinstance(marcas, list) and len(marcas) == 4
                    and all(isinstance(m, str) for m in marcas)):
                return f"um atleta de {e.get('equipa')} no em_pista não tem as quatro marcas"
            golos = a.get("golos")
            if golos is not None and not (isinstance(golos, list) and len(golos) == 4):
                return f"um atleta de {e.get('equipa')} no em_pista tem golos sem quatro períodos"
            if "licenca" in a:
                return "o em_pista traz a licença de um atleta"
    return None


def _merito_mal_formado(jogos: list) -> str | None:
    """O `merito` de cada jogo, desde 27/10/2026, tem a forma que a linha do jogo desenha.

    Não se exige que exista — no início da época não há Mérito nenhum, e um campo opcional
    a faltar não é avaria. Exige-se que, **quando existe**, seja `[bonificação, penalização]`
    em números para as duas equipas: é o que a app soma, e outra forma dava `NaN` na lista.
    """
    for j in jogos:
        m = j.get("merito") if isinstance(j, dict) else None
        if m is None:
            continue
        for lado in ("casa", "fora"):
            conta = m.get(lado) if isinstance(m, dict) else None
            if not (isinstance(conta, list) and len(conta) == 2
                    and all(isinstance(x, int) for x in conta)):
                return f"o Mérito do jogo {j.get('id')} não tem [bonificação, penalização] na {lado}"
        # desde 01/11/2026: os lados com um `J`, que a linha pinta de amarelo com um `.includes`
        com_j = m.get("com_j", [])
        if not (isinstance(com_j, list) and all(lado in ("casa", "fora") for lado in com_j)):
            return f"o Mérito do jogo {j.get('id')} tem um com_j que não é uma lista de lados"
    return None


def _jornada_mal_formada(jogos: list) -> str | None:
    """A `jornada` de cada jogo da agenda, desde 04/11/2026, é texto ou nada.

    Opcional, porque a agenda de antes não a tinha e os jogos de torneio podem vir sem ela.
    Quando existe tem de ser texto: a linha do jogo passa-a por uma expressão regular.
    """
    for j in jogos:
        if isinstance(j, dict) and not isinstance(j.get("jornada"), (str, type(None))):
            return f"a jornada do jogo {j.get('id')} não é texto"
    return None


def versao_servida(base: str) -> str | None:
    """O `/versao.json` existe e é um número.

    É dele que a app decide se uma actualização vale um aviso — ver `lib/actualizacao.ts`. Se
    desaparecer, a app volta a interromper todos a cada publicação, e isso também não dá erro.
    """
    estado, _, corpo = _pedir(f"{base}/versao.json")
    if estado != 200:
        return f"/versao.json devolveu HTTP {estado}"
    try:
        v = json.loads(corpo).get("versao")
    except json.JSONDecodeError as e:
        return f"/versao.json não é JSON válido: {e}"
    if not isinstance(v, str) or not v.strip():
        return f"/versao.json não traz uma versão: {v!r}"
    return None


def base_de_dados_ligada(base: str) -> str | None:
    """A caixa de sugestões tem base de dados onde escrever.

    **Sonda sem escrever nada.** Manda um corpo que a Function recusa de certeza — texto vazio —
    e lê o código: um **400** quer dizer que ela correu e decidiu, logo há ligação; um **503**
    quer dizer que não há `env.DADOS`. Nenhum dos dois cria uma linha.

    Existe porque esta é a única parte da app cujo comportamento depende de uma ligação que vive
    só no painel da Cloudflare, e não no repositório. A 13/10/2026 descobriu-se isso por
    tentativa — o dono publicou em `testes`, carregou em enviar, e viu a mensagem de falha —, e
    uma assimetria entre ambientes que só se descobre a usar é uma assimetria que volta.
    """
    estado, _, _ = _pedir(f"{base}/sugerir", metodo="POST", corpo=b'{"texto":"","ok4":""}')
    if estado == 503:
        return ("/sugerir devolveu 503 — não há ligação à base de dados neste ambiente, "
                "e a caixa de sugestões não guarda nada")
    # **O 405 não é avaria: é a funcionalidade ainda não estar nesta publicação.** Um caminho
    # sem Function cai no servidor de ficheiros, que só aceita GET. Distinguir isto de uma
    # avaria importa, porque esta verificação corre de 15 em 15 minutos e um aviso falso
    # ensina-se a ignorar — e porque o que cai quando a camada das Functions morre é o
    # `/contar`, que tem a sua própria verificação e é a que apanha isso.
    if estado == 405:
        return None
    if estado != 400:
        return f"/sugerir devolveu HTTP {estado} em vez de 400 a um corpo que devia recusar"
    return None


#: Pela ordem em que correm. O nome é o que aparece no `stderr` e no registo do aviso.
def sem_codigo_de_terceiros(base: str) -> str | None:
    """A página servida não carrega código de fora do nosso domínio.

    **Esta verificação nasceu de uma promessa quebrada, encontrada a 21/10/2026.** O dono
    perguntou se dava para saber o tipo de dispositivo de quem se liga, e disse que achava que
    já via isso no painel da Cloudflare. Via — porque o projecto Pages tinha a *Web Analytics*
    ligada, e a Cloudflare injecta o `beacon.min.js` em **todas** as páginas HTML que serve.

    A `/privacidade` nomeia essa ferramenta pelo nome e diz que ela não existe aqui: *"Não há
    Google Analytics, nem a Web Analytics da Cloudflare, nem qualquer ferramenta de medição de
    terceiros"*. Estava no ar a dizer isso enquanto o beacon carregava por baixo.

    **Nada no nosso código a podia apanhar**, e foi verificado: o `grep` por `cloudflareinsights`
    dá zero no `web/src`, zero no `web/static` e zero no `web/build`. A injecção acontece na
    borda, a partir de um interruptor do painel que ninguém commitou. É a mesma classe de avaria
    que deu origem a este script a 13/10 — o código estava bem e a Cloudflare serviu outra coisa.

    Por isso a verificação é esta e não um teste: **perguntar ao site**. Qualquer `src` de
    script apontado para fora do nosso domínio falha, não só este beacon.
    """
    estado, _, corpo = _pedir(f"{base}/")
    if estado != 200:
        return f"a página inicial devolveu HTTP {estado}"
    # o `_pedir` devolve bytes, e as outras verificações safam-se porque o `json.loads` os
    # aceita; uma expressão regular não
    html = corpo.decode("utf-8", "replace") if isinstance(corpo, bytes) else corpo
    de_fora = [
        u for u in re.findall(r"""<script[^>]+src=['"]([^'"]+)['"]""", html)
        if u.startswith(("http://", "https://")) and base not in u
    ]
    if de_fora:
        return "a página carrega código de terceiros: " + ", ".join(sorted(set(de_fora)))
    return None


VERIFICACOES = [
    ("as Functions respondem", funcoes_vivas),
    ("a consola responde", consola_viva),
    ("os links directos abrem", links_directos_abrem),
    ("a cache dos dados é a nossa", cache_dos_dados),
    ("o contrato /v1 está intacto", contrato_intacto),
    ("as ligas nacionais estão servidas", ligas_nacionais_servidas),
    ("a versão é servida", versao_servida),
    ("não há código de terceiros na página", sem_codigo_de_terceiros),
    ("a caixa de sugestões tem onde escrever", base_de_dados_ligada),
]


def verificar(base: str, tentativas: int = TENTATIVAS, espera: float = ESPERA,
              dormir=time.sleep) -> list[str]:
    """Corre tudo e devolve a lista do que falhou, vazia se estiver tudo bem.

    Cada verificação tem as suas tentativas: uma falhar por rede e outra por avaria a sério são
    coisas diferentes, e repetir só a que falhou é mais rápido do que repetir todas.
    """
    falhas = []
    for nome, f in VERIFICACOES:
        erro = None
        for tentativa in range(tentativas):
            try:
                erro = f(base)
            except Exception as e:                  # rede, DNS, timeout — qualquer coisa
                erro = f"não se conseguiu verificar: {type(e).__name__}: {e}"
            if erro is None:
                break
            if tentativa < tentativas - 1:
                dormir(espera)
        if erro:
            falhas.append(f"{nome}: {erro}")
    return falhas


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", default=PRODUCAO, help="o site a verificar")
    p.add_argument("--tentativas", type=int, default=TENTATIVAS)
    a = p.parse_args(argv)

    falhas = verificar(a.base, tentativas=a.tentativas)
    if not falhas:
        print(f"{a.base}: as {len(VERIFICACOES)} verificações passaram")
        return 0
    print(f"{a.base}: {len(falhas)} de {len(VERIFICACOES)} verificações falharam",
          file=sys.stderr)
    for f in falhas:
        print(f"  · {f}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
