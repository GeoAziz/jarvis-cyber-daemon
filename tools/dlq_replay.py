#!/usr/bin/env python3
"""DLQ replay utility.

Lists DLQ objects in MinIO under a prefix (default: dlq/) and optionally re-publishes
them to Redis. Useful for operators to inspect and replay failed alerts.

Usage examples:
  # dry-run list
  python tools/dlq_replay.py --dry-run --limit 10

  # actually replay up to 5 entries to Redis
  python tools/dlq_replay.py --requeue --limit 5
"""
import argparse
import json
import os
import sys
from io import BytesIO

try:
    from minio import Minio
except Exception:
    Minio = None

try:
    import redis
except Exception:
    redis = None


def list_dlq(minio_client, bucket: str, prefix: str = "dlq/", limit: int = 100):
    objs = []
    for obj in minio_client.list_objects(bucket, prefix=prefix, recursive=True):
        objs.append(obj.object_name)
        if len(objs) >= limit:
            break
    return objs


def get_object(minio_client, bucket: str, object_name: str):
    data = minio_client.get_object(bucket, object_name)
    body = data.read()
    try:
        return json.loads(body.decode('utf-8'))
    finally:
        try:
            data.close()
            data.release_conn()
        except Exception:
            pass


def replay_entry(redis_client, channel: str, payload: dict):
    return redis_client.publish(channel, json.dumps(payload))


def main():
    parser = argparse.ArgumentParser(description="DLQ replay tool (MinIO -> Redis)")
    parser.add_argument("--minio-endpoint", default=os.getenv("MINIO_ENDPOINT", "localhost:9000"))
    parser.add_argument("--minio-access-key", default=os.getenv("MINIO_ACCESS_KEY", "minioadmin"))
    parser.add_argument("--minio-secret-key", default=os.getenv("MINIO_SECRET_KEY", "minioadmin"))
    parser.add_argument("--minio-bucket", default=os.getenv("MINIO_BUCKET", "jarvis"))
    parser.add_argument("--prefix", default="dlq/")
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--requeue", action="store_true", help="actually publish entries to Redis")
    parser.add_argument("--redis-host", default=os.getenv("REDIS_HOST", "localhost"))
    parser.add_argument("--redis-port", type=int, default=int(os.getenv("REDIS_PORT", "6379")))
    parser.add_argument("--redis-channel", default=os.getenv("REDIS_CHANNEL", "alerts"))

    args = parser.parse_args()

    if Minio is None:
        print("minio package not available. Install `minio` to use this tool.")
        sys.exit(2)

    minio_client = Minio(args.minio_endpoint, access_key=args.minio_access_key, secret_key=args.minio_secret_key, secure=False)

    entries = list_dlq(minio_client, args.minio_bucket, prefix=args.prefix, limit=args.limit)
    print(f"Found {len(entries)} DLQ entries (showing up to {args.limit}):")
    for idx, obj_name in enumerate(entries, 1):
        print(f"{idx:3d}. {obj_name}")
        if args.dry_run:
            continue
        payload = get_object(minio_client, args.minio_bucket, obj_name)
        print(json.dumps(payload, indent=2))
        if args.requeue:
            if redis is None:
                print("redis package not available; cannot requeue")
                continue
            r = redis.Redis(host=args.redis_host, port=args.redis_port, decode_responses=True)
            try:
                replay_entry(r, args.redis_channel, payload)
                print(f"Requeued {obj_name} to {args.redis_channel}")
            except Exception as e:
                print(f"Failed to requeue {obj_name}: {e}")


if __name__ == "__main__":
    main()
