FROM pytorch/pytorch:2.1.0-cuda12.1-cudnn8-runtime

WORKDIR /app

# Install system dependencies
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y \
    git \
    curl \
    chromium-driver \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
ENV PIP_DISABLE_PIP_VERSION_CHECK=1
# Increase pip timeout and retries for slow networks
RUN pip install --no-cache-dir --timeout 300 --retries 5 -r requirements.txt

# Copy source code and config
COPY src/ ./src/
COPY config/ ./config/

# Download and cache the Flan-T5 model
RUN python -c "from transformers import AutoModelForSeq2SeqLM, AutoTokenizer; \
    t=AutoTokenizer.from_pretrained('google/flan-t5-base'); \
    m=AutoModelForSeq2SeqLM.from_pretrained('google/flan-t5-base'); \
    print('✅ OSINT model ready')"

# Environment variables
ENV PYTHONPATH=/app/src \
    MODEL_PATH=/app/models \
    CONFIG_PATH=/app/config \
    MINIO_BUCKET=jarvis \
    CHROME_BIN=/usr/bin/chromium

# Create necessary directories
RUN mkdir -p /app/models /app/data

# Expose API port
EXPOSE 8000

# Run the OSINT node service
CMD ["python", "src/main.py"]
