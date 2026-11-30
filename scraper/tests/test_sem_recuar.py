"""Uma publicação de "só publicar" não recua os resultados que estão no ar (29/11/2026).

Os dois instantâneos em `data-samples/sem-recuar/` são os jogos de 29/11/2026 dos commits de
dados das 20:04 e das 22:03. Às 21:48 e às 21:56 o ar tinha os resultados das 22:03 — escritos
pelo ciclo ao vivo — e o merge de seis PRs publicou duas vezes os das 20:04: AD OEIRAS 1 – 0 e
A STUART HCM 0 – 0, os dois "ao vivo", em vez de 4 – 0 e 0 – 4.
"""
import json
from pathlib import Path

from hoquei.sem_recuar import decidir, jogos_a_frente, main

AMOSTRAS = Path(__file__).resolve().parents[2] / "data-samples" / "sem-recuar"


def jogos(nome: str) -> list[dict]:
    return json.loads((AMOSTRAS / nome / "agenda.json").read_text(encoding="utf-8"))["jogos"]


def jogo(**extra):
    return {"id": 1, "casa": "A", "fora": "B", "gc": None, "gf": None, **extra}


class TestONoiteDe29De11:
    def test_publicar_o_commit_das_20_04_por_cima_do_ar_das_22_03_recua(self):
        recua, porque = decidir(jogos("2203"), jogos("2004"), ar_mais_novo=True)
        assert recua
        assert "AD OEIRAS 4 – 0 GD SESIMBRA" in porque
        assert "A STUART HCM 0 – 4 CD PAÇO ARCOS A" in porque

    def test_sao_exactamente_os_dois_jogos_que_voltaram_atras(self):
        ids = {j["id"] for j in jogos_a_frente(jogos("2203"), jogos("2004"), ar_mais_novo=True)}
        assert ids == {9854, 9884}

    def test_o_caso_normal_e_o_commit_a_frente_do_ar(self):
        """A ronda das 22:00 comitou e publicou por cima do ar das 20:04: é para isso que existe."""
        assert not decidir(jogos("2004"), jogos("2203"), ar_mais_novo=False)[0]

    def test_depois_da_ronda_o_ar_e_o_commit_sao_iguais(self):
        assert not decidir(jogos("2203"), jogos("2203"), ar_mais_novo=False)[0]

    def test_o_comando_le_as_duas_arvores(self, tmp_path, capsys):
        assert main(["--destino", str(AMOSTRAS / "2004"), "--no-ar", str(AMOSTRAS / "2203")]) == 0
        saida = capsys.readouterr().out
        assert "recua=true" in saida
        main(["--destino", str(AMOSTRAS / "2203"), "--no-ar", str(AMOSTRAS / "2004")])
        assert "recua=false" in capsys.readouterr().out


class TestAsRegras:
    def test_o_ar_ao_vivo_e_o_commit_final_publica(self):
        """O commit acabou o jogo depois de o ciclo ao vivo o ter escrito: o commit é o mais novo."""
        ar = [jogo(gc=1, gf=0, ao_vivo=True)]
        commit = [jogo(gc=2, gf=0)]
        assert not decidir(ar, commit, ar_mais_novo=True)[0]

    def test_o_ar_com_resultado_e_o_commit_sem_nenhum_recua(self):
        assert decidir([jogo(gc=1, gf=0, ao_vivo=True)], [jogo()], ar_mais_novo=False)[0]

    def test_dois_finais_diferentes_decide_o_meta_mais_novo(self):
        """Uma correcção da APL que chegou primeiro ao ar, ou primeiro ao commit."""
        ar, commit = [jogo(gc=3, gf=2)], [jogo(gc=3, gf=1)]
        assert decidir(ar, commit, ar_mais_novo=True)[0]
        assert not decidir(ar, commit, ar_mais_novo=False)[0]

    def test_um_jogo_que_o_commit_nao_tem_nao_conta(self):
        """Jogos novos vêm de rondas completas, que comitam: não é o que o ciclo ao vivo deixa."""
        assert not decidir([jogo(id=99, gc=1, gf=1)], [jogo()], ar_mais_novo=True)[0]

    def test_em_duvida_publica(self):
        """Travar uma entrega de código porque a nossa borda não respondeu seria o defeito pior."""
        recua, porque = decidir(None, [jogo()], ar_mais_novo=False)
        assert not recua and "em dúvida" in porque


def test_todos_os_passos_de_so_publicar_obedecem_ao_recuo():
    """Um passo novo de "só publicar" que esqueça a verificação volta a abrir o buraco de 29/11.

    Lido como texto: o projecto não tem um leitor de YAML, e não vale uma dependência para isto.
    """
    fluxo = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "dados.yml"
    condicoes = [linha.strip() for linha in fluxo.read_text(encoding="utf-8").splitlines()
                 if linha.strip().startswith("if:") and "env.SO_PUBLICAR == 'true'" in linha]
    # o próprio passo de verificação, e o retrato do R2 — que só lê o disco — correm antes dela
    antes = {"if: env.SO_PUBLICAR == 'true'",
             "if: env.TEM_R2 == 'true' && (steps.pede.outputs.correr == 'true' "
             "|| env.SO_PUBLICAR == 'true')"}
    depois = [c for c in condicoes if c not in antes]
    # as quatro que constroem e publicam, e o envio do pré-jogo ao R2
    assert len(depois) == 5, depois
    for c in depois:
        assert "steps.recuo.outputs.recua != 'true'" in c, c


def test_com_o_site_a_ler_do_r2_nao_trava_a_entrega(monkeypatch, capsys):
    """Publicar código já não leva dados: a verificação diz que não recua, sem ler agenda nenhuma."""
    import hoquei.sem_recuar as m
    monkeypatch.setattr(m, "le_do_r2", lambda url: True)
    monkeypatch.setattr(m, "_ler", lambda url: (_ for _ in ()).throw(AssertionError("não devia ler")))
    assert main(["--destino", str(AMOSTRAS / "2004"), "--no-ar", "https://hoquei.pages.dev/v1/x"]) == 0
    assert "recua=false" in capsys.readouterr().out
