#!/bin/bash
set -e
echo "🛡️ Initializing Threat Node"
docker-compose build threat-node
docker-compose up -d threat-node
