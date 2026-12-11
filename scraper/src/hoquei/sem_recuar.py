"""Uma publicação de "só publicar" não pode pôr no ar resultados mais velhos do que os que lá estão.

    uv run python -m hoquei.sem_recuar --destino ../web/static/v1/aplisboa/2026-27

Imprime `recua=true|false` e `porque=...`, no formato que o `$GITHUB_OUTPUT` espera.

## Porque é que isto existe

A 29/11/2026, com os jogos do dia acabados às 21:22, o dono fundiu seis PRs no `main`. Cada
push dispara esta corrida em "só publicar", que constrói a PWA **a partir dos dados
commitados** — e o último commit de dados era das 20:04. Os resultados finais da noite
existiam só no CDN, escritos pelo ciclo ao vivo. Produção voltou duas vezes (21:48 e 21:56)
a mostrar AD OEIRAS 1 – 0 GD SESIMBRA e A STUART HCM 0 – 0 CD PAÇO ARCOS A, os dois "ao vivo",
quando tinham acabado 4 – 0 e 0 – 4. Quem repôs foi o relógio, que relançou o ciclo ao vivo às
21:50, e a ronda das 22:00, que comitou os resultados às 22:03. Nenhum teste podia ter apanhado
isto: o código estava certo, e o que estava velho eram os dados que ele levava.

## A regra

Compara-se a agenda que está no ar com a commitada, jogo a jogo, **sem um pedido à fonte** — a
do ar está no nosso CDN. A publicação recua se houver um jogo em que o ar sabe mais:

- o ar tem resultado e o commit não tem nenhum;
- o ar tem o resultado final e o commit só o tem "ao vivo";
- os dois estão no mesmo estado com marcadores diferentes, e o `meta.json` do ar é mais novo.

O contrário — o commit à frente do ar — é o caso normal e publica-se.

**Em dúvida, publica.** Se a agenda do ar não se ler, segue-se como antes: travar a entrega de
código por causa da nossa própria borda seria trocar um defeito raro por um frequente.

Quando recua, o código não se perde: entra no ar na próxima ronda completa que traga dados,
porque essa constrói a partir da mesma árvore. Quem não puder esperar corre o "PRODUÇÃO ·
Dados e publicação" com `publicar_sempre`, que pede primeiro à fonte (~80 pedidos).
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

NO_AR = "https://hoquei.pages.dev/v1/aplisboa/2026-27"


def _estado(j: dict) -> tuple:
    return (j.get("gc"), j.get("gf"), bool(j.get("ao_vivo")))


def jogos_a_frente(no_ar: list[dict], commitado: list[dict], *,
                   ar_mais_novo: bool) -> list[dict]:
    """Os jogos do ar que uma publicação do commit faria recuar — função pura."""
    por_id = {j["id"]: j for j in commitado if j.get("id") is not None}
    a_frente = []
    for a in no_ar:
        c = por_id.get(a.get("id"))
        # um jogo que o commit não tem veio de uma ronda completa, não do ciclo ao vivo — e
        # um jogo sem resultado no ar não tem nada a perder
        if c is None or a.get("gc") is None or _estado(a) == _estado(c):
            continue
        if c.get("gc") is None:
            a_frente.append(a)
        elif c.get("ao_vivo") and not a.get("ao_vivo"):
            a_frente.append(a)
        elif bool(c.get("ao_vivo")) == bool(a.get("ao_vivo")) and ar_mais_novo:
            a_frente.append(a)
        # o ar "ao vivo" e o commit final: o commit é mais novo, e é ele que deve ir
    return a_frente


def decidir(no_ar: list[dict] | None, commitado: list[dict], *,
            ar_mais_novo: bool) -> tuple[bool, str]:
    """`(recua, porque)`."""
    if no_ar is None:
        return False, "a agenda do ar não se leu — em dúvida, publica"
    a_frente = jogos_a_frente(no_ar, commitado, ar_mais_novo=ar_mais_novo)
    if not a_frente:
        return False, "o ar não tem nenhum resultado que o commit não tenha"
    exemplos = "; ".join(
        f"{j.get('casa')} {j.get('gc')} – {j.get('gf')} {j.get('fora')}" for j in a_frente[:3])
    return True, (f"o ar tem {len(a_frente)} resultado(s) mais novo(s) do que o commit "
                  f"({exemplos})")


def _ler(url: str) -> dict | None:
    try:
        pedido = urllib.request.Request(url, headers={"User-Agent": "hoqueiAPP-ci",
                                                      "Cache-Control": "no-cache"})
        with urllib.request.urlopen(pedido, timeout=20) as r:
            return json.loads(r.read())
    except Exception as e:                       # rede, CDN, JSON — qualquer coisa
        print(f"  {url} não se leu: {e}", file=sys.stderr)
        return None


def le_do_r2(url_meta: str) -> bool:
    """O site no ar serve o `/v1` do R2? A Function do `/v1` di-lo com `X-Dados: r2`.

    **Com os dados no R2 esta verificação deixa de ter razão de ser** (fase 1 de "GitHub só
    código", 30/11/2026): publicar o código já não leva dados nenhuns para o ar, e travar uma
    entrega num dia de jogos seria só atrasá-la. Na dúvida — o site não responde —, `False`, e a
    verificação corre como antes.
    """
    try:
        pedido = urllib.request.Request(url_meta, method="HEAD",
                                        headers={"User-Agent": "hoqueiAPP-ci"})
        with urllib.request.urlopen(pedido, timeout=20) as r:
            return (r.headers.get("X-Dados") or "").strip().lower() == "r2"
    except Exception:
        return False


def _jogos(d: dict | list | None) -> list[dict] | None:
    if d is None:
        return None
    return d["jogos"] if isinstance(d, dict) else d


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--destino", required=True, help="a árvore /v1 commitada")
    p.add_argument("--no-ar", default=NO_AR, help="url ou pasta da árvore no ar, para testar")
    a = p.parse_args(argv)

    destino = Path(a.destino)
    commitado = _jogos(json.loads((destino / "agenda.json").read_text(encoding="utf-8")))
    meta_c = json.loads((destino / "meta.json").read_text(encoding="utf-8"))
    if a.no_ar.startswith("http") and le_do_r2(f"{a.no_ar}/meta.json"):
        print("recua=false")
        print("porque=o site lê os dados do R2: publicar o código não mexe neles")
        return 0
    if a.no_ar.startswith("http"):
        no_ar, meta_a = _jogos(_ler(f"{a.no_ar}/agenda.json")), _ler(f"{a.no_ar}/meta.json")
    else:
        pasta = Path(a.no_ar)
        no_ar = _jogos(json.loads((pasta / "agenda.json").read_text(encoding="utf-8")))
        meta_a = json.loads((pasta / "meta.json").read_text(encoding="utf-8"))

    # ISO 8601 em UTC com o mesmo formato dos dois lados: compara-se como texto
    ar_mais_novo = bool(meta_a) and (meta_a.get("generated_at") or "") > (
        meta_c.get("generated_at") or "")
    recua, porque = decidir(no_ar, commitado or [], ar_mais_novo=ar_mais_novo)
    print(f"recua={'true' if recua else 'false'}")
    print(f"porque={porque}")
    print(f"  → {porque}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
