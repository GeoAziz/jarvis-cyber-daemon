FROM pytorch/pytorch:2.1.0-cuda12.1-cudnn8-runtime

ARG USER=appuser
ARG UID=1000
ARG GID=1000

WORKDIR /app

# Install system dependencies (minimal) and create non-root user
RUN apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        git \
        curl \
        tcpdump \
        tshark \
        tini \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g ${GID} ${USER} || true \
    && useradd -m -u ${UID} -g ${GID} -s /bin/bash ${USER} || true

# Copy requirements and install dependencies into a virtualenv for isolation
COPY requirements.txt /app/requirements.txt
RUN python -m venv /opt/venv && \
    /opt/venv/bin/pip install --upgrade pip setuptools wheel && \
    /opt/venv/bin/pip install --no-cache-dir -r /app/requirements.txt

# Copy source code and config
COPY src/ ./src/
COPY config/ ./config/
COPY shared/ ./shared/

# Environment variables
ENV PATH="/opt/venv/bin:${PATH}"
ENV PYTHONPATH=/app:/app/src \
    MODEL_PATH=/app/models \
    CONFIG_PATH=/app/config \
    MINIO_BUCKET=jarvis

# Create necessary directories and set ownership to non-root user
RUN mkdir -p /app/models /app/data /app/logs && chown -R ${UID}:${GID} /app

# Expose API port and add a healthcheck
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -f http://localhost:8000/health || exit 1

# Switch to non-root user
USER ${USER}
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
