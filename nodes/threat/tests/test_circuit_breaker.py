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

# Stubs for heavy deps
if 'loguru' not in sys.modules:
    class _Logger:
        def info(self, *a, **k):
            return None
        def warning(self, *a, **k):
            return None
        def error(self, *a, **k):
            return None
    sys.modules['loguru'] = types.SimpleNamespace(logger=_Logger())

# lightweight sklearn stub
if 'sklearn' not in sys.modules:
    fake_ensemble = types.SimpleNamespace(
        IsolationForest=lambda *args, **kwargs: type('F', (), {'fit_predict': lambda self, X: [1 for _ in range(len(X))]})()
    )
    sys.modules['sklearn'] = types.SimpleNamespace(ensemble=fake_ensemble)
    sys.modules['sklearn.ensemble'] = fake_ensemble

# stub shared.model_interface.ModelInterface
if 'shared.model_interface' not in sys.modules:
    _pkg = types.ModuleType('shared')
    _mod = types.ModuleType('shared.model_interface')
    class ModelInterface:
        def __init__(self, *a, **k):
            pass
        async def load_model(self, model_name=None):
            return True
        def analyze_text(self, text):
            raise RuntimeError('simulate-model-error')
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


def test_circuit_breaker_trips_on_consecutive_failures():
    storage = DummyStorage()
    message = DummyMessage()
    svc = AnalysisService(storage, message)

    # attach a failing model (raises) to simulate repeated failures
    class FailingModel:
        def analyze_text(self, text):
            raise RuntimeError('boom')
        def is_ready(self):
            return True

    svc.model = FailingModel()

    # run process_detection_input repeatedly to exceed failure threshold
    pkt = {
        'src_ip': '1.2.3.4',
        'dst_ip': '5.6.7.8',
        'length': 800,
        'protocol': 'HTTP',
        'http_method': 'POST',
        'http_path': '/admin',
        'payload': 'x'
    }

    # Run enough times to exceed default max failures (3)
    for _ in range(4):
        asyncio.get_event_loop().run_until_complete(svc.process_detection_input(pkt))

    # After failures, circuit-breaker disabled_until should be in the future
    assert svc._model_disabled_until > 0
    assert svc._model_disabled_until > time.time()