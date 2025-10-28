"""
Orchestrator Node Services Module
Handles core functionality for node management and coordination.
"""

from datetime import datetime
import json
from typing import Dict, List, Optional

import redis
from minio import Minio
from pymongo import MongoClient
from loguru import logger

from config import settings

class OrchestratorServices:
    def __init__(self):
        # Initialize Redis connection
        self.redis = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            password=settings.REDIS_PASSWORD,
            decode_responses=True
        )
        
        # Initialize MinIO client
        self.minio = Minio(
            settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            secure=False
        )
        
        # Initialize MongoDB connection
        self.mongo = MongoClient(settings.MONGO_URI)
        self.db = self.mongo[settings.MONGO_DB]
        
        # Ensure required buckets exist
        self._init_minio()
        
        logger.info("Orchestrator services initialized successfully")

    def _init_minio(self):
        """Initialize MinIO buckets and basic structure"""
        required_buckets = ['models', 'data', 'osint', 'threat', 'training']
        
        for bucket in required_buckets:
            try:
                if not self.minio.bucket_exists(bucket):
                    self.minio.make_bucket(bucket)
                    logger.info(f"Created MinIO bucket: {bucket}")
            except Exception as e:
                logger.error(f"Failed to create MinIO bucket {bucket}: {str(e)}")

    def register_node(self, node_id: str, node_type: str, status: str = "active") -> bool:
        """Register a node in the system"""
        try:
            node_info = {
                "node_id": node_id,
                "type": node_type,
                "status": status,
                "last_seen": datetime.utcnow().isoformat(),
                "registered_at": datetime.utcnow().isoformat()
            }
            
            # Store in Redis for quick access
            self.redis.hset(f"node:{node_id}", mapping=node_info)
            
            # Store in MongoDB for persistence
            self.db.nodes.update_one(
                {"node_id": node_id},
                {"$set": node_info},
                upsert=True
            )
            
            logger.info(f"Successfully registered node: {node_id} ({node_type})")
            return True
        except Exception as e:
            logger.error(f"Failed to register node {node_id}: {str(e)}")
            return False

    def get_node_status(self, node_id: str) -> Optional[Dict]:
        """Get current status of a node"""
        try:
            node_info = self.redis.hgetall(f"node:{node_id}")
            if node_info:
                return node_info
            
            # Fallback to MongoDB if not in Redis
            node_doc = self.db.nodes.find_one({"node_id": node_id})
            if node_doc:
                # Update Redis cache
                self.redis.hset(f"node:{node_id}", mapping=node_doc)
                return node_doc
            
            return None
        except Exception as e:
            logger.error(f"Error getting status for node {node_id}: {str(e)}")
            return None

    def get_all_nodes(self) -> List[Dict]:
        """Get status of all registered nodes"""
        try:
            nodes = []
            for node in self.db.nodes.find({}):
                node["_id"] = str(node["_id"])  # Convert ObjectId to string
                nodes.append(node)
            return nodes
        except Exception as e:
            logger.error(f"Error getting all nodes: {str(e)}")
            return []

    def update_node_status(self, node_id: str, status: str) -> bool:
        """Update a node's status"""
        try:
            update_info = {
                "status": status,
                "last_seen": datetime.utcnow().isoformat()
            }
            
            # Update Redis
            self.redis.hset(f"node:{node_id}", mapping=update_info)
            
            # Update MongoDB
            self.db.nodes.update_one(
                {"node_id": node_id},
                {"$set": update_info}
            )
            
            logger.info(f"Updated status for node {node_id}: {status}")
            return True
        except Exception as e:
            logger.error(f"Failed to update node {node_id} status: {str(e)}")
            return False

    def get_node_metrics(self, node_id: str) -> Dict:
        """Get performance metrics for a node"""
        try:
            metrics = self.redis.hgetall(f"metrics:{node_id}")
            return metrics or {}
        except Exception as e:
            logger.error(f"Error getting metrics for node {node_id}: {str(e)}")
            return {}

    def process_inference_message(self, message: Dict) -> None:
        """Process an incoming inference_result message: persist and attempt OSINT correlation.

        message: {"type": "inference_result", "meta": {...}, "result": {...}, "timestamp": ...}
        """
        try:
            # Persist inference for auditing
            self.db.inferences.insert_one({
                "message": message,
                "received_at": datetime.utcnow().isoformat()
            })

            # Attempt a lightweight correlation with OSINT findings stored in MinIO
            src_ip = message.get("meta", {}).get("src") or message.get("meta", {}).get("src_ip")
            correlated = False
            if src_ip:
                try:
                    # List recent scan objects in the MinIO bucket
                    prefix = "scans/"
                    for obj in self.minio.list_objects(settings.MINIO_BUCKET, prefix=prefix, recursive=True):
                        try:
                            data = self.minio.get_object(settings.MINIO_BUCKET, obj.object_name)
                            payload = json.loads(data.read().decode('utf-8'))
                            # payload is a list of findings
                            for finding in payload:
                                content = (finding.get('content_preview') or '') + ' ' + (finding.get('title') or '')
                                if src_ip in content or src_ip == finding.get('url'):
                                    # store correlation
                                    self.db.correlations.insert_one({
                                        "src_ip": src_ip,
                                        "inference": message,
                                        "finding": finding,
                                        "matched_at": datetime.utcnow().isoformat()
                                    })
                                    correlated = True
                                    break
                            if correlated:
                                break
                        except Exception:
                            continue
                except Exception:
                    logger.exception("OSINT correlation check failed")

            # If no correlation found, record as standalone inference
            if not correlated:
                logger.debug("No OSINT correlation for inference meta=%s", message.get('meta'))

        except Exception as e:
            logger.error(f"Failed to process inference message: {e}")