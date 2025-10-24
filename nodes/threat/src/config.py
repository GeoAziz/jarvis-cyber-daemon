import os
from dotenv import load_dotenv

load_dotenv()

# Node Configuration
NODE_ROLE = os.getenv("NODE_ROLE", "threat")
NODE_ID = os.getenv("NODE_ID", "threat-1")

# API Configuration
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))

# Storage Configuration
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "minio:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "threat-data")

# MongoDB Configuration
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongodb:27017")
MONGO_DB = os.getenv("MONGO_DB", "jarvis")

# Redis Configuration
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_CHANNEL = os.getenv("REDIS_CHANNEL", "threat-events")

# Network Configuration
INTERFACE = os.getenv("CAPTURE_INTERFACE", "eth0")
PCAP_DIR = os.getenv("PCAP_DIR", "/app/data/pcaps")