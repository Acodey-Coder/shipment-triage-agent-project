# Secure-ish agent host: resource limits set in compose; ephemeral /tmp; no secrets baked in.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    PREWARM_ON_START=1 \
    USE_MEMORY_CHECKPOINTER=1

WORKDIR /app

# Non-root user
RUN useradd -m -u 10001 agent && mkdir -p /app /tmp/agent && chown -R agent:agent /app /tmp/agent

COPY week4-deploy/requirements.txt /app/week4-deploy/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/week4-deploy/requirements.txt

# Copy only what the API needs (repo layout preserved for imports)
COPY shared /app/shared
COPY week2-langgraph /app/week2-langgraph
COPY week4-deploy /app/week4-deploy

WORKDIR /app/week4-deploy
ENV PYTHONPATH=/app:/app/week2-langgraph:/app/week4-deploy \
    TMPDIR=/tmp/agent

USER agent
EXPOSE 8000

# Railway injects PORT — fall back to 8000 locally.
HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f\"http://127.0.0.1:{os.getenv('PORT','8000')}/health\")"

CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
