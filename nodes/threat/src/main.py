from fastapi import FastAPI, BackgroundTasks, Request
from loguru import logger
import uvicorn
from datetime import datetime
import uuid
import asyncio
import os

from config import API_HOST, API_PORT, NODE_ROLE, NODE_ID
from services.packet_service import PacketService
from services.analysis_service import AnalysisService
from services.storage_service import StorageService
from services.message_service import MessageService
from services.stream_consumer import StreamConsumer
from loguru import logger as loguru_logger
import sys
from shared.logging import configure_logging, TraceContext, get_trace_context
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from fastapi import Response

app = FastAPI(title=f"JARVIS {NODE_ROLE.upper()} Node", version="1.0.0")
packet_service = None
analysis_service = None
storage_service = None
message_service = None

@app.middleware("http")
async def trace_middleware(request: Request, call_next):
    # Generate trace ID if not present in headers
    trace_id = request.headers.get("X-Trace-ID") or str(uuid.uuid4())
    span_id = str(uuid.uuid4())
    
    # Create trace context for this request
    with TraceContext(trace_id=trace_id, span_id=span_id):
        # Add trace context to response headers
        response = await call_next(request)
        response.headers["X-Trace-ID"] = trace_id
        response.headers["X-Span-ID"] = span_id
        return response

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

    # Optionally start a Redis Streams consumer to process alerts from other nodes
    use_streams = os.getenv("USE_REDIS_STREAMS", "false").lower() in ("1", "true", "yes")
    if use_streams:
        # define an async handler which will process the incoming payloads
        async def _process_stream_message(message_id, payload):
            # Extract trace context from payload or create new one
            trace_id = None
            span_id = None
            if isinstance(payload, dict):
                trace_ctx = payload.get("trace_context", {})
                trace_id = trace_ctx.get("trace_id")
                span_id = trace_ctx.get("span_id")
            
            if not trace_id:
                trace_id = str(uuid.uuid4())
            span_id = str(uuid.uuid4())  # Always create new span for stream processing
            
            with TraceContext(trace_id=trace_id, span_id=span_id):
                trace_ctx = get_trace_context()
                logger.info(f"Processing stream message",
                          trace_id=trace_ctx.trace_id,
                          span_id=trace_ctx.span_id,
                          message_id=message_id)
                try:
                    # If payload contains a top-level 'anomalies' list, process each
                    if isinstance(payload, dict) and payload.get('anomalies'):
                        for a in payload.get('anomalies'):
                            # Add trace context to anomaly
                            if isinstance(a, dict):
                                a["trace_context"] = {
                                    "trace_id": trace_ctx.trace_id,
                                    "span_id": trace_ctx.span_id
                                }
                            # use the existing detection pipeline for each anomaly
                            try:
                                await analysis_service.process_detection_input(a)
                            except Exception as e:
                                logger.error(f"Failed to process anomaly from stream",
                                           trace_id=trace_ctx.trace_id,
                                           span_id=trace_ctx.span_id,
                                           message_id=message_id,
                                           error=str(e))
                                # write to DLQ
                                try:
                                    dlq_id = f"stream_{message_id}_{uuid.uuid4().hex[:8]}"
                                    await storage_service.store_dlq(dlq_id, {"message": payload}, reason="processing_failed")
                                except Exception as dlq_err:
                                    logger.error("Failed to write stream message to DLQ",
                                               trace_id=trace_ctx.trace_id,
                                               span_id=trace_ctx.span_id,
                                               message_id=message_id,
                                               error=str(dlq_err))
                        return True

                    # otherwise, attempt to process entire payload as a detection input
                    try:
                        # Add trace context if dict payload
                        if isinstance(payload, dict):
                            payload["trace_context"] = {
                                "trace_id": trace_ctx.trace_id,
                                "span_id": trace_ctx.span_id
                            }
                            input_payload = payload
                        else:
                            input_payload = {
                                "payload": payload,
                                "trace_context": {
                                    "trace_id": trace_ctx.trace_id,
                                    "span_id": trace_ctx.span_id
                                }
                            }
                        await analysis_service.process_detection_input(input_payload)
                        logger.info("Stream message processed successfully",
                                  trace_id=trace_ctx.trace_id,
                                  span_id=trace_ctx.span_id,
                                  message_id=message_id)
                        return True
                    except Exception as e:
                        logger.error(f"Stream message processing failed",
                                   trace_id=trace_ctx.trace_id,
                                   span_id=trace_ctx.span_id,
                                   message_id=message_id,
                                   error=str(e))
                        try:
                            dlq_id = f"stream_{message_id}_{uuid.uuid4().hex[:8]}"
                            await storage_service.store_dlq(dlq_id, {"message": payload}, reason="processing_failed")
                        except Exception as dlq_err:
                            logger.error("Failed to write stream message to DLQ",
                                       trace_id=trace_ctx.trace_id,
                                       span_id=trace_ctx.span_id,
                                       message_id=message_id,
                                       error=str(dlq_err))
                        return False
                except Exception as e:
                    logger.error(f"Unhandled error in stream message handler",
                               trace_id=trace_ctx.trace_id,
                               span_id=trace_ctx.span_id,
                               message_id=message_id,
                               error=str(e))
                    return False

        try:
            # create consumer and start read loop as background task
            stop_event = asyncio.Event()
            consumer = StreamConsumer(_process_stream_message)
            task = asyncio.create_task(consumer.read_loop(stop_event))
            # store on app state so shutdown can stop it
            app.state._stream_consumer = (consumer, stop_event, task)
            app.logger.info("Started Redis Streams consumer")
        except Exception as e:
            app.logger.error(f"Failed to start stream consumer: {e}")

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
    trace_ctx = get_trace_context()
    logger.info(f"Processing detection request", 
                trace_id=trace_ctx.trace_id,
                span_id=trace_ctx.span_id)
    
    try:
        data = await request.json()
        # Add trace context to data for downstream processing
        data["trace_context"] = {
            "trace_id": trace_ctx.trace_id,
            "span_id": trace_ctx.span_id
        }
        
        # Simulate packet analysis (for logs, treat as packet-like dict)
        if hasattr(analysis_service, "process_detection_input"):
            result = await analysis_service.process_detection_input(data)
            logger.info("Detection processing completed",
                       trace_id=trace_ctx.trace_id,
                       span_id=trace_ctx.span_id,
                       detection_result=result)
            return {"status": "processed", "result": result}

        # Fallback: try to call analyze_http_packet but swallow errors
        try:
            result = await analysis_service.analyze_http_packet(data)
        except Exception as e:
            logger.warning(f"Fallback analysis failed: {str(e)}",
                         trace_id=trace_ctx.trace_id,
                         span_id=trace_ctx.span_id,
                         error=str(e))
            result = {"warning": "analysis not available for dict input"}

        return {"status": "processed", "result": result}
    except Exception as e:
        logger.error(f"Detection request failed: {str(e)}",
                    trace_id=trace_ctx.trace_id,
                    span_id=trace_ctx.span_id,
                    error=str(e))
        raise

# New endpoint: /alerts
@app.get("/alerts")
async def get_alerts():
    """Get recent alerts (anomalies)"""
    return {"alerts": analysis_service.analysis_results[-5:] if analysis_service.analysis_results else []}


@app.post("/alerts")
async def post_alert(alert: dict):
    """Accept an external alert and forward it to the alert pipeline (store + publish)."""
    trace_ctx = get_trace_context()
    logger.info("Processing incoming alert",
                trace_id=trace_ctx.trace_id,
                span_id=trace_ctx.span_id)
    
    try:
        # Add trace context to alert
        alert["trace_context"] = {
            "trace_id": trace_ctx.trace_id,
            "span_id": trace_ctx.span_id
        }
        
        # Store alert using storage service
        analysis_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        await storage_service.store_analysis(analysis_id, [alert])
        logger.info("Alert stored successfully",
                   trace_id=trace_ctx.trace_id,
                   span_id=trace_ctx.span_id,
                   analysis_id=analysis_id)

        # Publish alert to message channel
        await message_service.publish_anomalies([alert])
        logger.info("Alert published to message channel",
                   trace_id=trace_ctx.trace_id,
                   span_id=trace_ctx.span_id,
                   analysis_id=analysis_id)

        return {"status": "accepted", "analysis_id": analysis_id}
    except Exception as e:
        logger.error(f"Failed to accept alert: {str(e)}",
                    trace_id=trace_ctx.trace_id,
                    span_id=trace_ctx.span_id,
                    error=str(e))
        return {"status": "error", "error": str(e)}


@app.on_event("shutdown")
async def shutdown_event():
    # Stop stream consumer if it was started
    try:
        sc_info = getattr(app.state, '_stream_consumer', None)
        if sc_info:
            consumer, stop_event, task = sc_info
            stop_event.set()
            # give it a short timeout to finish
            try:
                await asyncio.wait_for(task, timeout=5)
            except Exception:
                pass
            app.logger.info("Stream consumer stopped")
    except Exception:
        pass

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
