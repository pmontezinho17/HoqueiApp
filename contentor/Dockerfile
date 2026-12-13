# O raspador num contentor da Cloudflare — fase 2 de "GitHub só código" (docs/02, Decisão 8).
#
# Etapa 2a (03/12/2026): a imagem só corre o ensaio, uma ronda inteira contra as páginas gravadas
# e com a rede fechada (`hoquei.ensaio`). Nenhum pedido à APL sai daqui até à 2b.
#
# linux/amd64 porque é o que os Containers aceitam (documentação lida a 03/12/2026). Constrói-se a
# partir da raiz do repositório (o `Dockerfile.dockerignore` ao lado deixa entrar só o que a
# imagem usa): `docker build -f contentor/Dockerfile --platform linux/amd64 .`
FROM --platform=linux/amd64 python:3.12-slim

# um `uv` fixo, e o `uv.lock` do repositório com `--frozen`: a imagem corre as mesmas versões
# que o CI testa. **Ainda não construída** (03/12/2026): este portátil não tem Docker — ver o PR.
COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /usr/local/bin/uv

WORKDIR /app
COPY scraper/pyproject.toml scraper/uv.lock scraper/
RUN cd scraper && uv sync --frozen --no-dev --no-install-project
COPY scraper/src scraper/src
COPY data-samples/paginas data-samples/paginas
# um emblema qualquer responde a todos no ensaio
COPY web/static/emblemas/0.webp web/static/emblemas/0.webp
RUN cd scraper && uv sync --frozen --no-dev

WORKDIR /app/scraper
ENV PYTHONUNBUFFERED=1
# o Python do ambiente e não `uv run`: sem rede, o `uv run` não tem nada a ganhar e pode tentar
# sincronizar
CMD [".venv/bin/python", "-m", "hoquei.ensaio", "--destino", "/tmp/ensaio-v1"]
