FROM ghcr.io/astral-sh/uv:0.11.7 AS uv
FROM python:3.12-slim-bookworm AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH="/app/.venv/bin:$PATH"
WORKDIR /app

FROM base AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project
COPY src/pterodactyl_mcp/ src/pterodactyl_mcp/
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable

FROM base
COPY --from=build /app/.venv /app/.venv
ARG IMAGE_TAG
LABEL org.opencontainers.image.version=$IMAGE_TAG
ENV MCP_HOST=0.0.0.0 HOME=/tmp
USER 10001:10001
ENTRYPOINT ["pterodactyl-mcp"]
EXPOSE 8000
