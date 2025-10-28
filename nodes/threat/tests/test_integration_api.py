import pytest
import sys
from pathlib import Path

# Place node src on path
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))

# Skip test if fastapi (TestClient) is not available in the environment
pytest.importorskip('fastapi')

from fastapi.testclient import TestClient
from main import app


def test_health_endpoint_returns_model_status():
    client = TestClient(app)
    r = client.get('/health')
    assert r.status_code == 200
    body = r.json()
    assert 'status' in body
    assert 'model_status' in body


def test_detect_endpoint_accepts_and_processes():
    client = TestClient(app)
    suspicious_packet = {
        "src_ip": "192.168.1.100",
        "dst_ip": "10.0.0.5",
        "length": 512,
        "protocol": "HTTP",
        "http_method": "POST",
        "http_path": "/admin",
        "payload": "exploit"
    }
    r = client.post('/detect', json=suspicious_packet)
    assert r.status_code == 200
    body = r.json()
    assert body.get('status') == 'processed'
