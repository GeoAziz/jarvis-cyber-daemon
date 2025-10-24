from datetime import datetime
import numpy as np
from sklearn.ensemble import IsolationForest
from loguru import logger
from typing import Dict, List
import json
from shared.model_interface import ModelInterface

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
        
    async def initialize_model(self, model_dir: str):
        """Initialize the model for threat analysis"""
        self.model = ModelInterface(model_dir)
        success = await self.model.load_model()
        if not success:
            logger.error("Failed to load model for threat analysis")
            return False
        return True
    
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
                
            # Use model to analyze content
            result = await self.model.analyze_text(http_content)
            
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
                        
                        model_analysis = await self.model.analyze_text(features_text)
                    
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
        except Exception as e:
            logger.error(f"Error storing anomalies: {str(e)}")
    
    async def _notify_anomalies(self, anomalies: List[Dict]):
        """Notify other nodes about detected anomalies"""
        try:
            await self.message_service.publish_anomalies(anomalies)
        except Exception as e:
            logger.error(f"Error notifying anomalies: {str(e)}")
    
    async def get_latest_analysis(self) -> Dict:
        """Get the latest analysis results"""
        if not self.analysis_results:
            return {"status": "no_analysis"}
        return self.analysis_results[-1]