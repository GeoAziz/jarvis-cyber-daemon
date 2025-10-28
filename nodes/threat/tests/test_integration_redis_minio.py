import os
import time
import pytest

from fastapi.testclient import TestClient

from testcontainers.redis import RedisContainer
from testcontainers.core.generic import GenericContainer
import sys
from pathlib import Path


@pytest.mark.integration
def test_threat_node_with_redis_and_minio():
    """Start Redis and MinIO via testcontainers, point the threat app at them, and exercise /detect -> alert publish."""
    # start redis container
    with RedisContainer("redis:7.0") as redis:
        redis_host = redis.get_container_host_ip()
        redis_port = int(redis.get_exposed_port(6379))

        # start minio container
        # Use a pinned MinIO release for reproducibility
        minio = GenericContainer("minio/minio:RELEASE.2023-10-03T00-00-00Z")
        minio.with_exposed_ports(9000)
        minio.with_env("MINIO_ROOT_USER", "jarvis")
        minio.with_env("MINIO_ROOT_PASSWORD", "supersecret")
        minio.with_command("server /data --console-address ':9001'")
        with minio as m:
            minio_host = m.get_container_host_ip()
            minio_port = m.get_exposed_port(9000)

            # Set environment variables so the threat app picks up these test services
            os.environ["REDIS_HOST"] = redis_host
            os.environ["REDIS_PORT"] = str(redis_port)
            os.environ["MINIO_ENDPOINT"] = f"{minio_host}:{minio_port}"
            os.environ["MINIO_ACCESS_KEY"] = "jarvis"
            os.environ["MINIO_SECRET_KEY"] = "supersecret"

            # Import the app lazily so environment is applied
            # Ensure `nodes/threat/src` is on sys.path
            project_root = Path(__file__).resolve().parents[3]
            threat_src = project_root / "nodes" / "threat" / "src"
            sys.path.insert(0, str(threat_src))
            from main import app

            client = TestClient(app)

            # create helper clients to verify results
            import redis as redis_py
            from minio import Minio

            redis_client = redis_py.Redis(host=redis_host, port=redis_port, decode_responses=True)
            pubsub = redis_client.pubsub()
            # subscribe before sending so we don't miss messages
            channel = os.getenv("REDIS_CHANNEL", "threat-events")
            pubsub.subscribe(channel)

            # wait for MinIO to be ready (simple retry)
            minio_client = Minio(f"{minio_host}:{minio_port}", access_key="jarvis", secret_key="supersecret", secure=False)
            for _ in range(10):
                try:
                    buckets = minio_client.list_buckets()
                    break
                except Exception:
                    time.sleep(1)

            # give MinIO a moment to settle
            time.sleep(1)
            suspicious_packet = {
                "src_ip": "192.168.1.100",
                "dst_ip": "10.0.0.5",
                "length": 512,
                "protocol": "HTTP",
                "http_method": "POST",
                "http_path": "/admin",
                "http_version": "1.1"
            }

            resp = client.post("/detect", json=suspicious_packet)
            assert resp.status_code == 200
            data = resp.json()
            assert "status" in data

            # Verify Redis published a message
            found = None
            for _ in range(10):
                msg = pubsub.get_message(timeout=1)
                if msg and msg.get("type") == "message":
                    found = msg
                    break
                time.sleep(0.5)

            assert found is not None, "No message published to Redis channel"

            # Verify MinIO stored an analysis object under the configured bucket
            bucket = os.getenv("MINIO_BUCKET", "threat-data")
            objects = list(minio_client.list_objects(bucket, prefix="analysis/", recursive=True))
            assert any(obj.object_name.endswith("anomalies.json") for obj in objects), "No anomalies.json object found in MinIO"
