import sys
import types
import json
from datetime import datetime


def make_fake_minio(objects):
    class Obj:
        def __init__(self, name, data):
            self.object_name = name
            self._data = data

    class FakeMinio:
        def __init__(self):
            self._objects = [Obj(n, d) for n, d in objects.items()]

        def list_objects(self, bucket, prefix='', recursive=True):
            return self._objects

        def get_object(self, bucket, name):
            class FakeObj:
                def __init__(self, b):
                    self._b = b

                def read(self):
                    return self._b

            for o in self._objects:
                if o.object_name == name:
                    return FakeObj(o._data)
            raise FileNotFoundError()

        # minimal bucket interface used by orchestrator
        def bucket_exists(self, bucket):
            return True

        def make_bucket(self, bucket):
            # no-op for test
            return None
    return FakeMinio()


def make_fake_mongo():
    class FakeCollection:
        def __init__(self):
            self._docs = []

        def insert_one(self, doc):
            self._docs.append(doc)

    class FakeDB:
        def __init__(self):
            self.inferences = FakeCollection()
            self.correlations = FakeCollection()

    class FakeMongoClient:
        def __init__(self):
            self._db = FakeDB()

        def __getitem__(self, name):
            return self._db

    return FakeMongoClient()


def test_process_inference_message_correlates_with_osint(monkeypatch, tmp_path):
    # Prepare fake modules before importing services
    sys.modules['redis'] = types.ModuleType('redis')
    # Minimal Redis stub: return a simple object when instantiated
    sys.modules['redis'].Redis = lambda *a, **k: types.SimpleNamespace()
    sys.modules['minio'] = types.ModuleType('minio')
    sys.modules['pymongo'] = types.ModuleType('pymongo')
    sys.modules['loguru'] = types.ModuleType('loguru')
    # Provide a minimal logger object so `from loguru import logger` succeeds
    sys.modules['loguru'].logger = types.SimpleNamespace(
        info=lambda *a, **k: None,
        warning=lambda *a, **k: None,
        exception=lambda *a, **k: None,
        error=lambda *a, **k: None,
        debug=lambda *a, **k: None
    )
    sys.modules['prometheus_client'] = types.ModuleType('prometheus_client')

    # Inject fake classes into those modules
    fake_minio = make_fake_minio({
        'scans/scan1/findings.json': json.dumps([
            {"title": "Exploit from 1.2.3.4", "content_preview": "Source IP: 1.2.3.4", "url": "http://example"}
        ]).encode('utf-8')
    })

    fake_mongo = make_fake_mongo()

    sys.modules['minio'].Minio = lambda *a, **k: fake_minio
    sys.modules['pymongo'].MongoClient = lambda *a, **k: fake_mongo

    # Minimal config module expected by orchestrator services import
    cfg = types.ModuleType('config')
    cfg.settings = types.SimpleNamespace(
        REDIS_HOST='redis', REDIS_PORT=6379, REDIS_PASSWORD='x',
        MINIO_ENDPOINT='minio', MINIO_ACCESS_KEY='a', MINIO_SECRET_KEY='b', MINIO_BUCKET='jarvis',
        MONGO_URI='mongo', MONGO_DB='jarvis'
    )
    sys.modules['config'] = cfg

    # Load services module by file path to avoid package import issues
    import importlib.util
    from pathlib import Path
    path = Path(__file__).parents[3] / 'nodes' / 'orchestrator' / 'src' / 'services.py'
    spec = importlib.util.spec_from_file_location('orchestrator_services', str(path))
    services_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(services_mod)

    svc = services_mod.OrchestratorServices()

    # Create fake inference message with meta.src matching OSINT content
    message = {"type": "inference_result", "meta": {"src": "1.2.3.4"}, "result": {"threat_score": 0.9}, "timestamp": datetime.utcnow().timestamp()}

    # Call processing method
    svc.process_inference_message(message)

    # Check that correlation was stored in fake mongo
    db = fake_mongo['jarvis']
    assert len(db.correlations._docs) >= 1
    c = db.correlations._docs[0]
    assert c['src_ip'] == '1.2.3.4'
    assert 'inference' in c and c['inference']['type'] == 'inference_result'
