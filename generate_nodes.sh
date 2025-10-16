#!/bin/bash
set -e

echo "🛠 Generating Dockerfiles and requirements.txt for all nodes..."

# Orchestrator
mkdir -p orchestrator-node
cat > orchestrator-node/Dockerfile <<'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y curl git && rm -rf /var/lib/apt/lists/*
COPY src/ /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8000
CMD ["python", "main.py"]
EOF

cat > orchestrator-node/requirements.txt <<'EOF'
fastapi
uvicorn
pydantic
redis
loguru
rich
python-dotenv
EOF

# Data Node
mkdir -p data-node
cat > data-node/Dockerfile <<'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y curl git && rm -rf /var/lib/apt/lists/*
COPY src/ /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8000
CMD ["python", "main.py"]
EOF

cat > data-node/requirements.txt <<'EOF'
pandas
numpy
requests
beautifulsoup4
loguru
rich
python-dotenv
EOF

# Threat Node
mkdir -p threat-node
cat > threat-node/Dockerfile <<'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y nmap tshark tcpdump && rm -rf /var/lib/apt/lists/*
COPY src/ /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8000
CMD ["python", "main.py"]
EOF

cat > threat-node/requirements.txt <<'EOF'
scapy
pyshark
watchdog
cryptography
loguru
rich
python-dotenv
EOF

# OSINT Node
mkdir -p osint-node
cat > osint-node/Dockerfile <<'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y curl git wget chromium chromium-driver && rm -rf /var/lib/apt/lists/*
COPY src/ /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8000
CMD ["python", "main.py"]
EOF

cat > osint-node/requirements.txt <<'EOF'
requests
beautifulsoup4
selenium
scrapy
tweepy
loguru
rich
python-dotenv
EOF

# Trainer Node
mkdir -p trainer-node
cat > trainer-node/Dockerfile <<'EOF'
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y git wget && rm -rf /var/lib/apt/lists/*
COPY src/ /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8000
CMD ["python", "main.py"]
EOF

cat > trainer-node/requirements.txt <<'EOF'
torch
transformers
datasets
accelerate
ollama
loguru
rich
python-dotenv
EOF

echo "✅ All Dockerfiles and requirements.txt files have been created/updated."
