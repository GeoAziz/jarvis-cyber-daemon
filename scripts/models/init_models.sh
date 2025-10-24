#!/bin/bash

# Model initialization script for JARVIS Cyber Daemon
# This script downloads and sets up the base models

# Set up environment variables
MODELS_DIR="/mnt/jarvis_core/models"
CACHE_DIR="/mnt/jarvis_core/cache"
MODEL_NAME="mistralai/Mistral-7B-v0.1"
QUANTIZATION="4bit"  # Options: 4bit, 8bit, or none

# Create necessary directories
mkdir -p "$MODELS_DIR"
mkdir -p "$CACHE_DIR"

# Check if Python environment is available
if ! command -v python3 &> /dev/null; then
    echo "Python3 is required but not installed."
    exit 1
fi

# Install required packages if not present
pip install --upgrade transformers accelerate bitsandbytes

# Create Python script for model download
cat > download_model.py << EOL
import os
from huggingface_hub import snapshot_download
from transformers import AutoConfig, AutoTokenizer, AutoModelForCausalLM
import torch

def download_model(model_name, models_dir, cache_dir, quantization):
    print(f"Downloading model: {model_name}")
    
    # Download model files
    model_path = os.path.join(models_dir, model_name.split('/')[-1])
    if not os.path.exists(model_path):
        # First, download just the configuration and tokenizer
        config = AutoConfig.from_pretrained(model_name, cache_dir=cache_dir)
        tokenizer = AutoTokenizer.from_pretrained(model_name, cache_dir=cache_dir)
        
        # Save configuration and tokenizer
        os.makedirs(model_path, exist_ok=True)
        config.save_pretrained(model_path)
        tokenizer.save_pretrained(model_path)
        
        # Download model with quantization if specified
        if quantization == "4bit":
            print("Loading model in 4-bit quantization...")
            model = AutoModelForCausalLM.from_pretrained(
                model_name,
                device_map="auto",
                load_in_4bit=True,
                cache_dir=cache_dir
            )
        elif quantization == "8bit":
            print("Loading model in 8-bit quantization...")
            model = AutoModelForCausalLM.from_pretrained(
                model_name,
                device_map="auto",
                load_in_8bit=True,
                cache_dir=cache_dir
            )
        else:
            print("Loading full precision model...")
            model = AutoModelForCausalLM.from_pretrained(
                model_name,
                device_map="auto",
                cache_dir=cache_dir
            )
        
        # Save model
        model.save_pretrained(model_path)
        print(f"Model saved to: {model_path}")
    else:
        print(f"Model already exists at: {model_path}")

if __name__ == "__main__":
    import sys
    
    model_name = sys.argv[1]
    models_dir = sys.argv[2]
    cache_dir = sys.argv[3]
    quantization = sys.argv[4] if len(sys.argv) > 4 else "none"
    
    download_model(model_name, models_dir, cache_dir, quantization)
EOL

# Run the model download script

echo "Starting model download..."
python3 download_model.py "$MODEL_NAME" "$MODELS_DIR" "$CACHE_DIR" "$QUANTIZATION"

# Upload model to MinIO
MINIO_ALIAS="jarvis"
MINIO_BUCKET="models"
MODEL_LOCAL_PATH="$MODELS_DIR/Mistral-7B-v0.1"
MODEL_REMOTE_PATH="$MINIO_ALIAS/$MINIO_BUCKET/mistral-7b"

# Check if mc (MinIO client) is installed
if ! command -v mc &> /dev/null; then
    echo "MinIO client (mc) is required but not installed."
    echo "Install with: wget https://dl.min.io/client/mc/release/linux-amd64/mc && chmod +x mc && sudo mv mc /usr/local/bin/"
    exit 1
fi

# Configure mc alias if not already set
if ! mc alias list | grep -q "$MINIO_ALIAS"; then
    echo "Configuring MinIO client alias..."
    mc alias set "$MINIO_ALIAS" "http://localhost:9000" "minioadmin" "minioadmin"
fi

# Upload model directory to MinIO
echo "Uploading Mistral-7B model to MinIO..."
mc cp --recursive "$MODEL_LOCAL_PATH" "$MODEL_REMOTE_PATH"
echo "Model upload to MinIO complete!"

# Create model registry file
REGISTRY_FILE="$MODELS_DIR/model_registry.json"
if [ ! -f "$REGISTRY_FILE" ]; then
    echo '{
        "models": {
            "mistral-7b": {
                "base_model": "mistralai/Mistral-7B-v0.1",
                "path": "'$MODELS_DIR'/Mistral-7B-v0.1",
                "quantization": "'$QUANTIZATION'",
                "created_at": "'$(date -u +"%Y-%m-%dT%H:%M:%SZ")'",
                "status": "base"
            }
        }
    }' > "$REGISTRY_FILE"
fi

echo "Model initialization complete!"