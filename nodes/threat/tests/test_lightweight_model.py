import pytest
import sys
from pathlib import Path
import types

# Mock loguru if not available
if 'loguru' not in sys.modules:
    class _Logger:
        def info(self, *a, **k): pass
        def warning(self, *a, **k): pass
        def error(self, *a, **k): pass
    sys.modules['loguru'] = types.SimpleNamespace(logger=_Logger())

# Ensure src is on path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))
# Also add repo root for shared module
REPO_ROOT = ROOT.parent.parent
sys.path.insert(0, str(REPO_ROOT))

try:
    from shared.model_interface import ModelInterface
except ImportError:
    # If shared not found via repo root, try node's copy
    from nodes.threat.shared.model_interface import ModelInterface

@pytest.mark.asyncio
async def test_distilbert_test_mode_env(monkeypatch):
    """
    Test that DISTILBERT_TEST_MODE=1 forces distilbert-base-uncased to load and inference works.
    """
    monkeypatch.setenv("DISTILBERT_TEST_MODE", "1")
    iface = ModelInterface(model_dir="/tmp")
    ok = await iface.load_model("should_not_matter")
    assert ok, "Model should load successfully in test mode"
    out = await iface.generate("This is a test.")
    # In test mode with distilbert (classification), expect label:score format
    assert isinstance(out, list), "Output should be a list"
    assert len(out) > 0, "Output list should not be empty"
    assert any(":" in str(x) for x in out), "Output should contain label:score format"
    monkeypatch.delenv("DISTILBERT_TEST_MODE")
