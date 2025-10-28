import sys
from pathlib import Path
from unittest.mock import patch, AsyncMock

# Make sure node src is on path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from services.analysis_service import AnalysisService


def test_initialize_model_fallback():
    mock_storage = object()
    mock_message = object()
    svc = AnalysisService(mock_storage, mock_message)

    # Patch ModelInterface.load_model to fail twice then succeed
    with patch('shared.model_interface.ModelInterface.load_model', new=AsyncMock(side_effect=[False, False, True])):
        # Call initialize_model (synchronous wrapper will await)
        import asyncio
        result = asyncio.get_event_loop().run_until_complete(svc.initialize_model('/nonexistent/path'))
        assert result is True