# Production image for the support copilot (same pattern works for the other apps).
# Build from repo root:  docker build -f 11_kubernetes/Dockerfile -t support-copilot:dev .

# ---------- stage 1: build dependencies in a throwaway layer ----------
FROM python:3.12-slim AS builder
ENV VIRTUAL_ENV=/opt/venv PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv $VIRTUAL_ENV
ENV PATH="$VIRTUAL_ENV/bin:$PATH"
# Copy requirements first: this layer is cached until requirements change → fast rebuilds.
COPY requirements.txt .
RUN pip install -r requirements.txt

# ---------- stage 2: small runtime image (no compilers, no pip cache) ----------
FROM python:3.12-slim
# Non-root user: if the app is compromised (e.g. via a tool exploit), it can't own the container.
RUN useradd --create-home --uid 10001 app
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY apps/ apps/
USER 10001
EXPOSE 8000

# 2 uvicorn workers per pod; scale out with more pods rather than more workers.
# Graceful shutdown lets in-flight LLM calls finish when Kubernetes stops the pod.
CMD ["uvicorn", "apps.support_copilot.api:app", "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "2", "--timeout-graceful-shutdown", "60", "--proxy-headers"]
