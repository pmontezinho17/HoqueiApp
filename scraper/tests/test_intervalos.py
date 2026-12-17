"""O resumo do intervalo por escalão — ver `hoquei.intervalos`."""
from datetime import datetime
from zoneinfo import ZoneInfo

from hoquei import intervalos

LX = ZoneInfo("Europe/Lisbon")


def linha(t, id, evento, escalao="SUB-15", de=None):
    return {"t": datetime(2026, 12, 20, *t, tzinfo=LX).isoformat(), "id": id, "escalao": escalao,
            "evento": evento, "de": de}


def test_a_mediana_por_escalao():
    linhas = [linha((10, 0), 1, "entrou"), linha((10, 10), 1, "saiu"),
              linha((11, 0), 2, "entrou"), linha((11, 12), 2, "saiu"),
              linha((12, 0), 3, "entrou"), linha((12, 30), 3, "saiu"),
              linha((10, 0), 4, "entrou", "SUB-19"), linha((10, 15), 4, "saiu", "SUB-19")]
    r = intervalos.por_escalao(linhas)
    assert r["SUB-15"] == {"intervalos": 3, "jogos": 3, "mediana_min": 12.0,
                           "minimo_min": 10.0, "maximo_min": 30.0}
    assert r["SUB-19"]["mediana_min"] == 15.0


def test_os_tres_intervalos_dos_escolares_contam_num_jogo_so():
    l = [linha((10, 0), 7, "entrou", "ESCOLARES"), linha((10, 3), 7, "saiu", "ESCOLARES"),
         linha((10, 20), 7, "entrou", "ESCOLARES"), linha((10, 30), 7, "saiu", "ESCOLARES"),
         linha((10, 50), 7, "entrou", "ESCOLARES"), linha((10, 53), 7, "saiu", "ESCOLARES")]
    r = intervalos.por_escalao(l)["ESCOLARES"]
    assert (r["intervalos"], r["jogos"], r["mediana_min"]) == (3, 1, 3.0)


def test_um_intervalo_sem_saida_ou_longo_de_mais_nao_conta():
    l = [linha((10, 0), 1, "entrou"),                                  # o ciclo caiu a meio
         linha((11, 0), 2, "entrou"), linha((12, 0), 2, "saiu"),       # 60 min: jogo parado
         linha((13, 0), 3, "saiu")]                                    # saída sem entrada
    assert intervalos.por_escalao(l) == {}


def test_o_registo_so_escreve_nas_mudancas(tmp_path):
    c = tmp_path / "m" / "i.jsonl"
    agora = datetime(2026, 12, 20, 10, 0, tzinfo=LX)
    j = {"id": 1, "cat": "SUB-13"}
    assert not intervalos.registar(c, j, "1ª Parte", "1ª Parte", agora)
    assert intervalos.registar(c, j, "1ª Parte", "Intervalo", agora)
    assert not intervalos.registar(c, j, "Intervalo", "Intervalo", agora)
    assert intervalos.registar(c, j, "Intervalo", "2ª Parte", agora)
    assert [x["evento"] for x in intervalos.ler(c)] == ["entrou", "saiu"]
