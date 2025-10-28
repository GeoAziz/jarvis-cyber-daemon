from fastapi import FastAPI, BackgroundTasks
from loguru import logger
import uvicorn
from datetime import datetime

from config import API_HOST, API_PORT, NODE_ROLE, NODE_ID
from services.training_service import TrainingService
from services.storage_service import StorageService
from services.message_service import MessageService
from shared.logging import configure_logging

app = FastAPI(title=f"JARVIS {NODE_ROLE.upper()} Node", version="1.0.0")
training_service = None
storage_service = None
message_service = None

@app.on_event("startup")
async def startup_event():
    global training_service, storage_service, message_service
    
    # Initialize services
    storage_service = StorageService()
    message_service = MessageService()
    training_service = TrainingService(storage_service, message_service)
    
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

@app.post("/model/train")
async def train_model(model_config: dict, background_tasks: BackgroundTasks):
    """Start model training"""
    job_id = await training_service.create_training_job(model_config)
    background_tasks.add_task(training_service.run_training_job, job_id)
    return {"job_id": job_id, "status": "started"}

@app.get("/model/job/{job_id}")
async def get_training_status(job_id: str):
    """Get training job status"""
    return await training_service.get_training_status(job_id)

@app.get("/model/{model_id}")
async def get_model(model_id: str):
    """Get model metadata and metrics"""
    return await training_service.get_model_info(model_id)

@app.post("/model/{model_id}/deploy")
async def deploy_model(model_id: str):
    """Deploy a trained model"""
    return await training_service.deploy_model(model_id)

@app.get("/model/{model_id}/metrics")
async def get_model_metrics(model_id: str):
    """Get detailed model metrics"""
    model_info = await training_service.get_model_info(model_id)
    if "error" in model_info:
        return model_info
        
    return {
        "model_id": model_id,
        "metrics": model_info.get("metrics", {}),
        "final_metrics": model_info.get("final_metrics", {}),
        "timestamp": datetime.utcnow().isoformat()
    }

@app.post("/model/{model_id}/validate")
async def validate_model(model_id: str, validation_data: dict):
    """Validate model on new data"""
    model_info = await training_service.get_model_info(model_id)
    if "error" in model_info:
        return model_info
        
    result = await training_service.validate_model(model_id, validation_data)
    return {
        "model_id": model_id,
        "validation_results": result,
        "timestamp": datetime.utcnow().isoformat()
    }

@app.get("/model/available")
async def list_available_models():
    """List all available trained models"""
    models = await training_service.list_models()
    return {
        "models": models,
        "timestamp": datetime.utcnow().isoformat()
    }

if __name__ == "__main__":
    uvicorn.run(app, host=API_HOST, port=API_PORT)
