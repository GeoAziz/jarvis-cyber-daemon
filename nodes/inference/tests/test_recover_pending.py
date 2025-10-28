import sys
import os
import types
import json
import importlib.util
from pathlib import Path


def make_fake_redis_with_xautoclaim(entries):
    class FakeRedis:
        def xautoclaim(self, stream, group, consumer, min_idle_time, start_id='-'):
            # return (next_start_id, entries)
            return ('0-0', entries)

    return FakeRedis()


def _load_main_module():
    # Insert light stubs for modules the worker imports at top-level
    mod = types.ModuleType('loguru')
    mod.logger = types.SimpleNamespace(info=lambda *a, **k: None, warning=lambda *a, **k: None, exception=lambda *a, **k: None)
    sys.modules['loguru'] = mod
    sys.modules['redis'] = types.ModuleType('redis')
    sys.modules['minio'] = types.ModuleType('minio')
    # Provide a minimal Minio class so `from minio import Minio` succeeds
    sys.modules['minio'].Minio = lambda *a, **k: None
    sys.modules['prometheus_client'] = types.ModuleType('prometheus_client')

    # Ensure streams mode is enabled for the test so recover_pending_messages runs
    os.environ['USE_REDIS_STREAMS'] = 'true'

    # Load module by file path to avoid package import issues
    path = Path(__file__).parents[3] / 'nodes' / 'inference' / 'src' / 'main.py'
    spec = importlib.util.spec_from_file_location('inference_main', str(path))
    main = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(main)
    return main


def test_recover_pending_messages_uses_xautoclaim():
    # Prepare fake entry: (id, {b'job': b'...')
    job = {"text": "admin login", "meta": {"src": "1.2.3.4", "timestamp": 12345}}
    payload = json.dumps(job).encode('utf-8')
    entries = [("1609459200-0", {b'job': payload})]

    fake_redis = make_fake_redis_with_xautoclaim(entries)

    main = _load_main_module()

    # Call recover_pending_messages
    claimed = main.recover_pending_messages(fake_redis)

    assert isinstance(claimed, list)
    assert len(claimed) == 1
    rec_id, rec_job = claimed[0]
    assert rec_id == "1609459200-0"
    assert rec_job['text'] == job['text']
