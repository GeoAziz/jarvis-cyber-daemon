import asyncio
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# Ensure src directory is importable so `from config import ...` works
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from services.message_service import MessageService
from services.storage_service import StorageService


async def run_publish(message_service, anomalies):
    await message_service.publish_anomalies(anomalies)


async def run_store(storage_service, analysis_id, anomalies):
    await storage_service.store_analysis(analysis_id, anomalies)


def test_message_publish_monkeypatch():
    anomalies = [{"detection_time": "20250101_000000", "src_ip": "1.2.3.4"}]

    with patch('services.message_service.redis.Redis') as MockRedis:
        mock_redis = MockRedis.return_value
        mock_redis.publish = MagicMock(return_value=1)

        svc = MessageService()
        asyncio.get_event_loop().run_until_complete(run_publish(svc, anomalies))

        mock_redis.publish.assert_called_once()


def test_storage_put_monkeypatch():
    anomalies = [{"detection_time": "20250101_000000", "src_ip": "1.2.3.4"}]

    with patch('services.storage_service.Minio') as MockMinio:
        mock_minio = MockMinio.return_value
        mock_minio.put_object = MagicMock(return_value=None)

        svc = StorageService()
        asyncio.get_event_loop().run_until_complete(run_store(svc, 'test123', anomalies))

        mock_minio.put_object.assert_called_once()
