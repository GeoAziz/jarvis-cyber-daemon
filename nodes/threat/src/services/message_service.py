import redis
from loguru import logger
import json
from typing import Dict, List

from config import REDIS_HOST, REDIS_PORT, REDIS_CHANNEL

class MessageService:
    def __init__(self):
        self.redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            decode_responses=True
        )
    
    def publish_anomalies(self, anomalies: List[Dict]):
        """Publish anomalies to Redis pub/sub channel"""
        try:
            message = {
                "type": "threat_detection",
                "timestamp": anomalies[0]["detection_time"],
                "anomalies": anomalies
            }
            
            self.redis_client.publish(
                REDIS_CHANNEL,
                json.dumps(message)
            )
            
            logger.info(f"Published {len(anomalies)} anomalies")
            
        except Exception as e:
            logger.error(f"Failed to publish anomalies: {str(e)}")
            raise