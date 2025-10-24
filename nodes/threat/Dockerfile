FROM pytorch/pytorch:2.1.0-cuda12.1-cudnn8-runtime

WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    # Add universe repository for some packages
    apt-get install -y software-properties-common && \
    add-apt-repository universe && \
    # Update again after adding repository
    apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y \
    git \
    curl \
    tcpdump \
    tshark \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code and config
COPY src/ ./src/
COPY config/ ./config/

# Download and cache the Falcon model
RUN python -c "from transformers import AutoModelForCausalLM, AutoTokenizer; \
    t=AutoTokenizer.from_pretrained('tiiuae/falcon-7b-instruct'); \
    m=AutoModelForCausalLM.from_pretrained('tiiuae/falcon-7b-instruct'); \
    print('✅ Threat node model ready')"

# Environment variables
ENV PYTHONPATH=/app/src \
    MODEL_PATH=/app/models \
    CONFIG_PATH=/app/config \
    MINIO_BUCKET=jarvis

# Create necessary directories
RUN mkdir -p /app/models /app/data

# Expose API port
EXPOSE 8000

# Run the threat node service
CMD ["python", "src/main.py"]
