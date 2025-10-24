from minio import Minio
from loguru import logger
import json
from io import BytesIO
from typing import Dict, List

from config import MINIO_ENDPOINT, MINIO_ACCESS_KEY, MINIO_SECRET_KEY, MINIO_BUCKET

class StorageService:
    def __init__(self):
        self.client = Minio(
            MINIO_ENDPOINT,
            access_key=MINIO_ACCESS_KEY,
            secret_key=MINIO_SECRET_KEY,
            secure=False
        )
        
        # Ensure bucket exists
        self._initialize_bucket()
    
    def _initialize_bucket(self):
        """Initialize the MinIO bucket if it doesn't exist"""
        try:
            if not self.client.bucket_exists(MINIO_BUCKET):
                self.client.make_bucket(MINIO_BUCKET)
                logger.info(f"Created bucket: {MINIO_BUCKET}")
        except Exception as e:
            logger.error(f"Failed to initialize MinIO bucket: {str(e)}")
            raise
    
    async def store_findings(self, scan_id: str, findings: List[Dict]):
        """Store OSINT findings in MinIO"""
        try:
            # Convert findings to JSON and store
            findings_json = json.dumps(findings)
            findings_bytes = findings_json.encode('utf-8')
            findings_data = BytesIO(findings_bytes)
            
            object_name = f"scans/{scan_id}/findings.json"
            self.client.put_object(
                MINIO_BUCKET,
                object_name,
                findings_data,
                length=len(findings_bytes),
                content_type='application/json'
            )
            
            logger.info(f"Stored findings for scan {scan_id}")
            
        except Exception as e:
            logger.error(f"Failed to store findings: {str(e)}")
            raise
    
    async def get_findings(self, scan_id: str) -> List[Dict]:
        """Retrieve findings for a specific scan"""
        try:
            object_name = f"scans/{scan_id}/findings.json"
            data = self.client.get_object(MINIO_BUCKET, object_name)
            findings = json.loads(data.read().decode('utf-8'))
            return findings
            
        except Exception as e:
            logger.error(f"Failed to retrieve findings: {str(e)}")
            return []