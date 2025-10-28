import sys
from pathlib import Path
import types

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

# minimal sklearn stub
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


def test_get_model_status_contains_fields():
    storage = DummyStorage()
    message = DummyMessage()
    svc = AnalysisService(storage, message)

    # Initially no model
    status = svc.get_model_status()
    assert status['initialized'] is False
    assert status['ready'] is False

    # Attach a model and update internal state
    class M:
        def is_ready(self):
            return True
    svc.model = M()
    svc._model_failures = 2
    svc._model_disabled_until = 0.0
    svc._half_open_probe_allowed = False

    status = svc.get_model_status()
    assert status['initialized'] is True
    assert status['ready'] is True
    assert status['failure_count'] == 2
    assert status['disabled_until'] == 0.0
    assert status['half_open_allowed'] is False