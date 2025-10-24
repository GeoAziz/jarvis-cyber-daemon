FROM pytorch/pytorch:2.1.0-cuda12.1-cudnn8-runtime

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code, config, and shared
COPY src/ ./src/
COPY config/ ./config/
COPY shared/ ./shared/

# Download and cache the DistilBERT model
RUN mkdir -p /app/models/data && \
    python -c "from transformers import AutoModel, AutoTokenizer; \
    t=AutoTokenizer.from_pretrained('distilbert-base-uncased', cache_dir='/app/models/data'); \
    m=AutoModel.from_pretrained('distilbert-base-uncased', cache_dir='/app/models/data'); \
    print('✅ Data node model ready')"

# Environment variables
ENV PYTHONPATH=/app/src \
    MODEL_PATH=/app/models \
    CONFIG_PATH=/app/config \
    MINIO_BUCKET=jarvis

# Create model directory
RUN mkdir -p /app/models

# Run the data node service
ENV PYTHONPATH=/app
CMD ["python", "src/main.py"]
