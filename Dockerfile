# syntax=docker/dockerfile:1
# Imagen del orquestador: corre igual en local, en Docker y en AWS Lambda (vía Lambda Web Adapter).

# ---------- Etapa 1: dependencias ----------
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---------- Etapa 2: runtime mínimo, sin root ----------
FROM python:3.12-slim AS runtime
# Lambda Web Adapter: convierte invocaciones de Lambda en HTTP hacia uvicorn (sin cambiar el código).
COPY --from=public.ecr.aws/awsguru/aws-lambda-adapter:0.8.4 /lambda-adapter /opt/extensions/lambda-adapter

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    AWS_LWA_PORT=8080 \
    AWS_LWA_READINESS_CHECK_PATH=/healthz \
    OPSCLOUD_LOCAL_STORE=/tmp/opscloud_store.json \
    OPSCLOUD_LOCAL_OUTBOX=/tmp/opscloud_outbox.jsonl

# Parches de seguridad del SO sobre la imagen base (cierra CVEs con fix disponible, p. ej. libzstd1)
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=app:app tools/ tools/
COPY --chown=app:app orchestrator/ orchestrator/
COPY --chown=app:app data/synthetic/ data/synthetic/

USER 10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=2).status==200 else 1)"
CMD ["uvicorn", "orchestrator.app.main:app", "--host", "0.0.0.0", "--port", "8080"]
