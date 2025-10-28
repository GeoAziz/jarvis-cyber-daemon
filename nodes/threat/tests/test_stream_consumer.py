import sys
from pathlib import Path
import types
import json

# Ensure src is on path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))

# stub loguru to avoid installing it for unit tests
if 'loguru' not in sys.modules:
    class _Logger:
        def info(self, *a, **k):
            return None
        def warning(self, *a, **k):
            return None
        def debug(self, *a, **k):
            return None
        def error(self, *a, **k):
            return None
    sys.modules['loguru'] = types.SimpleNamespace(logger=_Logger())

from services.stream_consumer import StreamConsumer


class DummyRedis:
    def __init__(self):
        # simulate pending entries: id -> (consumer, idle, deliveries)
        self._pending = {
            '1600000000000-0': {'consumer': 'old-consumer', 'idle': 120000, 'deliveries': 1}
        }
        # store messages
        self._messages = {'1600000000000-0': {'message': json.dumps({'anomaly': 'x'})}}
        self.acked = []

    def xgroup_create(self, stream, group, id='0', mkstream=False):
        return True

    def xpending_range(self, stream, group, min='-', max='+', count=100):
        # return a list shaped similar to redis-py's xpending_range for our usage
        result = []
        for mid, info in self._pending.items():
            # The code in consumer expects a dict with message_id and idle keys sometimes
            result.append({'message_id': mid, 'consumer': info['consumer'], 'idle': info['idle'], 'deliveries': info['deliveries']})
        return result

    def xclaim(self, stream, group, consumer, min_idle_time=0, message_ids=None):
        # return list of tuples (id, fields)
        out = []
        for mid in message_ids:
            if mid in self._messages:
                out.append((mid, self._messages[mid]))
        return out

    def xack(self, stream, group, message_id):
        self.acked.append(message_id)
        return 1

    def xreadgroup(self, group, consumer, streams, count=10, block=0):
        # Return no new messages for this test
        return []


def test_claiming_pending_and_ack():
    processed = []

    def process_fn(message_id, payload):
        processed.append((message_id, payload))
        return True

    dr = DummyRedis()
    sc = StreamConsumer(process_fn, redis_client=dr)
    # call claim_pending (async) which should process pending and ack it
    import asyncio
    asyncio.run(sc.claim_pending())

    assert len(processed) == 1
    assert processed[0][0] == '1600000000000-0'
    assert 'anomaly' in processed[0][1]
    assert dr.acked == ['1600000000000-0']
