"""Quem nós dizemos que somos, quando pedimos uma página.

A postura com a fonte exige um `User-Agent` identificável **com contacto** — e o contacto
tem de ser um sítio que responda. Até 10/12/2026 os sete agentes deste projecto apontavam
para `github.com/pmontezinho17/HoqueiApp`, e isso deixa de servir: pela Decisão 8 (fase 4) o
repositório fecha-se, e um repositório privado responde 404 a quem o visite. Um contacto que
dá 404 é pior do que nenhum, porque parece um contacto.

Continua a ser um URL e não um email, pela mesma razão de sempre: um email escrito no código
é spam garantido. O que muda é o destino — o site, que diz o que isto é, tem a atribuição à
fonte no rodapé de todas as páginas e leva ao endereço de suporte.

**O prefixo `hoqueiAPP` não é enfeite**: o contador de produção reconhece os nossos próprios
agentes por ele (`NOSSO` em `web/functions/_middleware.js`) para não os contar como visitas.
Quem criar um agente novo mantém o prefixo, senão o instrumento volta a medir-se a si mesmo —
foi o erro de 09/10/2026, em que ~50 das 150 aberturas estimadas do dia eram o nosso
observador.
"""

#: Onde quem nos vir nos registos nos vai encontrar. O endereço do site vive aqui para o
#: raspador, e em `web/src/lib/sitio.ts` para o cliente: são dois tempos de execução, e por
#: isso dois sítios — quem mudar o domínio muda os dois.
SITIO = "https://hoquei.pages.dev"


def ua(nome: str) -> str:
    """O `User-Agent` de um agente nosso, com o contacto colado.

    >>> ua("hoqueiAPP/0.1")
    'hoqueiAPP/0.1 (+https://hoquei.pages.dev)'
    """
    return f"{nome} (+{SITIO})"
