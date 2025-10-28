import os
import time
import json
import uuid
import threading
import asyncio
from http.server import BaseHTTPRequestHandler, HTTPServer
from loguru import logger
import signal

try:
    from shared.model_interface import ModelInterface
    MODEL_AVAILABLE = True
except Exception:
    MODEL_AVAILABLE = False

import redis
from minio import Minio

try:
    from prometheus_client import start_http_server, Counter, Histogram, Gauge
    PROM_AVAILABLE = True
except Exception:
    PROM_AVAILABLE = False

PROCESSING_QUEUE = os.getenv("REDIS_INFERENCE_PROCESSING_QUEUE", "inference-queue-processing")

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_CHANNEL = os.getenv("REDIS_CHANNEL", "threat-events")
QUEUE_NAME = os.getenv("REDIS_INFERENCE_QUEUE", "inference-queue")
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD")
USE_REDIS_STREAMS = os.getenv("USE_REDIS_STREAMS", "false").lower() in ("1", "true", "yes")
STREAM_GROUP = os.getenv("REDIS_STREAM_GROUP", "inference-group")
CONSUMER_NAME = os.getenv("REDIS_CONSUMER_NAME", f"inference-{uuid.uuid4().hex[:8]}")

# Batching / retry / DLQ config
BATCH_SIZE = int(os.getenv("INFERENCE_BATCH_SIZE", "8"))
BATCH_WAIT_SECS = float(os.getenv("INFERENCE_BATCH_WAIT_SECS", "0.5"))
RETRY_COUNT = int(os.getenv("INFERENCE_RETRY_COUNT", "2"))
RETRY_BACKOFF = float(os.getenv("INFERENCE_RETRY_BACKOFF", "1.0"))
DLQ_BUCKET = os.getenv("INFERENCE_DLQ_BUCKET", "dead-letter")

METRICS_PORT = int(os.getenv("INFERENCE_METRICS_PORT", "9100"))
HEALTH_PORT = int(os.getenv("INFERENCE_HEALTH_PORT", "9101"))

# Graceful shutdown event and pending recovery config
STOP_EVENT = threading.Event()
PENDING_CLAIM_MS = int(os.getenv("REDIS_PENDING_CLAIM_MS", "60000"))

# Internal state
MODEL = None
MODEL_READY = False
LAST_ERROR = None
PROCESSED_COUNT = 0

if PROM_AVAILABLE:
    processed_counter = Counter('inference_processed_total', 'Total inference jobs processed')
    inference_failures = Counter('inference_failures_total', 'Total inference failures')
    inference_latency = Histogram('inference_latency_seconds', 'Inference latency seconds')
    queue_gauge = Gauge('inference_queue_length', 'Approximate length of the inference queue')
else:
    # no-op stand-ins
    class _NoOp:
        def __getattr__(self, name):
            return lambda *a, **k: None
    processed_counter = _NoOp()
    inference_failures = _NoOp()
    inference_latency = _NoOp()
    queue_gauge = _NoOp()


def load_model_once():
    global MODEL, MODEL_READY, LAST_ERROR
    if not MODEL_AVAILABLE:
        logger.warning("ModelInterface not available; worker will run heuristic fallback")
        MODEL_READY = False
        return

    model_name = os.getenv("INFERENCE_MODEL", "ehsanaghaei/SecureBERT")
    model_dir = os.getenv("INFERENCE_MODEL_DIR", "/models")
    device = os.getenv("INFERENCE_DEVICE", None)

    try:
        MODEL = ModelInterface(model_dir=model_dir, device=device)
        # ModelInterface.load_model is async
        ok = asyncio.run(MODEL.load_model(model_name=model_name))
        MODEL_READY = bool(ok)
        if MODEL_READY:
            logger.info("Inference worker loaded model '%s' ready=%s", model_name, MODEL_READY)
        else:
            logger.warning("Model load returned not-ready for '%s'", model_name)
    except Exception as e:
        LAST_ERROR = str(e)
        MODEL_READY = False
        logger.exception("Failed to load model: %s", e)


def perform_inference_with_model(text: str):
    """Use preloaded MODEL if available; otherwise fallback heuristic."""
    if MODEL and MODEL_READY:
        try:
            # ModelInterface.analyze is async
            return asyncio.run(MODEL.analyze(text, task_prompt=os.getenv("INFERENCE_TASK_PROMPT", "classify threat")))
        except Exception as e:
            logger.exception("Model inference error: %s", e)
            raise

    # fallback heuristic (same as previous)
    text_lower = (text or "").lower()
    if "admin" in text_lower or "password" in text_lower or "login" in text_lower:
        return {"threat_score": 0.85, "classification": "suspicious", "confidence": 0.75}
    if "error" in text_lower or "failed" in text_lower:
        return {"threat_score": 0.4, "classification": "informational", "confidence": 0.5}
    return {"threat_score": 0.1, "classification": "benign", "confidence": 0.6}


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != '/health':
            self.send_response(404)
            self.end_headers()
            return
        payload = json.dumps({
            "model_ready": MODEL_READY,
            "last_error": LAST_ERROR,
            "processed_count": PROCESSED_COUNT
        }).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def start_health_server():
    try:
        server = HTTPServer(('0.0.0.0', HEALTH_PORT), HealthHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        logger.info("Health server started on port %s", HEALTH_PORT)
        return server
    except Exception as e:
        logger.warning("Failed to start health server: %s", e)
        return None


def _signal_handler(signum, frame):
    logger.info("Received signal %s, initiating shutdown...", signum)
    try:
        STOP_EVENT.set()
    except Exception:
        pass


def recover_pending_messages(client):
    """Attempt to claim pending messages for this consumer group (Redis Streams).

    Uses XAUTOCLAIM if available; otherwise falls back to XPENDING/XCLAIM loop.
    Claimed messages are returned as a list of (id, job_dict) tuples to be processed.
    """
    if not USE_REDIS_STREAMS:
        return []

    stream = f"{QUEUE_NAME}-stream"
    claimed = []
    try:
        # Try xautoclaim if available
        try:
            res = client.xautoclaim(stream, STREAM_GROUP, CONSUMER_NAME, min_idle_time=PENDING_CLAIM_MS, start_id='-')
            entries = res[1] if res and len(res) > 1 else []
        except Exception:
            entries = []
            try:
                # Fallback to xpending_range -> xrange
                pend_range = client.xpending_range(stream, STREAM_GROUP, min='-', max='+', count=100)
                for p in pend_range:
                    msg_id = p.get('message_id') or p.get('id')
                    try:
                        msgs = client.xrange(stream, msg_id, msg_id)
                        if msgs:
                            fields = msgs[0][1]
                            entries.append((msg_id, {b'job': fields.get(b'job') or fields.get('job')}))
                    except Exception:
                        continue
            except Exception:
                entries = []

        for entry_id, fields in entries:
            try:
                job_field = fields.get('job') or fields.get(b'job')
                if isinstance(job_field, bytes):
                    job_raw = job_field.decode('utf-8')
                else:
                    job_raw = job_field
                job = json.loads(job_raw) if job_raw else {"raw": job_raw}
                # Acknowledge claim
                try:
                    client.xack(stream, STREAM_GROUP, entry_id)
                except Exception:
                    pass
                claimed.append((entry_id, job))
            except Exception:
                continue
    except Exception as e:
        logger.debug("Pending recovery error: %s", e)

    if claimed:
        logger.info("Recovered %d pending messages from stream %s", len(claimed), stream)
    return claimed


def main():
    global PROCESSED_COUNT, LAST_ERROR

    logger.info("Starting inference worker, connecting to Redis %s:%s", REDIS_HOST, REDIS_PORT)
    client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True, password=REDIS_PASSWORD)

    minio_endpoint = os.getenv("MINIO_ENDPOINT", "minio:9000")
    minio_access = os.getenv("MINIO_ACCESS_KEY", os.getenv("MINIO_ROOT_USER", "jarvis"))
    minio_secret = os.getenv("MINIO_SECRET_KEY", os.getenv("MINIO_ROOT_PASSWORD", "supersecret"))
    minio_bucket = os.getenv("MINIO_BUCKET", "threat-data")

    # Initialize MinIO client (assume secure=False for local dev)
    minio_client = Minio(minio_endpoint, access_key=minio_access, secret_key=minio_secret, secure=False)

    # Start metrics server if available
    if PROM_AVAILABLE:
        try:
            start_http_server(METRICS_PORT)
            logger.info("Prometheus metrics available on port %s", METRICS_PORT)
        except Exception as e:
            logger.warning("Failed to start prometheus metrics server: %s", e)

    # Start health server
    start_health_server()

    # Load model once at startup
    try:
        load_model_once()
    except Exception as e:
        logger.warning("Model preload failed: %s", e)

    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    # If configured, ensure stream consumer group exists
    stream_name = f"{QUEUE_NAME}-stream"
    if USE_REDIS_STREAMS:
        try:
            # create consumer group if it doesn't exist (mkstream=True creates the stream if missing)
            client.xgroup_create(stream_name, STREAM_GROUP, id='$', mkstream=True)
            logger.info("Created/ensured Redis stream group %s on %s", STREAM_GROUP, stream_name)
        except Exception as e:
            # If group exists, this will error; ignore that case
            logger.info("Redis stream group create check: %s", e)

    # Main loop with batching
    batch = []
    batch_started = None

    try:
        # On startup, attempt to recover pending messages if using streams
        if USE_REDIS_STREAMS:
            try:
                recovered = recover_pending_messages(client)
                for rec in recovered:
                    batch.append(rec)
                if batch and batch_started is None:
                    batch_started = time.time()
            except Exception as e:
                logger.debug("Pending recovery failed: %s", e)

        while not STOP_EVENT.is_set():
            try:
                # Update approximate queue length metric
                try:
                    if PROM_AVAILABLE:
                        qlen = client.llen(QUEUE_NAME)
                        queue_gauge.set(qlen)
                except Exception:
                    pass

                raw = None
                if USE_REDIS_STREAMS:
                    # Read from stream consumer group
                    try:
                        entries = client.xreadgroup(STREAM_GROUP, CONSUMER_NAME, {stream_name: '>'}, count=BATCH_SIZE, block=2000)
                        # entries is a list like [(stream_name, [(id, {b'job': b'...'}), ...])]
                        if entries:
                            for _sname, msgs in entries:
                                for msg_id, fields in msgs:
                                    job_raw = None
                                    # redis-py may return bytes; decode safely
                                    try:
                                        job_field = fields.get('job') or fields.get(b'job')
                                        if isinstance(job_field, bytes):
                                            job_raw = job_field.decode('utf-8')
                                        else:
                                            job_raw = job_field
                                    except Exception:
                                        job_raw = None
                                    batch.append((msg_id, json.loads(job_raw) if job_raw else {"raw": job_raw}))
                                    if batch_started is None:
                                        batch_started = time.time()
                    except Exception as e:
                        logger.debug("Stream read issue: %s", e)
                        time.sleep(0.1)
                        continue
                else:
                    raw = client.brpoplpush(QUEUE_NAME, PROCESSING_QUEUE, timeout=2)
                    if raw:
                        try:
                            job = json.loads(raw)
                        except Exception:
                            job = {"raw": raw}
                        batch.append((raw, job))
                        if batch_started is None:
                            batch_started = time.time()

                now = time.time()
                # decide whether to process batch
                if (len(batch) >= BATCH_SIZE) or (batch and (now - (batch_started or now) >= BATCH_WAIT_SECS)):
                    to_process = batch[:BATCH_SIZE]
                    batch = batch[BATCH_SIZE:]
                    batch_started = time.time() if batch else None
                    # process synchronously for now
                    for raw_item, job in to_process:
                        meta = job.get("meta", {}) if isinstance(job, dict) else {}
                        text = job.get("text", "") if isinstance(job, dict) else str(job)
                        logger.info("Processing inference job for meta=%s", meta)
                        start_t = time.time()
                        success = False
                        last_exc = None
                        for attempt in range(RETRY_COUNT + 1):
                            try:
                                result = perform_inference_with_model(text)
                                latency = time.time() - start_t
                                if PROM_AVAILABLE:
                                    processed_counter.inc()
                                    inference_latency.observe(latency)
                                PROCESSED_COUNT += 1
                                success = True
                                break
                            except Exception as e:
                                last_exc = e
                                inference_failures.inc()
                                logger.exception("Inference attempt %s failed: %s", attempt, e)
                                time.sleep(RETRY_BACKOFF * (attempt + 1))

                        if not success:
                            # write to DLQ in MinIO
                            try:
                                dlq_key = f"dlq/{meta.get('timestamp', int(time.time()))}_{uuid.uuid4().hex}.json"
                                payload = json.dumps({"job": job, "error": str(last_exc)}).encode('utf-8')
                                if not minio_client.bucket_exists(DLQ_BUCKET):
                                    try:
                                        minio_client.make_bucket(DLQ_BUCKET)
                                    except Exception:
                                        pass
                                minio_client.put_object(DLQ_BUCKET, dlq_key, data=payload, length=len(payload), content_type="application/json")
                                logger.info("Wrote failed job to DLQ %s/%s", DLQ_BUCKET, dlq_key)
                            except Exception as e:
                                logger.warning("Failed to write DLQ: %s", e)
                            # remove/ack from processing queue to avoid infinite loop
                            try:
                                if USE_REDIS_STREAMS:
                                    client.xack(stream_name, STREAM_GROUP, raw_item)
                                    try:
                                        client.xdel(stream_name, raw_item)
                                    except Exception:
                                        pass
                                else:
                                    client.lrem(PROCESSING_QUEUE, 0, raw_item)
                            except Exception:
                                pass
                            continue

                        # store successful result
                        try:
                            analysis_key = f"analysis/{meta.get('timestamp', int(time.time()))}/inference.json"
                            payload = json.dumps({"meta": meta, "result": result, "timestamp": time.time()}).encode("utf-8")
                            # Ensure bucket exists
                            if not minio_client.bucket_exists(minio_bucket):
                                try:
                                    minio_client.make_bucket(minio_bucket)
                                except Exception:
                                    pass
                            minio_client.put_object(minio_bucket, analysis_key, data=payload, length=len(payload), content_type="application/json")
                            logger.info("Stored inference result to MinIO %s/%s", minio_bucket, analysis_key)
                        except Exception as e:
                            logger.warning("Failed to store result in MinIO: %s", e)

                        # Publish enrichment result as a message on the standard Redis channel
                        try:
                            message = {"type": "inference_result", "meta": meta, "result": result, "timestamp": time.time()}
                            client.publish(REDIS_CHANNEL, json.dumps(message))
                            logger.info("Published inference result for meta=%s", meta)
                        except Exception as e:
                            logger.warning("Failed to publish inference result: %s", e)

                        # Remove/ack processed job from processing queue
                        try:
                            if USE_REDIS_STREAMS:
                                client.xack(stream_name, STREAM_GROUP, raw_item)
                                try:
                                    client.xdel(stream_name, raw_item)
                                except Exception:
                                    pass
                            else:
                                client.lrem(PROCESSING_QUEUE, 0, raw_item)
                        except Exception:
                            pass

                # loop back

            except KeyboardInterrupt:
                logger.info("Shutdown requested, exiting")
                break
            except Exception as e:
                LAST_ERROR = str(e)
                logger.exception("Inference worker error: %s", e)
                time.sleep(1)
    finally:
        logger.info("Inference worker stopped")


if __name__ == '__main__':
    main()
