#!/usr/bin/env python3
"""**O ensaio de avarias do ao vivo**, no DEV: lança-o, provoca as avarias da plataforma à hora
marcada, regista tudo, e no fim diz se passou.

    cd scraper && CHAVE_CONTENTOR=… uv run python ../scripts/ensaio_avarias.py
    cd scraper && CHAVE_CONTENTOR=… uv run python ../scripts/ensaio_avarias.py --parar   # pára a meio

Pelo `uv run` do raspador por causa dos certificados: o Python do python.org no macOS não traz os
do sistema, e o `certifi` vem com o `httpx` do raspador (medido a 19 e 20/12/2026 neste portátil).

Sai `0` se passou e `1` se não, com o relatório inteiro em `--saida`.

**Porque existe** (decisão do dono a 19/12/2026): no sábado 19/12, 13 dos 19 jogos ficaram 12 a 21
min sem actualizações, e nada provava o que o ciclo faz quando alguma coisa avaria a meio de um
jogo. A entrega de segunda-feira só sai do `dev` depois de isto passar. **Corre-se antes de cada
entrega que toque no ciclo ao vivo, no Worker do contentor ou no `cli aovivo`.**

**O que custa:** zero pedidos à APL (a fonte é simulada, e o contentor recusa qualquer pedido ao
anfitrião dela), ~50 min de um segundo contentor `lite`, e o que o ensaio escreve fica debaixo de
`ensaio-avarias/` no balde de testes, que o site não serve. Corre numa segunda instância do
objecto do DEV, por isso **pode correr com o DEV a seguir jogos**.

**A linha do tempo** (minutos desde o início; três jogos de 40 min, dois às +3 e um às +5):

| min | avaria | o que se espera | buraco permitido |
|---|---|---|---|
| 6–8 | F1 a ficha do 1.º jogo não vem (404) | os outros seguem; ele volta sozinho | 195 s, só ele |
| 9–10 | F2 a ficha do 2.º jogo não responde (10 s) | a volta salta o resto e repete 30 s depois | 150 s |
| 12–14 | F3 a APL em baixo | as voltas seguem sem pedir; recupera à primeira | 195 s |
| 16–17 | F4 o R2 recusa a ficha do 3.º jogo | reenviada na volta seguinte | 135 s, só ele |
| 19 | F5 o processo morre (kill -9) | a volta seguinte corre 30 s depois | 120 s |
| 22 | F6 o contentor é destruído | a volta seguinte arranca outro e abre o arquivo | 180 s |
| 26 | F8 uma volta encrava 7 min | o `timeout` dela mata-a aos 150 s | 240 s |
| 32 | F7 o objecto do Worker reinicia | a instância nova lança a volta seguinte | 105 s |
| 36 | F9 o despertador perde-se | o `cron` de minuto a minuto marca-o outra vez | 150 s |

**Desde 20/12/2026 (tarde) o DEV segue os jogos em voltas curtas** (Decisão 9 no `docs/02`), e os
limites são os delas. O F8 passou para antes do F7: no primeiro ensaio caiu dentro do buraco que o
F7 deixou e não chegou a ser testado.

Fora das avarias, nenhum jogo pode ficar mais de 75 s sem ser lido e enviado (a volta é de 30 s).
E cada avaria tem de deixar rasto no `/estado` — um erro com o sítio, ou uma linha no histórico.

**O perfil "sábado", desde 22/12/2026, é o que vale para produção** (`--perfil sabado`, por omissão).
A tabela acima é o perfil `contentor`, que ensaia as voltas no contentor — o caminho que produção
deixa de usar. Este ensaia **as voltas dentro do objecto**, com o espaçamento de produção (1 s), à
escala de um sábado: 9/01/2027 tem 27 jogos e um pico de 13 em simultâneo (12 às 16:30), e o ensaio
põe 30 jogos com um pico de 15. Nasceu porque, depois de 22/12, só voltava a haver jogos a 7/01 (1),
9/01 (27) e 10/01 (31), e o dono quis fechar a passagem de produção com um dia sintético em vez de
esperar por um verdadeiro.

| min | avaria | o que se espera | buraco permitido |
|---|---|---|---|
| 3 | 3 jogos de 24 min (os das avarias de um jogo) | | |
| 5 | 12 jogos de 20 min — pico de 15 | | |
| 6–8 | F1 a ficha de um jogo não vem (404) | os outros seguem; ele volta sozinho | 195 s, só ele |
| 9–10 | F2 a ficha de um jogo não responde (10 s) | a volta salta o resto e repete 30 s depois | 150 s |
| 12–14 | F3 a APL em baixo | as voltas seguem sem pedir; recupera à primeira | 195 s |
| 16–17 | F4 o R2 recusa a ficha de um jogo | reenviada na volta seguinte | 135 s, só ele |
| 19 | F5 o objecto morre a meio de uma volta | a instância nova faz a seguinte, e diz que a outra ficou a meio | 120 s |
| 25+ | F6 o contentor de um fecho é destruído | o fecho falha, diz-se, e repete-se na volta seguinte | — |
| 30 | 15 jogos de 40 min — pico de 15 | | |
| 35 | F8 uma leitura do R2 encrava 7 min | o tecto da volta abandona-a aos 120 s | 240 s |
| 44 | F7 o objecto reinicia entre voltas | a instância nova lança a seguinte | 105 s |
| 52 | F9 o despertador perde-se | o `cron` de minuto a minuto marca-o outra vez | 150 s |

O F6 só se dispara com um fecho a correr: o guião espera por ele no `/estado` a partir do minuto 25,
quando os primeiros jogos acabam.

**O perfil "dia", desde 23/12/2026, é um dia verdadeiro** (`--perfil dia --dia 2027-01-09`): os jogos
desse dia na agenda do DEV, com os nomes e as provas deles, às mesmas horas uns dos outros — o primeiro
apito 15 min depois de começar —, cada um com a duração do seu escalão (`DURACAO_POR_ESCALAO`). Pedido
do dono para acompanhar na app o sábado 9/01/2027 (27 jogos, 13 ao mesmo tempo) antes de produção passar
para as voltas. O site onde se acompanhava, `ensaio.hoquei.pages.dev`, apagou-se a 28/12/2026 depois de
validado; o ensaio continua a escrever no seu prefixo do balde do DEV, e lê-se no relatório.

- **Limpo por omissão**: o dia como ele vai ser. `--com-avarias` põe por cima as do sábado, deslocadas
  para o pico (`avarias_no_pico`).
- `--ritmo 2` encolhe as horas e as durações por igual: o pico fica, e o dia cabe em metade (`--so-mostrar`
  mostra o horário e o pico sem começar nada).
- Um jogo marcado às 00:00 é um jogo sem hora, e fica de fora.

    cd scraper && CHAVE_CONTENTOR=… uv run python ../scripts/ensaio_avarias.py --perfil dia --dia 2027-01-09

**Corre-se no "DEV · Ensaio de avarias", e não no portátil** (28/12/2026). As avarias da plataforma — F6,
F7 e F9 — só acontecem se este script as pedir; a 24/12 o portátil ficou sem rede a meio do 10/01 e
nenhuma aconteceu. Desde então o objecto regista cada uma ao recebê-la, e o veredicto diz "não
disparada" em vez de "sem rasto".
"""
from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    import certifi
    CONTEXTO = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    CONTEXTO = ssl.create_default_context()

DEV = "https://ok4sticks-raspador-dev.ok4sticks.workers.dev"
AGENDA_DEV = "https://testes.hoquei.pages.dev/v1/aplisboa/2026-27/agenda.json"
CAMINHO = "/ensaio-avarias"

AVARIAS = [
    # nome, tipo, de, até, limite (s), e quem afecta
    {"nome": "F1", "tipo": "ficha_erro", "de_min": 6, "ate_min": 8, "limite_s": 195, "jogo": 0},
    {"nome": "F2", "tipo": "ficha_lenta", "de_min": 9, "ate_min": 10, "limite_s": 150, "jogo": 1, "todos": True},
    {"nome": "F3", "tipo": "apl_em_baixo", "de_min": 12, "ate_min": 14, "limite_s": 195},
    {"nome": "F4", "tipo": "r2_falha", "de_min": 16, "ate_min": 17, "limite_s": 135, "jogo": 2},
    {"nome": "F5", "tipo": "morrer", "de_min": 19, "limite_s": 120},
    {"nome": "F6", "tipo": "destruir", "de_min": 22, "limite_s": 180},
    {"nome": "F8", "tipo": "encravar", "de_min": 26, "segundos": 420, "limite_s": 240},
    {"nome": "F7", "tipo": "reiniciar", "de_min": 32, "limite_s": 105},
    {"nome": "F9", "tipo": "perder_alarme", "de_min": 36, "limite_s": 150},
]
DA_PLATAFORMA = {"destruir", "reiniciar", "perder_alarme"}

#: o perfil "sábado" (22/12/2026): as voltas dentro do objecto, com o espaçamento de produção
AVARIAS_SABADO = [
    {"nome": "F1", "tipo": "ficha_erro", "de_min": 6, "ate_min": 8, "limite_s": 195, "jogo": 0},
    {"nome": "F2", "tipo": "ficha_lenta", "de_min": 9, "ate_min": 10, "limite_s": 150, "jogo": 1, "todos": True},
    {"nome": "F3", "tipo": "apl_em_baixo", "de_min": 12, "ate_min": 14, "limite_s": 195},
    {"nome": "F4", "tipo": "r2_falha", "de_min": 16, "ate_min": 17, "limite_s": 135, "jogo": 2},
    {"nome": "F5", "tipo": "volta_morre", "de_min": 19, "limite_s": 120},
    # só com um fecho a correr: o guião espera por ele (`quando`) até 8 min depois do `de_min`
    {"nome": "F6", "tipo": "destruir", "de_min": 25, "ate_min": 33, "limite_s": 75, "quando": "fecho"},
    {"nome": "F8", "tipo": "r2_encrava", "de_min": 35, "segundos": 420, "limite_s": 240},
    {"nome": "F7", "tipo": "reiniciar", "de_min": 44, "limite_s": 105},
    {"nome": "F9", "tipo": "perder_alarme", "de_min": 52, "limite_s": 150},
]
#: (quantos jogos, minuto do apito, duração em minutos): os 3 primeiros são os das avarias de um jogo
VAGAS_SABADO = [(3, 3, 24), (12, 5, 20), (15, 30, 40)]
#: o espaçamento entre fichas de produção (`AMBIENTES.producao.intervalo`)
INTERVALO_PRODUCAO = 1

#: **minutos do apito marcado ao "Jogo Terminado"**, por escalão, para o perfil "dia". Medido só nos
#: SUB-19, a 20/12/2026: 8 jogos de 75 a 96 min, mediana 83, contados até à primeira leitura com o
#: jogo terminado (`medicoes/brutas.json` do DEV). Os outros são suposições, a descer com as partes
#: mais curtas — os Torneios Particulares desse dia deram 70.
DURACAO_POR_ESCALAO = {"ESCOLARES": 60, "BENJAMINS": 60, "SUB-11": 65, "SUB-13": 70, "SUB-15": 75, "SUB-17": 80,
                       "SUB-19": 85}
DURACAO_OUTROS = 85
#: o primeiro apito do dia, em minutos depois do t0: dá tempo de abrir a app e ver os jogos por começar,
#: e põe a volta a ler as fichas de antes do jogo, como num dia verdadeiro
PRIMEIRO_APITO_MIN = 15


def pedir(base: str, chave: str, caminho: str, corpo: dict | None = None) -> tuple[int, dict]:
    dados = json.dumps(corpo).encode() if corpo is not None else None
    r = urllib.request.Request(base + CAMINHO + caminho, data=dados, method="POST" if dados else "GET",
                               headers={"Authorization": f"Bearer {chave}", "Content-Type": "application/json",
                                        "User-Agent": "hoquei-ensaio-avarias"})
    try:
        with urllib.request.urlopen(r, timeout=30, context=CONTEXTO) as resp:
            texto = resp.read().decode()
            return resp.status, (json.loads(texto) if texto.strip() else {})
    except urllib.error.HTTPError as e:
        texto = e.read().decode()
        try:
            return e.code, json.loads(texto)
        except json.JSONDecodeError:
            return e.code, {"erro": texto[:300]}
    # A rede de quem corre o guião não é a do ensaio: o ensaio corre no objecto, na Cloudflare, e
    # continua sem nós. A 23/12/2026 o Mac perdeu o DNS às 18:26 UTC e o guião morreu com um
    # `URLError` a uma hora do fim — o ensaio passou na mesma, mas sem ninguém a registar a última
    # hora, e num ensaio com avarias as que faltassem ficavam por disparar. Agora regista e segue.
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, {"erro": f"sem rede deste lado: {e}"}


def jogos_do_dev(n: int = 3) -> list[dict]:
    """Jogos verdadeiros de um dia já passado, da agenda do DEV: o calendário e a prova deles
    existem no arquivo, e por isso o ensaio exercita também o fecho do jogo e a tabela."""
    with urllib.request.urlopen(urllib.request.Request(AGENDA_DEV, headers={"User-Agent": "hoquei-ensaio-avarias"}),
                                timeout=30, context=CONTEXTO) as r:
        agenda = json.load(r)["jogos"]
    hoje = datetime.now(timezone.utc).date().isoformat()
    bons = [j for j in agenda if j.get("id") and j.get("comp") and j.get("gc") is not None and j.get("data", "") < hoje]
    bons.sort(key=lambda j: (j["data"], j.get("hora") or ""), reverse=True)
    if len(bons) < n:
        raise SystemExit(f"a agenda do DEV só tem {len(bons)} jogos passados com resultado")
    return bons[:n]


def configuracao(agora: datetime, escolhidos: list[dict], perfil: str = "contentor") -> dict:
    t0 = (agora + timedelta(minutes=1)).replace(second=0, microsecond=0)
    if perfil == "sabado":
        horario = [(m, d) for n, m, d in VAGAS_SABADO for _ in range(n)]
        lista = AVARIAS_SABADO
    else:
        horario = [(3, 40), (3, 40), (5, 40)]
        lista = AVARIAS
    jogos = [{"id": j["id"], "inicio": (t0 + timedelta(minutes=horario[i][0])).isoformat(), "duracao_min": horario[i][1]}
             for i, j in enumerate(escolhidos)]
    avarias = []
    for a in lista:
        a = dict(a)
        if "jogo" in a:
            id_jogo = jogos[a["jogo"]]["id"]
            a["jogo"] = id_jogo
            if a["tipo"] == "r2_falha":
                a["chave"] = f"match/{id_jogo}.json"
        avarias.append(a)
    config = {"t0": t0.isoformat(), "jogos": jogos, "avarias": avarias}
    if perfil == "sabado":
        config.update(no_objecto=True, intervalo=INTERVALO_PRODUCAO)
    return config


def jogos_do_dia(dia: str) -> list[dict]:
    """Os jogos de um dia na agenda do DEV, por hora, sem os de hora desconhecida (00:00)."""
    with urllib.request.urlopen(urllib.request.Request(AGENDA_DEV, headers={"User-Agent": "hoquei-ensaio-avarias"}),
                                timeout=30, context=CONTEXTO) as r:
        agenda = json.load(r)["jogos"]
    jogos = [j for j in agenda if j.get("data") == dia and j.get("id") and j.get("hora") and j["hora"] != "00:00"]
    if not jogos:
        raise SystemExit(f"a agenda do DEV não tem jogos com hora a {dia}")
    return sorted(jogos, key=lambda j: (j["hora"], j["id"]))


def _minutos(hora: str) -> int:
    h, m = hora.split(":")[:2]
    return int(h) * 60 + int(m)


def avarias_no_pico(jogos: list[dict], t0: datetime) -> list[dict]:
    """As avarias do sábado, deslocadas para o pico do dia: o F1 aos 6 min do apito com mais jogos a
    decorrer, e os jogos de "um jogo só" (F1, F2, F4) escolhidos entre os que estão a decorrer. O F6
    precisa de um fecho a correr: a janela dele passa para quando acaba o primeiro jogo depois do pico."""
    ini = lambda j: datetime.fromisoformat(j["inicio"])
    fim = lambda j: ini(j) + timedelta(minutes=j["duracao_min"])
    a_decorrer = lambda t: [j for j in jogos if ini(j) <= t < fim(j)]
    pico = max(sorted({ini(j) for j in jogos}), key=lambda t: len(a_decorrer(t + timedelta(seconds=1))))
    vivos = a_decorrer(pico + timedelta(seconds=1))
    desvio = (pico - t0).total_seconds() / 60 - 3          # no sábado, o apito dos primeiros é aos 3 min
    primeiro_fim = min(fim(j) for j in jogos if fim(j) > pico)
    avarias = []
    for a in AVARIAS_SABADO:
        a = dict(a, de_min=round(a["de_min"] + desvio, 2), ate_min=round(a.get("ate_min", a["de_min"] + 1) + desvio, 2))
        if a["nome"] == "F6":
            de = round((primeiro_fim - t0).total_seconds() / 60, 2)
            a.update(de_min=de, ate_min=de + 8)
        if "jogo" in a:
            id_jogo = vivos[a["jogo"]]["id"]
            a["jogo"] = id_jogo
            if a["tipo"] == "r2_falha":
                a["chave"] = f"match/{id_jogo}.json"
        avarias.append(a)
    return avarias


def configuracao_do_dia(agora: datetime, jogos: list[dict], ritmo: float = 1, com_avarias: bool = False) -> dict:
    """O perfil "dia": os jogos verdadeiros de um dia, às mesmas horas uns dos outros, o primeiro apito
    `PRIMEIRO_APITO_MIN` depois do t0, e a duração do escalão de cada um. O `ritmo` divide as horas e
    as durações por igual (mínimo de 4 min, o da validação do Worker)."""
    t0 = (agora + timedelta(minutes=1)).replace(second=0, microsecond=0)
    primeiro = _minutos(jogos[0]["hora"])
    lista = []
    for j in jogos:
        apito = PRIMEIRO_APITO_MIN + (_minutos(j["hora"]) - primeiro) / ritmo
        # sem arredondar ao minuto: a 23/12/2026, a ritmo 2, os 37,5 min de um SUB-15 arredondados para 38
        # encostavam o fim de oito jogos ao apito de outros dois, e o pico de 10/01 passava de 9 para 11
        dur = max(4, round(DURACAO_POR_ESCALAO.get(j.get("cat"), DURACAO_OUTROS) / ritmo, 2))
        lista.append({"id": j["id"], "inicio": (t0 + timedelta(minutes=apito)).isoformat(), "duracao_min": dur})
    config = {"t0": t0.isoformat(), "jogos": lista, "avarias": avarias_no_pico(lista, t0) if com_avarias else [],
              "no_objecto": True, "intervalo": INTERVALO_PRODUCAO}
    return config


def mostrar(config: dict) -> None:
    """O horário do ensaio, minuto a minuto do t0, e o pico: o que se vai ver na app."""
    t0 = datetime.fromisoformat(config["t0"])
    ini = lambda j: datetime.fromisoformat(j["inicio"])
    fim = lambda j: ini(j) + timedelta(minutes=j["duracao_min"])
    for j in config["jogos"]:
        print(f"  {j['id']}  apito {hm(ini(j))} UTC (+{(ini(j) - t0).total_seconds() / 60:g} min), {j['duracao_min']} min")
    marcos = sorted({ini(j) for j in config["jogos"]})
    pico = max(len([j for j in config["jogos"] if ini(j) <= m < fim(j)]) for m in marcos)
    ultimo = max(fim(j) for j in config["jogos"])
    print(f"{len(config['jogos'])} jogos, pico de {pico} ao mesmo tempo, o último acaba às {hm(ultimo)} UTC"
          f" ({(ultimo - t0).total_seconds() / 3600:.1f} h depois do t0)")
    for av in config["avarias"]:
        print(f"  {av['nome']} {av['tipo']:13} aos {av['de_min']:g} min{' (jogo ' + str(av['jogo']) + ')' if 'jogo' in av else ''}")


def hm(t: datetime | None = None) -> str:
    return (t or datetime.now(timezone.utc)).strftime("%H:%M:%S")


def escrever(registo, texto: str) -> None:
    linha = f"{hm()} {texto}"
    print(linha, flush=True)
    registo.write(linha + "\n")
    registo.flush()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--endereco", default=DEV)
    p.add_argument("--jogos", default="", help="ids de jogos passados da agenda do DEV (por omissão, os 3 mais recentes)")
    p.add_argument("--saida", default="ensaio-avarias-relatorio.json")
    p.add_argument("--registo", default="ensaio-avarias.log")
    p.add_argument("--parar", action="store_true")
    p.add_argument("--perfil", choices=["sabado", "contentor", "dia"], default="sabado",
                   help="sabado: 30 jogos, as voltas dentro do objecto (o caminho de produção); "
                        "contentor: os 3 jogos de 20/12, com as voltas no contentor; "
                        "dia: os jogos verdadeiros do --dia, às horas deles")
    p.add_argument("--dia", default="2027-01-09", help="perfil dia: o dia da agenda do DEV a simular")
    p.add_argument("--ritmo", type=float, default=1, help="perfil dia: 2 = o dia em metade do tempo")
    p.add_argument("--com-avarias", action="store_true", help="perfil dia: as avarias do sábado, no pico")
    p.add_argument("--so-mostrar", action="store_true", help="mostra o horário e as avarias, e não começa nada")
    a = p.parse_args(argv)
    chave = os.environ.get("CHAVE_CONTENTOR")
    if not chave and not a.so_mostrar:
        raise SystemExit("falta CHAVE_CONTENTOR no ambiente")
    if a.parar:
        print(pedir(a.endereco, chave, "/parar", {}))
        return 0

    if a.perfil == "dia":
        if not a.ritmo >= 1:
            raise SystemExit("--ritmo: 1 ou mais")
        config = configuracao_do_dia(datetime.now(timezone.utc), jogos_do_dia(a.dia), a.ritmo, a.com_avarias)
    else:
        n = sum(v[0] for v in VAGAS_SABADO) if a.perfil == "sabado" else 3
        if a.jogos:
            escolhidos = [{"id": int(x)} for x in a.jogos.split(",")]
            if len(escolhidos) != n:
                raise SystemExit(f"o perfil {a.perfil} precisa de {n} jogos, e vieram {len(escolhidos)}")
        else:
            escolhidos = jogos_do_dev(n)
        config = configuracao(datetime.now(timezone.utc), escolhidos, a.perfil)
    t0 = datetime.fromisoformat(config["t0"])
    if a.so_mostrar:
        mostrar(config)
        return 0
    with open(a.registo, "a", encoding="utf-8") as reg:
        if a.perfil == "dia":
            escrever(reg, f"o dia {a.dia} a ritmo {a.ritmo:g}, {'com' if a.com_avarias else 'sem'} avarias;"
                          f" prefixo no balde do DEV: ensaio-avarias/<t0>/")
        escrever(reg, f"ensaio de avarias ({a.perfil}{', voltas no objecto a ' + str(config['intervalo']) + ' s' if config.get('no_objecto') else ''}):"
                      f" t0 {hm(t0)} UTC, {len(config['jogos'])} jogos {[j['id'] for j in config['jogos']]}")
        for av in config["avarias"]:
            escrever(reg, f"  {av['nome']} {av['tipo']:13} aos {av['de_min']} min"
                          f"{' (jogo ' + str(av['jogo']) + ')' if 'jogo' in av else ''} — buraco permitido {av['limite_s']} s")
        codigo, r = pedir(a.endereco, chave, "/comecar", config)
        if codigo != 200 or r.get("erro"):
            escrever(reg, f"NÃO COMEÇOU: {codigo} {r}")
            return 1
        escrever(reg, f"começou: {r.get('estado')}{' — semeado ' + json.dumps(r['semeado']) if r.get('semeado') else ''}")

        feitas: set[str] = set()
        if a.perfil == "dia":
            # o último jogo acaba, e o fecho dele ainda tem de correr
            fim = max(datetime.fromisoformat(j["inicio"]) + timedelta(minutes=j["duracao_min"])
                      for j in config["jogos"]) + timedelta(minutes=30)
        else:
            fim = t0 + timedelta(minutes=100 if a.perfil == "sabado" else 70)
        relatorio = {}
        e: dict = {}
        while datetime.now(timezone.utc) < fim:
            agora = datetime.now(timezone.utc)
            espera = 15
            for av in config["avarias"]:
                if av["tipo"] not in DA_PLATAFORMA or av["nome"] in feitas \
                        or agora < t0 + timedelta(minutes=av["de_min"]):
                    continue
                if av.get("quando") == "fecho":
                    # o contentor de um fecho só está de pé uns segundos: pergunta-se mais vezes
                    espera = 5
                    fora = agora >= t0 + timedelta(minutes=av.get("ate_min", av["de_min"] + 1))
                    if not ((e.get("fecho") or {}).get("em_curso")) and not fora:
                        continue
                    if fora:
                        escrever(reg, f"AVARIA {av['nome']}: nenhum fecho a correr até ao minuto {av['ate_min']} — não se disparou")
                        feitas.add(av["nome"])
                        continue
                feitas.add(av["nome"])
                escrever(reg, f"AVARIA {av['nome']} {av['tipo']}: {pedir(a.endereco, chave, '/avaria', {'tipo': av['tipo']})}")
            codigo, e = pedir(a.endereco, chave, "/estado")
            if codigo == 200:
                pr, pu = e.get("progresso") or {}, e.get("pulso") or {}
                escrever(reg, f"{e.get('estado')} {e.get('tarefa')} desde {str(e.get('inicio'))[11:19]}"
                              f" | volta {pr.get('volta')} lidos {pr.get('lidos')} por_ler {pr.get('por_ler')}"
                              f" por_enviar {len(pr.get('por_enviar') or [])} terminados {pr.get('terminados')}"
                              f" | parado {pu.get('parado_s')} | erros {len(e.get('erros') or [])}"
                              f" hist {len(e.get('historico') or [])}"
                              f"{' | fecho a correr' if (e.get('fecho') or {}).get('em_curso') else ''}")
            else:
                escrever(reg, f"/estado respondeu {codigo}: {e}")
            codigo, relatorio = pedir(a.endereco, chave, "/relatorio")
            if codigo == 200 and relatorio.get("acabou"):
                escrever(reg, "o plano do ensaio acabou")
                break
            time.sleep(espera)
        else:
            escrever(reg, "o ensaio passou do tempo — o relatório é o que houver")
            pedir(a.endereco, chave, "/parar", {})
            codigo, relatorio = pedir(a.endereco, chave, "/relatorio")

        with open(a.saida, "w", encoding="utf-8") as f:
            json.dump(relatorio, f, ensure_ascii=False, indent=1)
        v = relatorio.get("veredicto") or {}
        escrever(reg, "VEREDICTO: " + ("PASSOU" if v.get("passou") else "NÃO PASSOU"))
        for j in v.get("jogos", []):
            b = j["pior_buraco"]
            escrever(reg, f"  jogo {j['id']}: {'ok' if j['ok'] else 'FALHA'} — terminado {j['terminado']}, "
                          f"{j['voltas_que_o_leram']} voltas; pior buraco {b['s']} s de {str(b['de'])[11:19]} "
                          f"a {str(b['ate'])[11:19]} (permitido {b['permitido_s']} s, {b['culpa'] or 'sem avaria'})")
        for av in v.get("avarias", []):
            # `disparada` desde 28/12/2026: as da plataforma só acontecem se o pedido daqui chegar lá
            if av.get("disparada") is False:
                escrever(reg, f"  {av['nome']} {av['tipo']}: NÃO DISPARADA — o pedido daqui não chegou ao objecto")
                continue
            escrever(reg, f"  {av['nome']} {av['tipo']}: rasto no /estado {'sim' if av['rasto'] else 'NÃO'}"
                          f"{' — ' + str(av['exemplo'])[:160] if av['exemplo'] else ''}")
        escrever(reg, f"  maior parado fora do encravamento: {v.get('parado_max_s')} s; "
                      f"pedidos à APL: {v.get('pedidos_a_apl')}")
        escrever(reg, f"relatório inteiro em {a.saida}")
        return 0 if v.get("passou") else 1


if __name__ == "__main__":
    sys.exit(main())
