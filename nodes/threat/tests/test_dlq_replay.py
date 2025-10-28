import sys
from pathlib import Path
import types
import json

# Ensure src is on path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))
# Also add repository root so tools/ is importable
REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT))

# stub minio and redis clients
if 'minio' not in sys.modules:
    _minio = types.ModuleType('minio')
    class _Obj:
        def __init__(self, name, data):
            self.object_name = name
            self._data = data
    class _MinioClient:
        def __init__(self, *a, **k):
            self._store = {'dlq/one.json': json.dumps({'anomalies': ['a']}).encode(), 'dlq/two.json': json.dumps({'anomalies': ['b']}).encode()}
        def list_objects(self, bucket, prefix, recursive=True):
            for k in list(self._store.keys()):
                yield _Obj(k, self._store[k])
        def get_object(self, bucket, object_name):
            class _R:
                def __init__(self, data):
                    self._data = data
                def read(self):
                    return self._data
                def close(self):
                    pass
                def release_conn(self):
                    pass
            return _R(self._store[object_name])
    _minio.Minio = _MinioClient
    sys.modules['minio'] = _minio

if 'redis' not in sys.modules:
    _redis = types.ModuleType('redis')
    class _Redis:
        def __init__(self, *a, **k):
            self.published = []
        def publish(self, channel, payload):
            self.published.append((channel, payload))
            return 1
    _redis.Redis = _Redis
    sys.modules['redis'] = _redis

from tools.dlq_replay import list_dlq, get_object


def test_list_and_get_dlq_entries():
    from minio import Minio
    client = Minio('x', 'a', 'b')
    objs = list_dlq(client, 'bucket', prefix='dlq/', limit=10)
    assert len(objs) == 2
    payload = get_object(client, 'bucket', 'dlq/one.json')
    assert 'anomalies' in payload
