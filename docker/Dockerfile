FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPYCACHEPREFIX=/tmp/pycache

WORKDIR /workspace

RUN apt-get update \
    && apt-get install -y --no-install-recommends git curl \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 worker

# Install the project (and its dev extras) from pyproject so the container runs
# exactly what CI runs; no hand-maintained dependency list that can drift.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e ".[dev]"

# Files the suite reads: rules/skills/agents, MCP config, verifier scripts,
# ADRs, and the example plans.
COPY tests ./tests
COPY config ./config
COPY docker/postgres ./docker/postgres
COPY examples ./examples
COPY scripts ./scripts
COPY docs ./docs
COPY .claude ./.claude
COPY .mcp.json compose.yaml CLAUDE.md ./
COPY evidence ./evidence

RUN chown -R worker:worker /workspace

USER worker

CMD ["pytest", "-q", "-p", "no:cacheprovider"]
