import sys
from pathlib import Path
import types

# Ensure src is on path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))

# Stub loguru
if 'loguru' not in sys.modules:
    class _Logger:
        def info(self, *a, **k):
            return None
        def warning(self, *a, **k):
            return None
        def error(self, *a, **k):
            return None
    sys.modules['loguru'] = types.SimpleNamespace(logger=_Logger())

# Provide a redis stub that fails first N times then succeeds
call_state = {"publish_calls": 0, "xadd_calls": 0}
class _RedisClient:
    def __init__(self, *a, **k):
        pass
    def publish(self, *a, **k):
        call_state['publish_calls'] += 1
        # Fail first 2 calls
        if call_state['publish_calls'] <= 2:
            raise RuntimeError('simulated publish failure')
        return 1
    def xadd(self, *a, **k):
        call_state['xadd_calls'] += 1
        return '0-1'

# Always override any existing redis module to ensure deterministic behavior
_redis_mod = types.ModuleType('redis')
_redis_mod.Redis = _RedisClient
sys.modules['redis'] = _redis_mod

from services.message_service import MessageService
import asyncio


def test_publish_retries_succeeds_after_retries():
    # Set env to allow 3 retries
    import os
    os.environ['REDIS_PUBLISH_MAX_RETRIES'] = '4'
    os.environ['REDIS_PUBLISH_BACKOFF_BASE'] = '0.01'
    os.environ['REDIS_PUBLISH_BACKOFF_JITTER'] = '0.001'
    # Ensure stream mode is off so we exercise pubsub retries
    os.environ['USE_REDIS_STREAMS'] = 'false'

    svc = MessageService()

    anomalies = [{"detection_time": "2025-10-28T00:00:00", "foo": "bar"}]

    # Should not raise; will retry internally and succeed on 3rd attempt
    asyncio.run(svc.publish_anomalies(anomalies))

    assert call_state['publish_calls'] >= 3
