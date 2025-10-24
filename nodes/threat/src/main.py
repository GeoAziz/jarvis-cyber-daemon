from fastapi import FastAPI, BackgroundTasks
from loguru import logger
import uvicorn
from datetime import datetime

from config import API_HOST, API_PORT, NODE_ROLE, NODE_ID
from services.packet_service import PacketService
from services.analysis_service import AnalysisService
from services.storage_service import StorageService
from services.message_service import MessageService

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
    logger.info(f"🚀 {NODE_ROLE} node {NODE_ID} started successfully")

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "node_role": NODE_ROLE,
        "node_id": NODE_ID,
        "timestamp": datetime.utcnow().isoformat()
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

if __name__ == "__main__":
    uvicorn.run(app, host=API_HOST, port=API_PORT)
