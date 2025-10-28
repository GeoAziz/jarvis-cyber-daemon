from fastapi import FastAPI, BackgroundTasks, UploadFile, File
from loguru import logger
import uvicorn
from datetime import datetime

from config import API_HOST, API_PORT, NODE_ROLE, NODE_ID
from services.data_service import DataService
from services.storage_service import StorageService
from services.message_service import MessageService
from shared.logging import configure_logging

app = FastAPI(title=f"JARVIS {NODE_ROLE.upper()} Node", version="1.0.0")
data_service = None
storage_service = None
message_service = None

@app.on_event("startup")
async def startup_event():
    global data_service, storage_service, message_service
    
    # Initialize services
    storage_service = StorageService()
    message_service = MessageService()
    data_service = DataService(storage_service, message_service)
    
    # Initialize model
    await data_service.initialize_model("/app/models/data")
    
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

@app.post("/dataset/upload")
async def upload_dataset(file: UploadFile = File(...)):
    """Upload a new dataset"""
    dataset_id = await data_service.store_dataset(file)
    return {"dataset_id": dataset_id, "status": "uploaded"}

@app.get("/dataset/{dataset_id}")
async def get_dataset(dataset_id: str):
    """Get dataset metadata and preview"""
    return await data_service.get_dataset(dataset_id)

@app.post("/dataset/{dataset_id}/process")
async def process_dataset(dataset_id: str, background_tasks: BackgroundTasks):
    """Process a dataset"""
    background_tasks.add_task(data_service.process_dataset, dataset_id)
    return {"dataset_id": dataset_id, "status": "processing"}

@app.get("/dataset/{dataset_id}/status")
async def get_processing_status(dataset_id: str):
    """Get dataset processing status"""
    return await data_service.get_processing_status(dataset_id)

@app.post("/dataset/{dataset_id}/analyze")
async def analyze_dataset(dataset_id: str):
    """Analyze dataset using the model"""
    if not data_service.model:
        return {"error": "Model not initialized"}
    
    result = await data_service._analyze_dataset_content(dataset_id)
    if not result:
        return {"error": "Dataset analysis failed"}
    
    return {
        "dataset_id": dataset_id,
        "analysis": result,
        "timestamp": datetime.utcnow().isoformat()
    }

@app.get("/model/status")
async def get_model_status():
    """Get model status and information"""
    return {
        "initialized": data_service.model is not None,
        "ready": data_service.model and data_service.model.is_ready() if data_service.model else False,
        "timestamp": datetime.utcnow().isoformat()
    }

if __name__ == "__main__":
    uvicorn.run(app, host=API_HOST, port=API_PORT)
