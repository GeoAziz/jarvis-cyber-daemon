#!/bin/bash
set -e
echo "🌐 Initializing OSINT Node"
docker-compose build osint-node
docker-compose up -d osint-node
