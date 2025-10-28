import os
import random
import time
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

            # Publish with retries + exponential backoff and optional jitter.
            payload = json.dumps(message)

            max_retries = int(os.getenv("REDIS_PUBLISH_MAX_RETRIES", "3"))
            backoff_base = float(os.getenv("REDIS_PUBLISH_BACKOFF_BASE", "0.5"))
            jitter = float(os.getenv("REDIS_PUBLISH_BACKOFF_JITTER", "0.1"))
            use_streams = os.getenv("USE_REDIS_STREAMS", "false").lower() in ("1", "true", "yes")
            stream_name = os.getenv("REDIS_ALERT_STREAM", "alerts-stream")

            last_exc = None
            for attempt in range(1, max_retries + 1):
                publish_ok = False
                try:
                    # Try pubsub publish
                    await asyncio.to_thread(self.redis_client.publish, REDIS_CHANNEL, payload)
                    publish_ok = True
                    logger.info("Published %d anomalies to pubsub channel %s (attempt %d)", len(anomalies), REDIS_CHANNEL, attempt)
                except Exception as e:
                    last_exc = e
                    logger.warning(f"Redis pubsub publish failed (attempt {attempt}): {e}")

                if use_streams:
                    try:
                        await asyncio.to_thread(self.redis_client.xadd, stream_name, {"message": payload})
                        publish_ok = True
                        logger.info("Appended %d anomalies to Redis stream %s (attempt %d)", len(anomalies), stream_name, attempt)
                    except Exception as e:
                        last_exc = e
                        logger.warning(f"Redis XADD to stream failed (attempt {attempt}): {e}")

                if publish_ok:
                    return True

                # Backoff before next attempt
                if attempt < max_retries:
                    sleep_for = backoff_base * (2 ** (attempt - 1))
                    # add jitter
                    sleep_for = sleep_for + random.uniform(-jitter, jitter)
                    sleep_for = max(0.0, sleep_for)
                    logger.info("Retrying publish in %.2fs (attempt %d/%d)", sleep_for, attempt, max_retries)
                    await asyncio.sleep(sleep_for)

            # If we reach here, all attempts failed
            logger.error("All publish attempts failed after %d tries", max_retries)
            raise RuntimeError(f"Failed to publish anomalies to Redis after {max_retries} attempts: {last_exc}")

        except Exception as e:
            logger.error(f"Failed to publish anomalies: {str(e)}")
            raise