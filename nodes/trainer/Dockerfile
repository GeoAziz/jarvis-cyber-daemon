FROM pytorch/pytorch:2.1.0-cuda12.1-cudnn8-runtime

WORKDIR /app

# Install system dependencies and Ollama
RUN apt-get update && apt-get install -y \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL https://ollama.ai/install.sh | sh

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY config/ ./config/
COPY ../../shared/ ./shared/

# Note: model pulls via Ollama require a running ollama server and cannot
# reliably run during image build. Model provisioning should be done at
# runtime (container startup) or by pre-pulling on the host. The trainer
# will attempt to use models available at `MODEL_PATH` or via the
# configured model loader at runtime.

# Environment variables
ENV PYTHONPATH=/app:/app/src:/app/shared \
    MODEL_PATH=/app/models \
    CONFIG_PATH=/app/config \
    MINIO_BUCKET=jarvis

# Create necessary directories
RUN mkdir -p /app/models /app/data

# Expose API port
EXPOSE 8000

# Run the trainer node service
CMD ["python", "src/main.py"]
