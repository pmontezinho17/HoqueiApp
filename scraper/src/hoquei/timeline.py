"""Os eventos de um jogo nacional a decorrer, a partir da "Timeline" do `hp.fpp.pt`.

## Porque é que isto existe

A ficha do servidor partilhado com a APL (`partido.asp`) é publicada durante o jogo com o
resultado, o relógio, as faltas, os jogadores e os golos de cada um — mas **com a lista de
incidências vazia**: medido a 21/11/2026 às 16:25 no Braga – Barcelos do Placard, ao intervalo,
a secção `#desarrollo` só tinha o título (`data-samples/paginas/fpp-ficha-placard-18282-ao-vivo.html`).
A lista só aparece quando o jogo fecha. Sem ela a página do jogo não tinha eventos nem
marcadores, e o dono concluiu, com razão, que assim não dava para seguir estes campeonatos.

A página de cada jogo no `hp.fpp.pt` tem um separador "Timeline" que se carrega à parte, num
pedido ao `ajax_jogo.php`, e esse **vem preenchido ao vivo**. Medido a 21/11/2026 às 16:31 nos
quatro jogos nacionais que estavam a decorrer — dois do Placard, um da 2.ª Sul e um da 3.ª Sul
A —: os golos com o marcador batiam certo com o resultado nos quatro, e vinham as faltas, os
descontos de tempo, os cartões e os penáltis falhados. A própria página refresca-o de 15 em
15 segundos a quem a tem aberta; nós lemos de 30 em 30, por decisão do dono.

**Isto não é a fonte oficial.** Quando o jogo acaba, a ronda normal traz a ficha da mesa e
escreve-a por cima, com a cronologia dela.

## Como a página escreve as coisas (amostras de 21/11/2026)

* Um `div.time` por evento, **do mais recente para o mais antigo**, e um `h3` "Nª Parte" a
  abrir cada parte. Na 1.ª parte não há `h3` nenhum.
* O lado: `justify-content-end` é a equipa de fora; sem ele, a da casa. Nos golos vem também
  `time-team1` / `time-team2`, e as duas marcas concordam nas três amostras.
* O relógio é o do pavilhão, **decrescente** dentro da parte: o "24:28 Pedro Mendes" foi lido
  quando a "Jogos do Dia" dizia "2ª P - 24:28". É o mesmo relógio da ficha da APL, e a página
  do jogo já o mostra assim (`web/src/lib/cronologia.ts`).
"""
from __future__ import annotations

import re
from dataclasses import asdict, replace

from selectolax.parser import HTMLParser

from .modelos import EventoJogo

AJAX = "https://hp.fpp.pt/Views/ajax_jogo.php"
JOGO = "https://hp.fpp.pt/jogo/{id}"

#: Partes de 25 minutos, as das divisões e do Feminino. Só serve para o `minuto`, que já não se
#: mostra mas continua no contrato `/v1` para os builds antigos — por isso um Sub-23 com partes
#: mais curtas dá um minuto aproximado e mais nada.
DURACAO_PARTE_S = 25 * 60

#: A marca que só a resposta verdadeira traz. Sem ela, o pedido foi recusado ou mudou de forma
#: — o que acontece se a chave que a página do jogo lhe passa tiver caducado.
MARCA = 'id="atualizar"'


def pedido_da_timeline(pagina_do_jogo: str) -> str | None:
    """Os parâmetros do pedido da timeline, tal como a página do jogo os passa ao browser.

    Vêm escritos no código da página (`$.ajax({url: "/Views/ajax_jogo.php", data: '…'})`), com
    uma chave (`token=`) que muda de jogo para jogo. Lê-se a página uma vez por jogo.
    """
    m = re.search(r'url:\s*"/Views/ajax_jogo\.php",\s*data:\s*\'([^\']+)\'', pagina_do_jogo)
    return m.group(1) if m else None


def _relogio(texto: str) -> str | None:
    """`02:20` → `2:20`: a ficha da APL escreve o relógio sem o zero à esquerda."""
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", texto)
    return f"{int(m.group(1))}:{m.group(2)}" if m else None


def _segundos(relogio: str | None) -> int | None:
    if not relogio:
        return None
    m, s = relogio.split(":")
    return int(m) * 60 + int(s)


def _parte_do_titulo(texto: str) -> int | None:
    m = re.match(r"\s*(\d+)\s*[ªaº]?\s*parte", texto, re.I)
    return int(m.group(1)) if m else None


def _classificar(cabeca: str) -> tuple[str, str | None, int | None]:
    """(tipo, variante, número), com os mesmos nomes da cronologia da ficha (`parsers/jogo.py`)."""
    t = " ".join(cabeca.split())
    if m := re.match(r"cart[ãa]o\s+(amarelo|azul|vermelho)", t, re.I):
        return "cartao", m.group(1).lower(), None
    if re.match(r"pen[áa]lti\s+falhado", t, re.I):
        return "penalti_falhado", "penalti", None
    if re.match(r"livre\s+dire(c)?to\s+falhado", t, re.I):
        return "livre_direto_falhado", "livre_direto", None
    if re.match(r"golo", t, re.I):
        variante = ("penalti" if re.search(r"pen[áa]lti", t, re.I)
                    else "livre_direto" if re.search(r"livre", t, re.I) else None)
        return "golo", variante, None
    if m := re.match(r"falta\s+(\d+)", t, re.I):
        return "falta_equipa", None, int(m.group(1))
    if re.match(r"desconto de tempo", t, re.I):
        return "desconto_tempo", None, None
    return "desconhecido", None, None


def eventos(html: str, casa: str, fora: str, parte_actual: int = 1) -> list[EventoJogo]:
    """Os eventos da timeline, em ordem cronológica e no formato da cronologia da ficha.

    `parte_actual` é a parte que a "Jogos do Dia" diz estar a decorrer: na 1.ª parte a página
    não escreve título, e é ela que diz a que parte pertencem os eventos antes do primeiro.

    Cada parte abre com um "Início da Nª Parte", como na ficha: é o que a lista de eventos da
    app usa para separar as partes. A página escreve o título; o evento não se inventa.
    """
    arvore = HTMLParser(html)
    # do mais recente para o mais antigo, com a parte de cada um
    crus: list[tuple[int, object]] = []
    titulos: list[int] = []
    parte = None
    # pela ordem do documento: o `css("h3, div.time")` devolve-os agrupados por selector, e os
    # golos da 2.ª parte ficavam todos na 1.ª
    for no in arvore.root.traverse():
        if no.tag == "div" and "time" not in (no.attributes.get("class") or "").split():
            continue
        if no.tag not in ("h3", "div"):
            continue
        if no.tag == "h3":
            parte = _parte_do_titulo(no.text(strip=True))
            if parte is not None:
                titulos.append(parte)
            continue
        crus.append((parte if parte is not None else parte_actual, no))
    crus.reverse()

    saida: list[EventoJogo] = []
    gc = gf = 0
    parte_aberta = None
    for parte, no in crus:
        if parte != parte_aberta:
            saida.append(EventoJogo(
                ordem=len(saida), tipo="inicio_parte", relogio=None, parte=parte, minuto=None,
                equipa=None, jogador=None, assistencia=None, variante=None, numero=parte,
                golos_casa=gc, golos_fora=gf, texto=f"Início da {parte}ª Parte"))
            parte_aberta = parte
        classes = (no.attributes.get("class") or "").split()
        equipa = fora if ("justify-content-end" in classes or "time-team2" in classes) else casa
        paragrafos = [" ".join(p.text(separator=" ").split()) for p in no.css("p")]
        paragrafos = [p for p in paragrafos if p]
        cabeca = paragrafos[0] if paragrafos else ""
        tipo, variante, numero = _classificar(cabeca)
        texto = " | ".join(paragrafos)
        relogio = _relogio(texto)

        jogador = None
        if tipo in ("golo", "cartao", "penalti_falhado", "livre_direto_falhado") and len(paragrafos) > 1:
            # "08:44 Pósito" nos golos e nos penáltis; só "Horácio Ferreira" nos cartões
            jogador = re.sub(r"^\s*\d{1,2}:\d{2}\s*", "", paragrafos[1]).strip() or None
        if tipo == "golo":
            # **Dois golos da mesma equipa no mesmo segundo são um só, corrigido.** Depois de um
            # golo o jogo recomeça ao centro, e o relógio não pára no mesmo segundo duas vezes.
            # Medido a 21/11/2026 no AA Espinho – HA Cambra da 2.ª Norte: "20:42 Maia" e "20:42
            # Tiago Oliveira", os dois do Cambra, e a timeline a dar 2–4 enquanto a "Jogos do
            # Dia" dava o 2–3 final. Era a mesa a trocar o marcador. Fica o que ela lançou por
            # último, que é o que vem depois na ordem do jogo; a ficha da mesa, no fim, decide.
            anterior = next((e for e in reversed(saida) if e.tipo == "golo"), None)
            if (anterior is not None and anterior.parte == parte and anterior.equipa == equipa
                    and relogio is not None and anterior.relogio == relogio):
                saida.remove(anterior)
                saida[:] = [replace(e, ordem=i) for i, e in enumerate(saida)]
            elif equipa == casa:
                gc += 1
            else:
                gf += 1

        segundos = _segundos(relogio)
        minuto = (None if segundos is None else
                  ((parte - 1) * DURACAO_PARTE_S + max(0, DURACAO_PARTE_S - segundos)) // 60)
        saida.append(EventoJogo(
            ordem=len(saida), tipo=tipo, relogio=relogio, parte=parte, minuto=minuto,
            equipa=equipa, jogador=jogador, assistencia=None, variante=variante, numero=numero,
            golos_casa=gc, golos_fora=gf, texto=texto))
    return saida


def para_lista(evs: list[EventoJogo]) -> list[dict]:
    return [asdict(e) for e in evs]


def parte_do_estado(estado: str | None) -> int:
    """`2ª P - 19:51` → 2. Ao intervalo e sem estado, a 1.ª: é a que tem eventos sem título."""
    m = re.match(r"\s*(\d+)\s*[ªaº]?\s*P\b", estado or "", re.I)
    return int(m.group(1)) if m else 1


def ficha_com_eventos(existente: dict | None, jogo: dict, evs: list[EventoJogo] | None,
                      estado: str | None) -> dict | None:
    """A ficha deste jogo com os eventos da timeline, ou `None` se não se deve tocar nela.

    **Uma ficha terminada nunca se reescreve**: é a da mesa, que a ronda normal trouxe no fim, e
    vale mais do que esta. Se ainda não há ficha — a ronda normal só passa de 45 em 45 minutos —,
    monta-se uma com o que a agenda sabe, com os mesmos campos que a app monta quando não há
    nenhuma (`web/src/lib/fichaDaAgenda.ts`), e a ronda seguinte escreve a da fonte por cima.

    O resultado é o da agenda, que a "Jogos do Dia" acabou de escrever; o estado também, porque
    o da ficha tem até 45 minutos. O `periodo` e o `relogio` da ficha limpam-se pela mesma
    razão: a página do jogo prefere-os ao `situacao`, e eram os de há meia hora.

    **Sem `evs`** — a timeline não respondeu nesta volta — ficam os eventos que a ficha já tem, e
    mudam só o resultado e o estado.
    """
    if existente and (existente.get("estado") or existente.get("situacao") or "").startswith("Jogo Terminado"):
        return None
    f = dict(existente) if existente else {
        "id": jogo["id"], "competicao": jogo.get("prova"), "casa": jogo["casa"],
        "fora": jogo["fora"], "estado": None, "data": jogo["data"],
        "hora": f"{jogo['hora']}:00" if jogo.get("hora") else None, "recinto": jogo.get("recinto"),
        "arbitros": [], "faltas": [None, None], "equipas": [], "boletim": None,
        "competicao_id": jogo.get("comp"), "categoria": jogo.get("cat"),
        "jornada": jogo.get("jornada"), "grupo_id": jogo.get("grupo_id"),
        "grupo_nome": jogo.get("grupo_nome"), "serie": jogo.get("serie"),
    }
    f["golos_casa"], f["golos_fora"] = jogo.get("gc"), jogo.get("gf")
    f["situacao"], f["periodo"], f["relogio"] = estado, None, None
    if evs is None:
        f.setdefault("cronologia", [])
        return f
    f["cronologia"] = para_lista(evs)
    faltas = [None, None]
    for e in evs:
        if e.tipo == "falta_equipa" and e.numero is not None:
            lado = 0 if e.equipa == f["casa"] else 1
            faltas[lado] = max(faltas[lado] or 0, e.numero)
    if any(n is not None for n in faltas):
        f["faltas"] = [faltas[0] or 0, faltas[1] or 0]
    return f
