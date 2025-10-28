import redis
from loguru import logger
import json
from typing import Dict, List
import asyncio

from config import REDIS_HOST, REDIS_PORT, REDIS_CHANNEL


class MessageService:
    def __init__(self):
        self.redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            decode_responses=True
        )

    async def publish_anomalies(self, anomalies: List[Dict]):
        """Publish anomalies to Redis pub/sub channel using a thread to avoid
        blocking the event loop.
        """
        try:
            message = {
                "type": "threat_detection",
                "timestamp": anomalies[0].get("detection_time"),
                "anomalies": anomalies
            }

            # Run blocking publish in a thread
            await asyncio.to_thread(self.redis_client.publish, REDIS_CHANNEL, json.dumps(message))
            logger.info("Published %d anomalies to %s", len(anomalies), REDIS_CHANNEL)

        except Exception as e:
            logger.error(f"Failed to publish anomalies: {str(e)}")
            raise