#!/usr/bin/env python3
import os
import json
import time
import redis

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
QUEUE_NAME = os.getenv("REDIS_INFERENCE_QUEUE", "inference-queue")
CHANNEL = os.getenv("REDIS_CHANNEL", "threat-events")

client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

job = {
    "text": "POST /admin login attempt with password=1234",
    "meta": {"src": "192.168.1.100", "dst": "10.0.0.5", "timestamp": int(time.time())}
}

use_streams = os.getenv("USE_REDIS_STREAMS", "false").lower() in ("1", "true", "yes")
if use_streams:
    stream_name = f"{QUEUE_NAME}-stream"
    client.xadd(stream_name, {'job': json.dumps(job)})
    print(f"XADD job to stream {stream_name}")
else:
    client.lpush(QUEUE_NAME, json.dumps(job))
    print(f"Enqueued job to {QUEUE_NAME}")
print(f"Enqueued job to {QUEUE_NAME}")

# Listen for result on channel
pubsub = client.pubsub()
pubsub.subscribe(CHANNEL)
print(f"Subscribed to {CHANNEL}, waiting for inference_result...")
for message in pubsub.listen():
    if message and message.get('type') == 'message':
        try:
            data = json.loads(message['data'])
            if data.get('type') == 'inference_result' and data.get('meta', {}).get('timestamp') == job['meta']['timestamp']:
                print('Received inference result:', json.dumps(data['result'], indent=2))
                break
        except Exception:
            pass

pubsub.close()
