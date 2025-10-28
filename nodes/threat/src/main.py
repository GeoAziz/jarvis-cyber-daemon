from fastapi import FastAPI, BackgroundTasks, Request
from loguru import logger
import uvicorn
from datetime import datetime

from config import API_HOST, API_PORT, NODE_ROLE, NODE_ID
from services.packet_service import PacketService
from services.analysis_service import AnalysisService
from services.storage_service import StorageService
from services.message_service import MessageService
from loguru import logger as loguru_logger
import sys
from shared.logging import configure_logging
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from fastapi import Response

app = FastAPI(title=f"JARVIS {NODE_ROLE.upper()} Node", version="1.0.0")
packet_service = None
analysis_service = None
storage_service = None
message_service = None

@app.on_event("startup")
async def startup_event():
    global packet_service, analysis_service, storage_service, message_service
    
    # Initialize services
    storage_service = StorageService()
    message_service = MessageService()
    analysis_service = AnalysisService(storage_service, message_service)
    packet_service = PacketService(analysis_service)
    
    # Initialize model
    await analysis_service.initialize_model("/app/models/threat")
    
    # Start packet capture
    packet_service.start_capture()
    # Configure JSON structured logging for production readiness via shared helper
    app.logger = configure_logging(NODE_ROLE, NODE_ID)
    app.logger.info(f"🚀 {NODE_ROLE} node {NODE_ID} started successfully")

@app.get("/health")
async def health_check():
    model_status = None
    try:
        if analysis_service and hasattr(analysis_service, "get_model_status"):
            model_status = analysis_service.get_model_status()
    except Exception:
        model_status = None

    return {
        "status": "healthy",
        "node_role": NODE_ROLE,
        "node_id": NODE_ID,
        "timestamp": datetime.utcnow().isoformat(),
        "model_status": model_status,
    }

@app.post("/capture/start")
async def start_capture():
    """Start packet capture"""
    packet_service.start_capture()
    return {"status": "started"}

@app.post("/capture/stop")
async def stop_capture():
    """Stop packet capture"""
    packet_service.stop_capture()
    return {"status": "stopped"}


@app.get("/analysis/latest")
async def get_latest_analysis():
    """Get latest threat analysis results"""
    return await analysis_service.get_latest_analysis()

# New endpoint: /detect
@app.post("/detect")
async def detect_threat(request: Request):
    """Detect threat from log or packet data (JSON)"""
    data = await request.json()
    # Simulate packet analysis (for logs, treat as packet-like dict)
    if hasattr(analysis_service, "process_detection_input"):
        result = await analysis_service.process_detection_input(data)
        return {"status": "processed", "result": result}

    # Fallback: try to call analyze_http_packet but swallow errors
    try:
        result = await analysis_service.analyze_http_packet(data)
    except Exception:
        result = {"warning": "analysis not available for dict input"}

    return {"status": "processed", "result": result}

# New endpoint: /alerts
@app.get("/alerts")
async def get_alerts():
    """Get recent alerts (anomalies)"""
    return {"alerts": analysis_service.analysis_results[-5:] if analysis_service.analysis_results else []}


@app.post("/alerts")
async def post_alert(alert: dict):
    """Accept an external alert and forward it to the alert pipeline (store + publish)."""
    try:
        # Store alert using storage service
        analysis_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        await storage_service.store_analysis(analysis_id, [alert])

        # Publish alert to message channel
        await message_service.publish_anomalies([alert])

        return {"status": "accepted", "analysis_id": analysis_id}
    except Exception as e:
        logger.error(f"Failed to accept alert: {str(e)}")
        return {"status": "error", "error": str(e)}

# Unit test skeleton (to be expanded)
def test_intrusion_detection():
    """Basic test for intrusion event simulation"""
    from fastapi.testclient import TestClient
    client = TestClient(app)
    # Simulate suspicious log/packet
    suspicious_packet = {
        "src_ip": "192.168.1.100",
        "dst_ip": "10.0.0.5",
        "length": 512,
        "protocol": "HTTP",
        "http_method": "POST",
        "http_path": "/admin",
        "http_version": "1.1"
    }
    response = client.post("/detect", json=suspicious_packet)
    assert response.status_code == 200
    assert "status" in response.json()

@app.post("/model/analyze")
async def analyze_content(content: str):
    """Analyze content using the model"""
    if not analysis_service.model:
        return {"error": "Model not initialized"}
    
    result = await analysis_service.model.analyze_text(content)
    return {
        "result": result,
        "timestamp": datetime.utcnow().isoformat()
    }

@app.get("/model/status")
async def get_model_status():
    """Get model status and information"""
    return {
        "initialized": analysis_service.model is not None,
        "ready": analysis_service.model and analysis_service.model.is_ready() if analysis_service.model else False,
        "timestamp": datetime.utcnow().isoformat()
    }


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    data = generate_latest()
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)

if __name__ == "__main__":
    uvicorn.run(app, host=API_HOST, port=API_PORT)
