#!/bin/bash
set -e

echo "🚀 Starting JARVIS Cyber Daemon Bootstrap..."

# Load environment variables
if [ -f .env ]; then
    export $(grep -v '^#' .env | xargs)
else
    echo "⚠️ No .env file found, using defaults."
    export ORCHESTRATOR_IP=127.0.0.1
    export REDIS_PORT=6379
    export FASTAPI_PORT=8000
    export MODEL_PATH=/models/mistral-7b
fi

# Step 1: Build all Docker images
echo "🛠 Building Docker images for all nodes..."
docker-compose build

# Step 2: Start Redis + Orchestrator
echo "⚡ Starting Orchestrator + Redis..."
docker-compose up -d redis orchestrator

# Step 3: Start other nodes
for node in data-node threat-node osint-node trainer-node; do
    echo "⚡ Starting ${node}..."
    docker-compose up -d $node
done

# Step 4: Optional - Download Mistral-7B for Trainer Node
if [ ! -d "${MODEL_PATH}" ]; then
    echo "📥 Downloading Mistral-7B model for Trainer Node..."
    mkdir -p ${MODEL_PATH}
    # Replace with your preferred Mistral-7B download command
    # Example using HuggingFace transformers
    docker exec -it trainer-node python -c "
from transformers import AutoModelForCausalLM, AutoTokenizer
model_name = 'mistral-7b'
tokenizer = AutoTokenizer.from_pretrained(model_name)
model = AutoModelForCausalLM.from_pretrained(model_name)
model.save_pretrained('${MODEL_PATH}')
tokenizer.save_pretrained('${MODEL_PATH}')
"
fi

# Step 5: Verify containers
echo "🔍 Verifying all containers..."
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

echo "✅ JARVIS Cyber Daemon bootstrap completed successfully!"
