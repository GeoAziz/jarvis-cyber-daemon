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
    
    async def publish_training_progress(self, job_id: str, epoch: int, total_epochs: int, loss: float):
        """Publish training progress update"""
        try:
            message = {
                "type": "training_progress",
                "job_id": job_id,
                "epoch": epoch,
                "total_epochs": total_epochs,
                "loss": loss
            }
            
            self.redis_client.publish(
                REDIS_CHANNEL,
                json.dumps(message)
            )
            
            logger.info(f"Published training progress for job {job_id}")
            
        except Exception as e:
            logger.error(f"Failed to publish training progress: {str(e)}")
            raise
    
    async def publish_model_deployment(self, model_id: str):
        """Publish model deployment event"""
        try:
            message = {
                "type": "model_deployed",
                "model_id": model_id
            }
            
            self.redis_client.publish(
                REDIS_CHANNEL,
                json.dumps(message)
            )
            
            logger.info(f"Published deployment event for model {model_id}")
            
        except Exception as e:
            logger.error(f"Failed to publish deployment event: {str(e)}")
            raise