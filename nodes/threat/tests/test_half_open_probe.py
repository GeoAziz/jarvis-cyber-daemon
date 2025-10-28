import sys
from pathlib import Path
import types
import asyncio
import time

# Ensure src is on path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))

# Stubs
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

# stub shared.model_interface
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

from services.analysis_service import AnalysisService

class DummyStorage:
    async def store_analysis(self, analysis_id, data):
        return True

class DummyMessage:
    async def publish_anomalies(self, anomalies):
        return True


def test_half_open_probe_allows_recovery_after_cooldown():
    storage = DummyStorage()
    message = DummyMessage()
    svc = AnalysisService(storage, message)

    # set a model that fails, trip the circuit-breaker
    class FailingModel:
        def analyze_text(self, text):
            raise RuntimeError('boom')
        def is_ready(self):
            return True

    svc.model = FailingModel()

    pkt = {
        'src_ip': '1.1.1.1',
        'dst_ip': '2.2.2.2',
        'length': 900,
        'protocol': 'HTTP',
        'http_method': 'POST',
        'http_path': '/admin',
        'payload': 'x'
    }

    # Cause failures to trip the breaker
    for _ in range(getattr(__import__('config'), 'MODEL_CIRCUIT_BREAKER_MAX_FAILURES', 3) + 1):
        asyncio.get_event_loop().run_until_complete(svc.process_detection_input(pkt))

    assert svc._model_disabled_until > time.time()

    # Now simulate cooldown expiry by setting disabled_until in the past
    svc._model_disabled_until = time.time() - 1

    # Replace with a healthy model that returns positive threat score
    class HealthyModel:
        def analyze_text(self, text):
            return {"threat_score": 0.95, "classification": "malware", "confidence": 0.99}
        def is_ready(self):
            return True

    svc.model = HealthyModel()

    # A single detection attempt should allow a half-open probe and succeed
    res = asyncio.get_event_loop().run_until_complete(svc.process_detection_input(pkt))
    assert res.get('threat_detected') is True
    anomaly = res.get('anomaly')
    assert anomaly and 'model' in anomaly and anomaly['model'].get('threat_score', 0) > 0.9
    # Ensure failures were reset
    assert svc._model_failures == 0