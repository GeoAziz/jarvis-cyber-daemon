from pydantic_settings import BaseSettings
from typing import Optional, ClassVar, Dict

class Settings(BaseSettings):
    # Node Configuration
    NODE_ROLE: str = "orchestrator"
    ORCHESTRATOR_IP: str = "10.42.0.6"
    API_PORT: int = 8000
    LOG_LEVEL: str = "INFO"
    LOG_PATH: str = "/app/logs"

    # Redis Configuration
    REDIS_HOST: str = "redis"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = "supersecret"

    # MinIO Configuration
    MINIO_ENDPOINT: str = "minio:9000"
    MINIO_ACCESS_KEY: str = "jarvis"
    MINIO_SECRET_KEY: str = "supersecret"
    MINIO_BUCKET: str = "jarvis"

    # MongoDB Configuration
    MONGO_URI: str = "mongodb://jarvis:supersecret@mongodb:27017/"
    MONGO_DB: str = "jarvis"

    # Node Registry (not a model field)
    NODES: ClassVar[Dict[str, Dict[str, str]]] = {
        "data": {"port": 8003, "ip": "10.42.0.2"},
        "threat": {"port": 8002, "ip": "10.42.0.3"},
        "osint": {"port": 8001, "ip": "10.42.0.4"},
        "trainer": {"port": 8004, "ip": "10.42.0.5"}
    }

    class Config:
        env_file = ".env"

settings = Settings()