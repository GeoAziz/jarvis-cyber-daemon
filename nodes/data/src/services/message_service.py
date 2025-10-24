import redis
from loguru import logger
import json
from typing import Dict

from config import REDIS_HOST, REDIS_PORT, REDIS_CHANNEL

class MessageService:
    def __init__(self):
        self.redis_client = redis.Redis(
            host=REDIS_HOST,
            port=REDIS_PORT,
            decode_responses=True
        )
    
    async def publish_processing_complete(self, dataset_id: str, stats: Dict):
        """Publish dataset processing completion event"""
        try:
            message = {
                "type": "dataset_processed",
                "dataset_id": dataset_id,
                "statistics": stats
            }
            
            self.redis_client.publish(
                REDIS_CHANNEL,
                json.dumps(message)
            )
            
            logger.info(f"Published processing completion for dataset {dataset_id}")
            
        except Exception as e:
            logger.error(f"Failed to publish processing completion: {str(e)}")
            raise