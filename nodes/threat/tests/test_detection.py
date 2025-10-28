import pytest
import subprocess
import time
import requests
import os
import sys
from pathlib import Path

# Ensure node src directory is on path so imports like `from config import ...` work
ROOT = Path(__file__).resolve().parents[1]  # nodes/threat
SRC = ROOT / 'src'
sys.path.insert(0, str(SRC))

from main import app


def test_detect_endpoint():
    suspicious_packet = {
        "src_ip": "192.168.1.100",
        "dst_ip": "10.0.0.5",
        "length": 512,
        "protocol": "HTTP",
        "http_method": "POST",
        "http_path": "/admin",
        "http_version": "1.1"
    }

    # Create AnalysisService with mock storage and message services to test detection logic directly
    from services.analysis_service import AnalysisService
    from types import SimpleNamespace
    import asyncio

    mock_storage = SimpleNamespace()
    async def store_analysis(analysis_id, anomalies):
        return True
    mock_storage.store_analysis = store_analysis

    mock_message = SimpleNamespace()
    async def publish_anomalies(anomalies):
        return True
    # For compatibility with existing API which uses awaitable publish_anomalies
    mock_message.publish_anomalies = publish_anomalies

    analysis = AnalysisService(mock_storage, mock_message)
    # Call the coroutine directly
    result = asyncio.get_event_loop().run_until_complete(analysis.process_detection_input(suspicious_packet))
    assert isinstance(result, dict)
    assert result.get('threat_detected') is True
