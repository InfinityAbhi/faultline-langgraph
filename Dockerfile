FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev
RUN useradd --create-home --uid 10001 app && mkdir -p /app/artifacts && chown -R app:app /app
USER app
ENTRYPOINT ["/app/.venv/bin/faultline"]
