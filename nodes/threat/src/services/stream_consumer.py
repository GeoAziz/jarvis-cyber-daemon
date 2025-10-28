"""Redis Streams consumer group with pending message recovery.

This consumer implements a simple pattern:
 - Ensure consumer group exists (XGROUP CREATE ...)
 - Read messages via XREADGROUP
 - On startup claim pending messages that are idle for longer than
   a configurable threshold using XPENDING + XCLAIM, process and XACK them.

The consumer is intentionally small and avoids crashing on missing redis
dependency; it is suitable for use from an async runner or background task.
"""
import os
import time
import asyncio
import json
from typing import Callable, List, Dict, Any
from loguru import logger

try:
    import redis
except Exception:
    redis = None

# Config via env
STREAM_NAME = os.getenv("REDIS_ALERT_STREAM", "alerts-stream")
CONSUMER_GROUP = os.getenv("REDIS_CONSUMER_GROUP", "alerts-group")
CONSUMER_NAME = os.getenv("REDIS_CONSUMER_NAME", f"consumer-{os.getpid()}")
READ_COUNT = int(os.getenv("REDIS_STREAM_READ_COUNT", "10"))
PENDING_IDLE_MS = int(os.getenv("REDIS_STREAM_PENDING_IDLE_MS", "60000"))
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))


class StreamConsumer:
    def __init__(self, process_fn: Callable[[str, Dict[str, Any]], bool], redis_client=None):
        """process_fn(stream, message_dict) -> bool indicating success"""
        self.process_fn = process_fn
        self.redis_client = redis_client
        if self.redis_client is None:
            if redis is None:
                raise RuntimeError("redis-py not available")
            self.redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

    def ensure_group(self):
        """Create consumer group if it doesn't exist (id=0 to read all)"""
        try:
            # XGROUP CREATE <stream> <groupname> 0 MKSTREAM
            self.redis_client.xgroup_create(STREAM_NAME, CONSUMER_GROUP, id='0', mkstream=True)
            logger.info("Created consumer group %s on stream %s", CONSUMER_GROUP, STREAM_NAME)
        except Exception as e:
            # If group exists, Redis raises an error; ignore
            if "BUSYGROUP" in str(e):
                logger.debug("Consumer group already exists: %s", CONSUMER_GROUP)
            else:
                logger.warning("Failed to ensure consumer group: %s", e)

    async def claim_pending(self):
        """Claim pending messages that are idle longer than PENDING_IDLE_MS."""
        try:
            # XPENDING <stream> <group> - returns summary; we use range to find pending ids
            pending = self.redis_client.xpending_range(STREAM_NAME, CONSUMER_GROUP, min='-', max='+', count=100)
            to_claim = []
            now_ms = int(time.time() * 1000)
            for entry in pending:
                # entry: (message_id, consumer, idle_ms, deliveries)
                message_id = entry['message_id'] if isinstance(entry, dict) and 'message_id' in entry else entry[0]
                idle = int(entry['idle']) if isinstance(entry, dict) and 'idle' in entry else int(entry[2])
                if idle >= PENDING_IDLE_MS:
                    to_claim.append(message_id)

            if to_claim:
                # XCLAIM <stream> <group> <consumer> <min-idle-time> <id> [ID ...]
                claimed = self.redis_client.xclaim(STREAM_NAME, CONSUMER_GROUP, CONSUMER_NAME, min_idle_time=PENDING_IDLE_MS, message_ids=to_claim)
                logger.info("Claimed %d pending messages", len(claimed) if claimed else 0)
                # Process claimed messages; support async or sync process_fn
                for cid, msg in claimed:
                    # msg is dict of fields; expect 'message'
                    body = msg.get('message') if isinstance(msg, dict) else None
                    try:
                        payload = json.loads(body) if body else {}
                    except Exception:
                        payload = {"raw": body}

                    try:
                        if asyncio.iscoroutinefunction(self.process_fn):
                            ok = await self.process_fn(cid, payload)
                        else:
                            ok = self.process_fn(cid, payload)
                    except Exception as e:
                        logger.warning("process_fn raised for claimed msg %s: %s", cid, e)
                        ok = False

                    if ok:
                        try:
                            self.redis_client.xack(STREAM_NAME, CONSUMER_GROUP, cid)
                        except Exception as e:
                            logger.warning("Failed to XACK claimed message %s: %s", cid, e)

        except Exception as e:
            logger.warning("Error during pending claim: %s", e)

    async def read_loop(self, stop_event: asyncio.Event):
        """Main loop to read new messages and process them until stop_event is set."""
        # Ensure group exists
        try:
            self.ensure_group()
        except Exception:
            pass

        # On start, attempt to claim old pending messages
        try:
            await self.claim_pending()
        except Exception:
            pass

        while not stop_event.is_set():
            try:
                # XREADGROUP GROUP <group> <consumer> COUNT <count> BLOCK 5000 STREAMS <stream> >
                resp = self.redis_client.xreadgroup(CONSUMER_GROUP, CONSUMER_NAME, {STREAM_NAME: '>'}, count=READ_COUNT, block=5000)
                if not resp:
                    await asyncio.sleep(0.1)
                    continue

                # resp is list of (stream, [(id, {fields})])
                for stream_name, messages in resp:
                    for message_id, fields in messages:
                        body = fields.get('message')
                        try:
                            payload = json.loads(body) if body else {}
                        except Exception:
                            payload = {"raw": body}

                        # Process (support async or sync handlers)
                        try:
                            if asyncio.iscoroutinefunction(self.process_fn):
                                ok = await self.process_fn(message_id, payload)
                            else:
                                ok = self.process_fn(message_id, payload)
                        except Exception as e:
                            logger.warning("Process function failed for %s: %s", message_id, e)
                            ok = False

                        if ok:
                            try:
                                self.redis_client.xack(STREAM_NAME, CONSUMER_GROUP, message_id)
                            except Exception as e:
                                logger.warning("Failed to XACK message %s: %s", message_id, e)

            except Exception as e:
                logger.warning("Error in stream read loop: %s", e)
                await asyncio.sleep(1)

        logger.info("Stream consumer stopped")
