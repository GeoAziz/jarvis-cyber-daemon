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

echo "✅ Orchestrator is live on port ${FASTAPI_PORT:-8000}"
    
# Start orchestrator + Redis
docker-compose up -d orchestrator redis

# Wait for orchestrator health endpoint
echo "⏳ Waiting for orchestrator health endpoint..."
for i in {1..10}; do
  sleep 3
  if curl -fs http://localhost:${FASTAPI_PORT:-8000}/health > /dev/null; then
    echo "✅ Orchestrator health check passed!"
    break
  fi
  if [ $i -eq 10 ]; then
    echo "❌ Orchestrator health check failed. Printing logs:"
    docker-compose logs orchestrator
    exit 1
  fi
done

echo "✅ Orchestrator is live on http://localhost:${FASTAPI_PORT:-8000}/health"
