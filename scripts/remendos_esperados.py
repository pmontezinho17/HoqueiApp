"""Os remendos do fecho, como o Python os faz — para o objecto os aplicar igual (20/12/2026, passo 2b.3).

O contentor devolve ao objecto os campos que o fecho mudou nos ficheiros partilhados
(`contentor.remendos`), e o objecto aplica-os ao que está no balde (`worker/raspador/src/remendos.js`).
Cada caso guarda o ficheiro antes, a linha que o contentor escreve no fim, e o ficheiro que o Python
escreveria depois; o `worker/raspador/teste.mjs` exige o mesmo texto, byte a byte. Os decimais da
classificação vão de propósito: foi por eles que a volta do objecto rebentou na primeira noite.

    cd scraper && uv run python ../scripts/remendos_esperados.py
"""
import json
import pathlib

from hoquei import contentor

SAIDA = pathlib.Path(__file__).resolve().parent.parent / "data-samples" / "remendos-esperados.json"


def _texto(chave, d):
    # como o `cli` os escreve: a agenda compacta, o resto com indent=1
    return json.dumps(d, ensure_ascii=False) if chave == "agenda.json" else json.dumps(d, ensure_ascii=False, indent=1)


def casos():
    comp = {"competicao": {"id": 7, "nome": "CAMP. REG. SUB-13 - SÉRIE E"}, "jogos": [{"id": 1, "golos_casa": 2}],
            "classificacao": [{"grupo": "A", "linhas": [{"equipa": "CD PAÇO", "racio": 2.75, "pontos": 3}]}]}
    comp_depois = {**comp, "classificacao": [{"grupo": "A", "linhas": [
        {"equipa": "CD PAÇO", "racio": 0.0, "pontos": 3}, {"equipa": "B", "racio": 1e-07, "pontos": 0}]}],
        "tabela_depois_do_ultimo": "2026-12-21"}
    agenda = {"jogos": [{"id": 1, "comp": 7, "golos_casa": 2}, {"id": 2, "comp": 7}]}
    agenda_depois = {"jogos": [{"id": 1, "comp": 7, "golos_casa": 2, "merito": {"casa": [12, -1], "fora": [11, 0]}},
                               {"id": 2, "comp": 7}]}
    meta = {"generated_at": "2026-12-21T21:00:00+00:00", "pedidos_fonte": 3, "tabelas_incompletas": []}
    meta_depois = {**meta, "generated_at": "2026-12-21T21:05:00+00:00", "tabelas_incompletas": [7]}
    return [("o calendário: a tabela da fonte com decimais, e a marca nova no fim", "comp/7.json", comp, comp_depois),
            ("a agenda: o Mérito de um jogo", "agenda.json", agenda, agenda_depois),
            ("o meta: só as tabelas incompletas", "meta.json", meta, meta_depois)]


def gerar():
    fora = []
    for descricao, chave, antes, depois in casos():
        r = contentor.remendos({chave: antes}, {chave: depois})
        # o `meta` do Python escreve tudo, mas só as tabelas incompletas são do fecho
        esperado = {**antes, "tabelas_incompletas": depois["tabelas_incompletas"]} if chave == "meta.json" else depois
        fora.append({"descricao": descricao, "chave": chave, "antes": _texto(chave, antes),
                     "linha": json.dumps({"fecho": {"remendos": r}}, ensure_ascii=False),
                     "depois": _texto(chave, esperado)})
    return fora


if __name__ == "__main__":
    SAIDA.write_text(json.dumps(gerar(), ensure_ascii=False, indent=1) + "\n")
    print(f"{len(gerar())} casos em {SAIDA}")
