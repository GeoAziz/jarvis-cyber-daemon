#!/bin/bash
set -e
echo "⚙️ Initializing Trainer Node (Mistral-7B)"
docker-compose build trainer-node
docker-compose up -d trainer-node
