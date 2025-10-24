#!/bin/bash
set -e
echo "🧠 Initializing Data Node"
docker-compose build data-node
docker-compose up -d data-node
