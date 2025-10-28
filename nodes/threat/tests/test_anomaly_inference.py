import pytest
import sys
from pathlib import Path

# Ensure node src directory is on path so imports like `from services.analysis_service import AnalysisService` work
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
# Ensure both the node root and src are on sys.path so `shared` and `src` imports work
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))

# Provide a lightweight stub for sklearn if it's not installed so unit tests
# that import the analysis service can run in minimal CI environments.
import types
if 'sklearn' not in sys.modules:
    fake_ensemble = types.SimpleNamespace(
        IsolationForest=lambda *args, **kwargs: type('F', (), {'fit_predict': lambda self, X: [1 for _ in range(len(X))]})()
    )
    sys.modules['sklearn'] = types.SimpleNamespace(ensemble=fake_ensemble)
    sys.modules['sklearn.ensemble'] = fake_ensemble

# Provide a minimal loguru stub if not available
if 'loguru' not in sys.modules:
    class _Logger:
        def info(self, *a, **k):
            return None

        def warning(self, *a, **k):
            return None

        def error(self, *a, **k):
            return None

    fake_loguru = types.SimpleNamespace(logger=_Logger())
    sys.modules['loguru'] = fake_loguru

# Provide a lightweight stub for shared.model_interface to avoid heavy deps like torch
import types as _types
if 'shared.model_interface' not in sys.modules:
    _pkg = _types.ModuleType('shared')
    _mod = _types.ModuleType('shared.model_interface')

    class ModelInterface:
        def __init__(self, *a, **k):
            pass

        async def load_model(self, model_name=None):
            return True

        def analyze_text(self, text):
            # simple deterministic stub
            return {"threat_score": 0.5, "classification": "benign", "confidence": 0.5}

        def is_ready(self):
            return True

    _mod.ModelInterface = ModelInterface
    _pkg.model_interface = _mod
    sys.modules['shared'] = _pkg
    sys.modules['shared.model_interface'] = _mod

from services.analysis_service import AnalysisService


class DummyStorage:
    def __init__(self):
        self.last = None

    async def store_analysis(self, analysis_id, data):
        self.last = (analysis_id, data)


class DummyMessage:
    def __init__(self):
        self.published = None

    async def publish_anomalies(self, anomalies):
        self.published = anomalies


def test_process_detection_input_enriched_with_model():
    import asyncio

    storage = DummyStorage()
    message = DummyMessage()
    svc = AnalysisService(storage, message)

    class M:
        def analyze_text(self, text):
            # synchronous blocking style, will be executed in thread
            return {"threat_score": 0.92, "classification": "malware", "confidence": 0.94}

    svc.model = M()

    pkt = {
        "src_ip": "10.0.0.1",
        "dst_ip": "10.0.0.2",
        "length": 800,
        "protocol": "HTTP",
        "http_method": "POST",
        "http_path": "/admin/settings",
        "payload": "malicious payload"
    }

    res = asyncio.get_event_loop().run_until_complete(svc.process_detection_input(pkt))
    assert res.get("threat_detected") is True
    anomaly = res.get("anomaly")
    assert anomaly is not None
    assert "model" in anomaly
    assert anomaly["model"]["threat_score"] >= 0.9
    # ensure storage and publish were called
    assert storage.last is not None
    assert message.published is not None
    assert message.published[0]["reasons"] == anomaly["reasons"]
