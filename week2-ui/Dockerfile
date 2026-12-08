# Week 2 Shipment Lab UI — LangGraph triage + MCP console
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOST=0.0.0.0 \
    PORT=8765 \
    USE_MEMORY_CHECKPOINTER=1 \
    USE_LOCAL_LLM=1

WORKDIR /app

RUN useradd -m -u 10001 agent && mkdir -p /app /tmp/agent && chown -R agent:agent /app /tmp/agent

COPY week2-ui/requirements.txt /app/week2-ui/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/week2-ui/requirements.txt

COPY shared /app/shared
COPY week2-langgraph /app/week2-langgraph
COPY week2-mcp-server /app/week2-mcp-server
COPY week2-ui /app/week2-ui

WORKDIR /app/week2-ui
ENV PYTHONPATH=/app:/app/week2-langgraph:/app/week2-mcp-server:/app/week2-ui \
    TMPDIR=/tmp/agent

USER agent
EXPOSE 8765

HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f\"http://127.0.0.1:{os.getenv('PORT','8765')}/api/health\")"

CMD ["sh", "-c", "python -m uvicorn app:app --host 0.0.0.0 --port ${PORT:-8765}"]
