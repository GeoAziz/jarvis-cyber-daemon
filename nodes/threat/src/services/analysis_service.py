from datetime import datetime
import os
import time
import asyncio
import numpy as np
from sklearn.ensemble import IsolationForest
from loguru import logger
from typing import Dict, List
import json
from shared.model_interface import ModelInterface
import config as node_config
import redis

# Prometheus metrics (safe import fallback)
try:
    from prometheus_client import Counter, Histogram

    ANOMALIES_STORED = Counter(
        "threat_anomalies_stored_total",
        "Total number of anomalies stored by threat node",
    )
    ALERTS_PUBLISHED = Counter(
        "threat_alerts_published_total",
        "Total number of alerts published to Redis by threat node",
    )
    MODEL_INFERENCE_LATENCY = Histogram(
        "threat_model_inference_seconds",
        "Model inference latency in seconds",
    )
    MODEL_FAILURES = Counter(
        "threat_model_failures_total",
        "Total number of model inference failures (timeouts/errors)",
    )
    MODEL_CBR_TRIPS = Counter(
        "threat_model_circuit_breaker_trips_total",
        "Total number of times the model circuit-breaker tripped",
    )
except Exception:
    class _Noop:
        def inc(self, *a, **k):
            return None

        def observe(self, *a, **k):
            return None

        def time(self):
            class _Ctx:
                def __enter__(self):
                    return None

                def __exit__(self, exc_type, exc, tb):
                    return None

            return _Ctx()

    ANOMALIES_STORED = _Noop()
    ALERTS_PUBLISHED = _Noop()
    MODEL_INFERENCE_LATENCY = _Noop()
    MODEL_FAILURES = _Noop()
    MODEL_CBR_TRIPS = _Noop()

class AnalysisService:
    def __init__(self, storage_service, message_service):
        self.storage_service = storage_service
        self.message_service = message_service
        self.model = None
        self.anomaly_detector = IsolationForest(
            contamination=0.1,
            random_state=42
        )
        self.recent_packets = []
        self.analysis_results = []
        # Circuit-breaker state for model inference
        self._model_failures = 0
        self._model_disabled_until = 0.0
        # Allow one half-open probe after cooldown expires
        self._half_open_probe_allowed = False
        
    async def initialize_model(self, model_dir: str):
        """Initialize the model for threat analysis"""
        # Try a few model candidates in order: local path default, then security-specialized
        candidates = [
            model_dir,  # local path first
            "ZySec-AI/SecurityLLM",
            "ehsanaghaei/SecureBERT",
            "meta/llama-2-7b",
        ]

        last_err = None
        for candidate in candidates:
            try:
                # If candidate is a path (model_dir), pass the directory and allow ModelInterface
                # to resolve local vs hub loading internally. Otherwise pass the name.
                self.model = ModelInterface(model_dir)
                success = await self.model.load_model(model_name=candidate if candidate != model_dir else os.path.basename(model_dir))
                if success:
                    logger.info(f"Loaded model candidate: {candidate}")
                    return True
            except Exception as e:
                last_err = e
                logger.warning(f"Model candidate {candidate} failed: {e}")

        logger.error(f"Failed to load any model for threat analysis. Last error: {last_err}")
        return False
    
    async def analyze_http_packet(self, packet):
        """Analyze HTTP packet for potential threats"""
        try:
            # Extract features from packet
            features = self._extract_packet_features(packet)
            
            # Store packet data
            self.recent_packets.append(features)
            
            # Perform anomaly detection when we have enough packets
            if len(self.recent_packets) >= 100:
                await self._detect_anomalies()
            
            # Perform deep packet analysis if model is available
            if self.model:
                analysis = await self._analyze_packet_content(packet)
                if analysis and analysis.get("threat_detected"):
                    await self._store_anomalies([{
                        **features,
                        **analysis,
                        "detection_time": datetime.now().isoformat()
                    }])
        
        except Exception as e:
            logger.error(f"Error analyzing packet: {str(e)}")
            
    async def _analyze_packet_content(self, packet) -> Dict:
        """Perform deep analysis of packet content using the model"""
        try:
            if not packet.haslayer("HTTPRequest"):
                return None
                
            # Extract HTTP content for analysis
            http_content = self._extract_http_content(packet)
            if not http_content:
                return None
                
            # Circuit-breaker: skip model if currently disabled
            now = time.time()
            if now < self._model_disabled_until:
                logger.warning("Model enrichment skipped due to circuit-breaker until %s", self._model_disabled_until)
                return None
            # If cooldown just expired, allow one half-open probe
            if self._model_disabled_until and now >= self._model_disabled_until:
                self._half_open_probe_allowed = True
                self._model_disabled_until = 0

            # If configured, enqueue inference to external worker instead of local model
            use_queue = os.getenv("USE_INFERENCE_QUEUE", "false").lower() in ("1", "true", "yes")
            if use_queue:
                try:
                    self._enqueue_inference(http_content, {"src": packet.getlayer("IP").src, "dst": packet.getlayer("IP").dst})
                    logger.info("Enqueued content for external inference worker")
                except Exception as e:
                    logger.warning(f"Failed to enqueue inference: {e}")
                return None

            # Use model to analyze content (run off-loop with timeout and latency metric)
            inference_timeout = getattr(node_config, "MODEL_INFERENCE_TIMEOUT", 5)
            try:
                with MODEL_INFERENCE_LATENCY.time():
                    coro = asyncio.to_thread(self.model.analyze_text, http_content)
                    result = await asyncio.wait_for(coro, timeout=inference_timeout)
                # success -> reset failure counter and clear half-open probe flag
                self._model_failures = 0
                self._half_open_probe_allowed = False
            except asyncio.TimeoutError:
                logger.warning("model analysis timed out after %s seconds", inference_timeout)
                self._model_failures += 1
                try:
                    MODEL_FAILURES.inc()
                except Exception:
                    pass
                # If this was a half-open probe, re-trip immediately; otherwise trip if threshold exceeded
                max_failures = getattr(node_config, "MODEL_CIRCUIT_BREAKER_MAX_FAILURES", 3)
                if self._half_open_probe_allowed:
                    cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                    self._model_disabled_until = time.time() + cooldown
                    logger.warning("Model circuit-breaker re-tripped for %s seconds (half-open probe failed)", cooldown)
                    try:
                        MODEL_CBR_TRIPS.inc()
                    except Exception:
                        pass
                    self._half_open_probe_allowed = False
                elif self._model_failures >= max_failures:
                    cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                    self._model_disabled_until = time.time() + cooldown
                    logger.warning("Model circuit-breaker tripped for %s seconds", cooldown)
                return None
            except Exception as e:
                logger.warning("model analysis error: %s", e)
                self._model_failures += 1
                try:
                    MODEL_FAILURES.inc()
                except Exception:
                    pass
                # If this was a half-open probe, re-trip immediately; otherwise trip if threshold exceeded
                max_failures = getattr(node_config, "MODEL_CIRCUIT_BREAKER_MAX_FAILURES", 3)
                if self._half_open_probe_allowed:
                    cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                    self._model_disabled_until = time.time() + cooldown
                    logger.warning("Model circuit-breaker re-tripped for %s seconds (half-open probe failed)", cooldown)
                    try:
                        MODEL_CBR_TRIPS.inc()
                    except Exception:
                        pass
                    self._half_open_probe_allowed = False
                elif self._model_failures >= max_failures:
                    cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                    self._model_disabled_until = time.time() + cooldown
                    logger.warning("Model circuit-breaker tripped for %s seconds", cooldown)
                return None
            
            return {
                "threat_score": result.get("threat_score", 0.0),
                "threat_detected": result.get("threat_score", 0.0) > 0.7,
                "threat_type": result.get("classification", "unknown"),
                "analysis_confidence": result.get("confidence", 0.0)
            }
            
        except Exception as e:
            logger.error(f"Error in packet content analysis: {str(e)}")
            return None
            
    def _extract_http_content(self, packet) -> str:
        """Extract relevant HTTP content for analysis"""
        try:
            content = []
            
            if packet.haslayer("HTTPRequest"):
                http = packet.getlayer("HTTPRequest")
                if http.Method:
                    content.append(f"Method: {http.Method.decode()}")
                if http.Path:
                    content.append(f"Path: {http.Path.decode()}")
                if http.Http_Version:
                    content.append(f"Version: {http.Http_Version.decode()}")
                    
            if packet.haslayer("Raw"):
                raw = packet.getlayer("Raw").load
                try:
                    content.append(f"Content: {raw.decode()}")
                except:
                    pass
                    
            return " | ".join(content)
            
        except Exception as e:
            logger.error(f"Error extracting HTTP content: {str(e)}")
            return None
    
    def _extract_packet_features(self, packet) -> Dict:
        """Extract relevant features from packet for analysis"""
        features = {
            "timestamp": datetime.now().isoformat(),
            "length": len(packet),
            "protocol": packet.lastlayer().name,
            "src_ip": packet.getlayer("IP").src,
            "dst_ip": packet.getlayer("IP").dst,
            "src_port": packet.getlayer("TCP").sport if packet.haslayer("TCP") else None,
            "dst_port": packet.getlayer("TCP").dport if packet.haslayer("TCP") else None,
        }
        
        if packet.haslayer("HTTPRequest"):
            http_layer = packet.getlayer("HTTPRequest")
            features.update({
                "http_method": http_layer.Method.decode() if http_layer.Method else None,
                "http_path": http_layer.Path.decode() if http_layer.Path else None,
                "http_version": http_layer.Http_Version.decode() if http_layer.Http_Version else None,
            })
        
        return features
    
    async def _detect_anomalies(self):
        """Perform anomaly detection on recent packets"""
        try:
            # Prepare feature matrix
            X = np.array([[
                len(p["src_ip"]),
                p["length"],
                hash(p["src_ip"] + str(p["src_port"])) % 1000
            ] for p in self.recent_packets])
            
            # Fit and predict
            scores = self.anomaly_detector.fit_predict(X)
            
            # Process anomalies
            anomalies = []
            for i, score in enumerate(scores):
                if score == -1:  # Anomaly detected
                    packet_data = self.recent_packets[i]
                    
                    # Additional model-based analysis for confirmed anomalies
                    model_analysis = None
                    if self.model:
                        features_text = f"Source: {packet_data['src_ip']}:{packet_data['src_port']} | "
                        features_text += f"Destination: {packet_data['dst_ip']}:{packet_data['dst_port']} | "
                        features_text += f"Protocol: {packet_data['protocol']} | "
                        features_text += f"Length: {packet_data['length']}"
                        # Circuit-breaker: skip model if currently disabled
                        now = time.time()
                        if now < self._model_disabled_until:
                            logger.warning("Model enrichment skipped due to circuit-breaker until %s", self._model_disabled_until)
                            model_analysis = {"error": "circuit_breaker_disabled"}
                        else:
                            # If cooldown just expired, allow one half-open probe
                            if self._model_disabled_until and now >= self._model_disabled_until:
                                self._half_open_probe_allowed = True
                                self._model_disabled_until = 0
                            # run model inference with timeout and latency metric
                            inference_timeout = getattr(node_config, "MODEL_INFERENCE_TIMEOUT", 5)
                            try:
                                with MODEL_INFERENCE_LATENCY.time():
                                    coro = asyncio.to_thread(self.model.analyze_text, features_text)
                                    model_analysis = await asyncio.wait_for(coro, timeout=inference_timeout)
                                # success
                                self._model_failures = 0
                                self._half_open_probe_allowed = False
                            except asyncio.TimeoutError:
                                logger.warning("model analysis timed out after %s seconds", inference_timeout)
                                model_analysis = {"error": "timeout"}
                                self._model_failures += 1
                                try:
                                    MODEL_FAILURES.inc()
                                except Exception:
                                    pass
                                # If this was a half-open probe, re-trip immediately
                                if self._half_open_probe_allowed:
                                    cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                                    self._model_disabled_until = time.time() + cooldown
                                    logger.warning("Model circuit-breaker re-tripped for %s seconds (half-open probe failed)", cooldown)
                                    try:
                                        MODEL_CBR_TRIPS.inc()
                                    except Exception:
                                        pass
                                    self._half_open_probe_allowed = False
                                    # don't continue analysis path
                                    model_analysis = {"error": "timeout"}
                            except Exception as e:
                                logger.warning("model analysis failed: %s", e)
                                model_analysis = {"error": str(e)}
                                self._model_failures += 1
                                try:
                                    MODEL_FAILURES.inc()
                                except Exception:
                                    pass
                                if self._half_open_probe_allowed:
                                    cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                                    self._model_disabled_until = time.time() + cooldown
                                    logger.warning("Model circuit-breaker re-tripped for %s seconds (half-open probe failed)", cooldown)
                                    try:
                                        MODEL_CBR_TRIPS.inc()
                                    except Exception:
                                        pass
                                    self._half_open_probe_allowed = False

                            max_failures = getattr(node_config, "MODEL_CIRCUIT_BREAKER_MAX_FAILURES", 3)
                            if self._model_failures >= max_failures:
                                cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                                self._model_disabled_until = time.time() + cooldown
                                logger.warning("Model circuit-breaker tripped for %s seconds", cooldown)
                                try:
                                    MODEL_CBR_TRIPS.inc()
                                except Exception:
                                    pass
                    
                    anomaly = {
                        **packet_data,
                        "anomaly_score": float(score),
                        "detection_time": datetime.now().isoformat()
                    }
                    
                    if model_analysis:
                        anomaly.update({
                            "threat_score": model_analysis.get("threat_score", 0.0),
                            "threat_type": model_analysis.get("classification", "unknown"),
                            "analysis_confidence": model_analysis.get("confidence", 0.0)
                        })
                    
                    anomalies.append(anomaly)
            
            if anomalies:
                # Store anomalies
                await self._store_anomalies(anomalies)
                
                # Notify other nodes
                await self._notify_anomalies(anomalies)
            
            # Clear recent packets
            self.recent_packets = []
            
        except Exception as e:
            logger.error(f"Error in anomaly detection: {str(e)}")
    
    async def _store_anomalies(self, anomalies: List[Dict]):
        """Store detected anomalies"""
        try:
            analysis_id = datetime.now().strftime("%Y%m%d_%H%M%S")
            await self.storage_service.store_analysis(analysis_id, anomalies)
            self.analysis_results.append({
                "analysis_id": analysis_id,
                "timestamp": datetime.now().isoformat(),
                "anomalies": anomalies
            })
            try:
                # increment prometheus counter if available
                ANOMALIES_STORED.inc(len(anomalies) if hasattr(anomalies, '__len__') else 1)
            except Exception:
                pass
        except Exception as e:
            logger.error(f"Error storing anomalies: {str(e)}")

    def _enqueue_inference(self, text: str, meta: dict):
        """Push a job to the inference queue in Redis for processing by an external worker."""
        try:
            redis_host = getattr(node_config, "REDIS_HOST", "redis")
            redis_port = getattr(node_config, "REDIS_PORT", 6379)
            queue_name = os.getenv("REDIS_INFERENCE_QUEUE", "inference-queue")
            redis_password = os.getenv("REDIS_PASSWORD", None)
            client = redis.Redis(host=redis_host, port=redis_port, decode_responses=True, password=redis_password)
            job = {"text": text, "meta": meta, "timestamp": datetime.now().isoformat()}
            use_streams = os.getenv("USE_REDIS_STREAMS", "false").lower() in ("1", "true", "yes")
            if use_streams:
                stream_name = f"{queue_name}-stream"
                try:
                    # use field 'job' for the message payload
                    client.xadd(stream_name, {'job': json.dumps(job)})
                except Exception as e:
                    logger.error(f"Failed to XADD to stream {stream_name}: {e}")
                    # fallback to list push
                    client.rpush(queue_name, json.dumps(job))
            else:
                client.rpush(queue_name, json.dumps(job))
        except Exception as e:
            logger.error(f"Failed to enqueue inference job: {e}")
    
    async def _notify_anomalies(self, anomalies: List[Dict]):
        """Notify other nodes about detected anomalies"""
        try:
            await self.message_service.publish_anomalies(anomalies)
            try:
                ALERTS_PUBLISHED.inc(len(anomalies) if hasattr(anomalies, '__len__') else 1)
            except Exception:
                pass
        except Exception as e:
            logger.error(f"Error notifying anomalies: {str(e)}")
    
    async def get_latest_analysis(self) -> Dict:
        """Get the latest analysis results"""
        if not self.analysis_results:
            return {"status": "no_analysis"}
        return self.analysis_results[-1]

    def get_model_status(self) -> Dict:
        """Return model and circuit-breaker status for health checks and observability."""
        try:
            return {
                "initialized": bool(self.model is not None),
                "ready": bool(self.model and getattr(self.model, "is_ready", lambda: False)()),
                "failure_count": int(self._model_failures),
                "disabled_until": float(self._model_disabled_until),
                "half_open_allowed": bool(self._half_open_probe_allowed),
            }
        except Exception:
            return {"initialized": False, "ready": False}

    async def process_detection_input(self, pkt_dict: Dict) -> Dict:
        """Process a simulated packet or log submitted as a dict (used by /detect endpoint).

        This implements a lightweight rule-based check for quick testing and can
        be extended to call full analysis pipelines.
        """
        try:
            features = {
                "timestamp": datetime.now().isoformat(),
                "src_ip": pkt_dict.get("src_ip"),
                "dst_ip": pkt_dict.get("dst_ip"),
                "length": pkt_dict.get("length", 0),
                "protocol": pkt_dict.get("protocol"),
                "http_method": pkt_dict.get("http_method"),
                "http_path": pkt_dict.get("http_path"),
            }

            # Simple rule: suspicious if POST to /admin or large payload
            suspicious = False
            reasons = []
            path = features.get("http_path") or ""
            method = (features.get("http_method") or "").upper()
            if "/admin" in path:
                suspicious = True
                reasons.append("access_to_admin_path")
            if method == "POST" and features.get("length", 0) > 400:
                suspicious = True
                reasons.append("large_post_request")

            if suspicious:
                anomaly = {**features, "reasons": reasons, "detection_time": datetime.now().isoformat()}

                # Enrich detection with model if available (with timeout/circuit-breaker)
                if self.model:
                    now = time.time()
                    if now < self._model_disabled_until:
                        logger.warning("Model enrichment skipped due to circuit-breaker until %s", self._model_disabled_until)
                        anomaly["model"] = {"error": "circuit_breaker_disabled"}
                    else:
                        # If cooldown just expired, allow one half-open probe
                        if self._model_disabled_until and now >= self._model_disabled_until:
                            self._half_open_probe_allowed = True
                            self._model_disabled_until = 0
                        inference_timeout = getattr(node_config, "MODEL_INFERENCE_TIMEOUT", 5)
                        # If configured, enqueue inference instead of local call
                        use_queue = os.getenv("USE_INFERENCE_QUEUE", "false").lower() in ("1", "true", "yes")
                        if use_queue:
                            try:
                                self._enqueue_inference(pkt_dict.get("payload", ""), {"src": pkt_dict.get("src_ip"), "dst": pkt_dict.get("dst_ip")})
                                anomaly["model"] = {"enqueued": True}
                            except Exception as e:
                                logger.warning(f"Failed to enqueue inference: {e}")
                                anomaly["model"] = {"error": "enqueue_failed"}
                        else:
                            try:
                                with MODEL_INFERENCE_LATENCY.time():
                                    coro = asyncio.to_thread(self.model.analyze_text, pkt_dict.get("payload", ""))
                                    model_result = await asyncio.wait_for(coro, timeout=inference_timeout)
                                anomaly["model"] = model_result
                                self._model_failures = 0
                                self._half_open_probe_allowed = False
                            except asyncio.TimeoutError:
                                logger.warning("model analysis timed out after %s seconds", inference_timeout)
                                anomaly["model"] = {"error": "timeout", "timeout_sec": inference_timeout}
                                self._model_failures += 1
                                try:
                                    MODEL_FAILURES.inc()
                                except Exception:
                                    pass
                                # If this was a half-open probe, re-trip immediately
                                if self._half_open_probe_allowed:
                                    cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                                    self._model_disabled_until = time.time() + cooldown
                                    logger.warning("Model circuit-breaker re-tripped for %s seconds (half-open probe failed)", cooldown)
                                    try:
                                        MODEL_CBR_TRIPS.inc()
                                    except Exception:
                                        pass
                                    self._half_open_probe_allowed = False
                            except Exception as e:
                                logger.warning("model analysis error: %s", e)
                                anomaly["model"] = {"error": str(e)}
                                self._model_failures += 1
                                try:
                                    MODEL_FAILURES.inc()
                                except Exception:
                                    pass
                                if self._half_open_probe_allowed:
                                    cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                                    self._model_disabled_until = time.time() + cooldown
                                    logger.warning("Model circuit-breaker re-tripped for %s seconds (half-open probe failed)", cooldown)
                                    try:
                                        MODEL_CBR_TRIPS.inc()
                                    except Exception:
                                        pass
                                    self._half_open_probe_allowed = False

                        max_failures = getattr(node_config, "MODEL_CIRCUIT_BREAKER_MAX_FAILURES", 3)
                        if self._model_failures >= max_failures:
                            cooldown = getattr(node_config, "MODEL_CIRCUIT_BREAKER_COOLDOWN", 60)
                            self._model_disabled_until = time.time() + cooldown
                            logger.warning("Model circuit-breaker tripped for %s seconds", cooldown)
                            try:
                                MODEL_CBR_TRIPS.inc()
                            except Exception:
                                pass

                await self._store_anomalies([anomaly])
                await self._notify_anomalies([anomaly])
                return {"threat_detected": True, "anomaly": anomaly}

            # If no rule matched, return not-detected
            return {"threat_detected": False}

        except Exception as e:
            logger.error(f"Error processing detection input: {str(e)}")
            return {"error": str(e)}