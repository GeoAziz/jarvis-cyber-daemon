"""
Orchestrator Node Main Application
Handles node coordination, monitoring, and API endpoints.
"""

import asyncio
from typing import Dict, List

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from prometheus_client import start_http_server, Counter, Gauge
from loguru import logger
from config import settings
from services import OrchestratorServices
from shared.logging import configure_logging
import os
import threading
import json


# Prometheus metrics (will be created in main guard)
node_status = None
node_requests = None

# Initialize FastAPI app
app = FastAPI(
    title="Super Jarvis Orchestrator",
    description="Central coordination node for the Super Jarvis cyber-intelligence system",
    version="1.0.0"
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
services = OrchestratorServices()

@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    # configure structured logging for the orchestrator
    app.logger = configure_logging("orchestrator", settings.NODE_ID if hasattr(settings, 'NODE_ID') else None)
    # Start Prometheus metrics server
    start_http_server(9090)
    app.logger.info("Prometheus metrics server started on port 9090")
    
    # Initialize core services
    try:
        # Ensure MinIO buckets exist
        services._init_minio()
        app.logger.info("MinIO buckets initialized")

        # Start a background thread to subscribe to inference_result messages
        def _redis_subscriber():
            pubsub = services.redis.pubsub()
            channel = os.getenv('REDIS_CHANNEL', 'threat-events')
            pubsub.subscribe(channel)
            app.logger.info("Orchestrator subscribed to Redis channel %s", channel)
            for msg in pubsub.listen():
                if not msg:
                    continue
                if msg.get('type') != 'message':
                    continue
                try:
                    data = json.loads(msg.get('data') or '{}')
                    if data.get('type') == 'inference_result':
                        services.process_inference_message(data)
                except Exception:
                    app.logger.exception('Failed to handle redis message')

        t = threading.Thread(target=_redis_subscriber, daemon=True)
        t.start()
        app.logger.info('Inference subscriber thread started')

        # Start background tasks
        asyncio.create_task(health_check_loop())
        app.logger.info("Health check loop started")

    except Exception as e:
        app.logger.error(f"Startup error: {str(e)}")
        raise

@app.get("/")
async def root():
    """Root endpoint - basic system info"""
    return {
        "name": "Super Jarvis Orchestrator",
        "status": "operational",
        "version": "1.0.0"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": services.redis.time()[0]}

@app.get("/nodes")
async def get_nodes() -> List[Dict]:
    """Get status of all registered nodes"""
    nodes = services.get_all_nodes()
    for node in nodes:
        node_status.labels(
            node_id=node["node_id"],
            node_type=node["type"]
        ).set(1 if node["status"] == "active" else 0)
    return nodes

@app.get("/nodes/{node_id}")
async def get_node(node_id: str):
    """Get detailed information about a specific node"""
    node = services.get_node_status(node_id)
    if not node:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found")
    return node

@app.post("/nodes/{node_id}/register")
async def register_node(node_id: str, node_type: str):
    """Register a new node in the system"""
    success = services.register_node(node_id, node_type)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to register node")
    return {"status": "registered", "node_id": node_id}

@app.put("/nodes/{node_id}/status")
async def update_status(node_id: str, status: str):
    """Update a node's operational status"""
    success = services.update_node_status(node_id, status)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to update node status")
    return {"status": "updated", "node_id": node_id}

@app.get("/nodes/{node_id}/metrics")
async def get_metrics(node_id: str):
    """Get performance metrics for a specific node"""
    metrics = services.get_node_metrics(node_id)
    if not metrics:
        raise HTTPException(status_code=404, detail=f"No metrics found for node {node_id}")
    return metrics

async def health_check_loop():
    """Background task to monitor node health"""
    while True:
        try:
            nodes = services.get_all_nodes()
            for node in nodes:
                node_id = node["node_id"]
                current_status = services.get_node_status(node_id)
                
                if current_status:
                    # Update Prometheus metrics
                    node_status.labels(
                        node_id=node_id,
                        node_type=node["type"]
                    ).set(1 if current_status["status"] == "active" else 0)
                    
                    app.logger.debug(f"Health check for node {node_id}: {current_status['status']}")
        except Exception as e:
            logger.error(f"Health check error: {str(e)}")
        
        await asyncio.sleep(60)  # Check every minute

if __name__ == "__main__":
    from prometheus_client import Gauge, Counter
    node_status = Gauge('node_status', 'Node operational status', ['node_id', 'node_type'])
    node_requests = Counter('node_requests', 'Number of requests per node', ['node_id', 'endpoint'])
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.API_PORT
    )