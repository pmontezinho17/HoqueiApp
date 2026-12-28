"""O `cli despejar` corre do princípio ao fim sobre as amostras gravadas, sem rede.

Esteve partido de 30/09 a 17/12/2026 com cinco nomes indefinidos (R2 em `docs/03-backlog.md`),
e ninguém deu por isso porque nenhum teste o corria: o primeiro `NameError` só aparecia a quem o
lançasse. Este teste é o que faltava — falha com `NameError: name '_quer_tabela' is not defined` no
código de antes.
"""
from __future__ import annotations

import json

from hoquei import cli

from test_ronda import FonteFalsa, PROVAS_NO_TESTE


def test_o_despejo_escreve_as_provas_com_tabela_e_emblemas_nossos(tmp_path, monkeypatch, capsys):
    fonte = FonteFalsa()
    competicoes_reais = cli.competicoes
    monkeypatch.setattr(cli, "Fonte", lambda *a, **k: fonte)
    monkeypatch.setattr(cli, "competicoes", lambda html: competicoes_reais(html)[:PROVAS_NO_TESTE])

    destino = tmp_path / "despejo"
    assert cli.main(["despejar", "--tenant", "aplisboa", "--id-temp", "5",
                     "--destino", str(destino)]) == 0

    indice = json.loads((destino / "competitions.json").read_text())
    assert indice["temporada"] == 5
    assert len(indice["competicoes"]) == PROVAS_NO_TESTE
    # o despejo pede sempre as duas páginas de cada prova: não há tabelas saltadas aqui
    assert fonte.por_tipo == {"competiciones": 1, "calendario": PROVAS_NO_TESTE,
                              "clasificacion": PROVAS_NO_TESTE}

    for p in indice["competicoes"]:
        comp = json.loads((destino / "comp" / f"{p['id']}.json").read_text())
        assert comp["jogos"] and comp["classificacao"]
        logos = [e["logo"] for e in comp["equipas"] if e["logo"]]
        assert logos and all(l.startswith("/emblemas/") for l in logos)
