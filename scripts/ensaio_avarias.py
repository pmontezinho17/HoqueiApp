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

DEV = "https://ok4sticks-raspador-dev.torneiopa.workers.dev"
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


def configuracao(agora: datetime, escolhidos: list[dict]) -> dict:
    t0 = (agora + timedelta(minutes=1)).replace(second=0, microsecond=0)
    inicios = [3, 3, 5]
    jogos = [{"id": j["id"], "inicio": (t0 + timedelta(minutes=inicios[i])).isoformat(), "duracao_min": 40}
             for i, j in enumerate(escolhidos)]
    avarias = []
    for a in AVARIAS:
        a = dict(a)
        if "jogo" in a:
            id_jogo = jogos[a["jogo"]]["id"]
            a["jogo"] = id_jogo
            if a["tipo"] == "r2_falha":
                a["chave"] = f"match/{id_jogo}.json"
        avarias.append(a)
    return {"t0": t0.isoformat(), "jogos": jogos, "avarias": avarias}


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
    a = p.parse_args(argv)
    chave = os.environ.get("CHAVE_CONTENTOR")
    if not chave:
        raise SystemExit("falta CHAVE_CONTENTOR no ambiente")
    if a.parar:
        print(pedir(a.endereco, chave, "/parar", {}))
        return 0

    if a.jogos:
        escolhidos = [{"id": int(x)} for x in a.jogos.split(",")]
    else:
        escolhidos = jogos_do_dev()
    config = configuracao(datetime.now(timezone.utc), escolhidos)
    t0 = datetime.fromisoformat(config["t0"])
    with open(a.registo, "a", encoding="utf-8") as reg:
        escrever(reg, f"ensaio de avarias: t0 {hm(t0)} UTC, jogos {[j['id'] for j in config['jogos']]}")
        for av in config["avarias"]:
            escrever(reg, f"  {av['nome']} {av['tipo']:13} aos {av['de_min']} min"
                          f"{' (jogo ' + str(av['jogo']) + ')' if 'jogo' in av else ''} — buraco permitido {av['limite_s']} s")
        codigo, r = pedir(a.endereco, chave, "/comecar", config)
        if codigo != 200 or r.get("erro"):
            escrever(reg, f"NÃO COMEÇOU: {codigo} {r}")
            return 1
        escrever(reg, f"começou: {r.get('estado')}")

        feitas: set[str] = set()
        fim = t0 + timedelta(minutes=70)
        relatorio = {}
        while datetime.now(timezone.utc) < fim:
            agora = datetime.now(timezone.utc)
            for av in config["avarias"]:
                if av["tipo"] in DA_PLATAFORMA and av["nome"] not in feitas \
                        and agora >= t0 + timedelta(minutes=av["de_min"]):
                    feitas.add(av["nome"])
                    escrever(reg, f"AVARIA {av['nome']} {av['tipo']}: {pedir(a.endereco, chave, '/avaria', {'tipo': av['tipo']})}")
            codigo, e = pedir(a.endereco, chave, "/estado")
            if codigo == 200:
                pr, pu = e.get("progresso") or {}, e.get("pulso") or {}
                escrever(reg, f"{e.get('estado')} {e.get('tarefa')} desde {str(e.get('inicio'))[11:19]}"
                              f" | volta {pr.get('volta')} lidos {pr.get('lidos')} por_ler {pr.get('por_ler')}"
                              f" por_enviar {len(pr.get('por_enviar') or [])} terminados {pr.get('terminados')}"
                              f" | parado {pu.get('parado_s')} | erros {len(e.get('erros') or [])}"
                              f" hist {len(e.get('historico') or [])}")
            else:
                escrever(reg, f"/estado respondeu {codigo}: {e}")
            codigo, relatorio = pedir(a.endereco, chave, "/relatorio")
            if codigo == 200 and relatorio.get("acabou"):
                escrever(reg, "o plano do ensaio acabou")
                break
            time.sleep(15)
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
            escrever(reg, f"  {av['nome']} {av['tipo']}: rasto no /estado {'sim' if av['rasto'] else 'NÃO'}"
                          f"{' — ' + str(av['exemplo'])[:160] if av['exemplo'] else ''}")
        escrever(reg, f"  maior parado fora do encravamento: {v.get('parado_max_s')} s; "
                      f"pedidos à APL: {v.get('pedidos_a_apl')}")
        escrever(reg, f"relatório inteiro em {a.saida}")
        return 0 if v.get("passou") else 1


if __name__ == "__main__":
    sys.exit(main())
