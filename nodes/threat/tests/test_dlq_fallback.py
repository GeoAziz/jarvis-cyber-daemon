import sys
from pathlib import Path
import types

# Ensure src is on path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))

# Lightweight stubs to avoid heavy deps in unit test environment
if 'loguru' not in sys.modules:
    class _Logger:
        def info(self, *a, **k):
            return None
        def warning(self, *a, **k):
            return None
        def error(self, *a, **k):
            return None
    sys.modules['loguru'] = types.SimpleNamespace(logger=_Logger())

if 'sklearn' not in sys.modules:
    fake_ensemble = types.SimpleNamespace(
        IsolationForest=lambda *args, **kwargs: type('F', (), {'fit_predict': lambda self, X: [1 for _ in range(len(X))]})()
    )
    sys.modules['sklearn'] = types.SimpleNamespace(ensemble=fake_ensemble)
    sys.modules['sklearn.ensemble'] = fake_ensemble

# stub shared.model_interface to avoid loading actual models
if 'shared.model_interface' not in sys.modules:
    _pkg = types.ModuleType('shared')
    _mod = types.ModuleType('shared.model_interface')
    class ModelInterface:
        def __init__(self, *a, **k):
            pass
        async def load_model(self, model_name=None):
            return True
        def analyze_text(self, text):
            return {"threat_score": 0.1, "classification": "benign", "confidence": 0.1}
        def is_ready(self):
            return True
    _mod.ModelInterface = ModelInterface
    _pkg.model_interface = _mod
    sys.modules['shared'] = _pkg
    sys.modules['shared.model_interface'] = _mod

# stub redis to avoid requiring the package in the unit test environment
if 'redis' not in sys.modules:
    _redis_mod = types.ModuleType('redis')
    class _RedisClient:
        def __init__(self, *a, **k):
            pass
        def publish(self, *a, **k):
            return 1
        def xadd(self, *a, **k):
            return '0-1'
    _redis_mod.Redis = _RedisClient
    sys.modules['redis'] = _redis_mod

from services.analysis_service import AnalysisService
import pytest


class DummyStorage:
    def __init__(self):
        self.writes = []

    async def store_analysis(self, analysis_id, data):
        return True

    async def store_dlq(self, dlq_id, payload, reason='publish_failed'):
        self.writes.append((dlq_id, payload, reason))
        return True


class DummyMessage:
    async def publish_anomalies(self, anomalies):
        # Simulate Redis being down
        raise RuntimeError("redis down")


def test_notify_anomalies_writes_dlq():
    storage = DummyStorage()
    message = DummyMessage()
    svc = AnalysisService(storage, message)

    anomalies = [{"detection_time": "2025-10-28T00:00:00", "foo": "bar"}]

    # Run the async notifier in the event loop
    import asyncio
    asyncio.run(svc._notify_anomalies(anomalies))

    assert len(storage.writes) == 1
    dlq_id, payload, reason = storage.writes[0]
    assert reason == 'publish_failed'
    # payload should include anomalies key
    assert 'anomalies' in payload
