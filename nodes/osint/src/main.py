import asyncio
from fastapi import FastAPI, BackgroundTasks
from loguru import logger
import uvicorn
from datetime import datetime

from config import API_HOST, API_PORT, NODE_ROLE, NODE_ID
from services.osint_service import OsintService
from services.storage_service import StorageService
from services.message_service import MessageService
from shared.logging import configure_logging

app = FastAPI(title=f"JARVIS {NODE_ROLE.upper()} Node", version="1.0.0")
osint_service = None
storage_service = None
message_service = None

@app.on_event("startup")
async def startup_event():
    global osint_service, storage_service, message_service
    
    # Initialize services
    storage_service = StorageService()
    message_service = MessageService()
    osint_service = OsintService(storage_service, message_service)
    
    # Configure structured logging
    app.logger = configure_logging(NODE_ROLE, NODE_ID)
    app.logger.info(f"🚀 {NODE_ROLE} node {NODE_ID} started successfully")

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "node_role": NODE_ROLE,
        "node_id": NODE_ID,
        "timestamp": datetime.utcnow().isoformat()
    }

@app.post("/scan")
async def start_scan(background_tasks: BackgroundTasks):
    """Start an OSINT scanning operation"""
    scan_id = await osint_service.start_scan()
    background_tasks.add_task(osint_service.run_scan, scan_id)
    return {"scan_id": scan_id, "status": "started"}

@app.get("/scan/{scan_id}")
async def get_scan_status(scan_id: str):
    """Get the status of a specific scan"""
    return await osint_service.get_scan_status(scan_id)

if __name__ == "__main__":
    uvicorn.run(app, host=API_HOST, port=API_PORT)
