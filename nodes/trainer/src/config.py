import os
from dotenv import load_dotenv

load_dotenv()

# Node Configuration
NODE_ROLE = os.getenv("NODE_ROLE", "trainer")
NODE_ID = os.getenv("NODE_ID", "trainer-1")

# API Configuration
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))

# Storage Configuration
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "minio:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "models")

# MongoDB Configuration
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongodb:27017")
MONGO_DB = os.getenv("MONGO_DB", "jarvis")

# Redis Configuration
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_CHANNEL = os.getenv("REDIS_CHANNEL", "training-events")

# Training Configuration
MODEL_DIR = os.getenv("MODEL_DIR", "/app/models")
DATASET_DIR = os.getenv("DATASET_DIR", "/app/data")
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "32"))
WARMUP_STEPS = 100
LEARNING_RATE = float(os.getenv("LEARNING_RATE", "0.001"))
NUM_EPOCHS = int(os.getenv("NUM_EPOCHS", "10"))
MAX_LENGTH = int(os.getenv("MAX_LENGTH", "512"))
GRADIENT_ACCUMULATION_STEPS = int(os.getenv("GRADIENT_ACCUMULATION_STEPS", "1"))