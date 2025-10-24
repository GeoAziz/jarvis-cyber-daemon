FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y git curl iproute2 net-tools --no-install-recommends && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code and config
COPY src/ ./src/
COPY config/ ./config/

# Environment variables
ENV PYTHONPATH=/app/src \
    CONFIG_PATH=/app/config \
    MINIO_BUCKET=jarvis

# Create necessary directories
RUN mkdir -p /app/data /app/logs

# Expose API port
EXPOSE 8000

# Run the orchestrator service
CMD ["python", "src/main.py"]
