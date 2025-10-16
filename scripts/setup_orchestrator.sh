#!/bin/bash
set -e

echo "🚀 Initializing Orchestrator Node – DevMahnX"

# Load environment
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
else
  echo "⚠️ No .env file found, using defaults."
fi

# Pull base images
docker pull python:3.11-slim
docker pull redis:latest

# Build orchestrator Docker image
docker-compose build orchestrator

# Start orchestrator + Redis
docker-compose up -d orchestrator redis

echo "✅ Orchestrator is live on port ${FASTAPI_PORT:-8000}"
