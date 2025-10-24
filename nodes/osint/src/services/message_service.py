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
    
    async def publish_findings(self, scan_id: str, findings: List[Dict]):
        """Publish findings to Redis pub/sub channel"""
        try:
            message = {
                "type": "osint_findings",
                "scan_id": scan_id,
                "findings": findings
            }
            
            self.redis_client.publish(
                REDIS_CHANNEL,
                json.dumps(message)
            )
            
            logger.info(f"Published findings for scan {scan_id}")
            
        except Exception as e:
            logger.error(f"Failed to publish findings: {str(e)}")
            raise