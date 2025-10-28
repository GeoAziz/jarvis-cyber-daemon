from minio import Minio
from loguru import logger
import json
from io import BytesIO
from typing import Dict, List
import asyncio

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

    async def store_analysis(self, analysis_id: str, anomalies: List[Dict]):
        """Store analysis results in MinIO (async wrapper).

        The MinIO client is synchronous; keeping an async signature allows callers
        to await storage operations consistently.
        """
        try:
            # Convert anomalies to JSON and store
            analysis_json = json.dumps(anomalies)
            analysis_bytes = analysis_json.encode('utf-8')
            analysis_data = BytesIO(analysis_bytes)

            object_name = f"analysis/{analysis_id}/anomalies.json"
            # Run blocking put_object in a thread
            await asyncio.to_thread(
                self.client.put_object,
                MINIO_BUCKET,
                object_name,
                analysis_data,
                len(analysis_bytes),
                {'content_type': 'application/json'}
            )
            logger.info(f"Stored analysis {analysis_id}")

        except Exception as e:
            logger.error(f"Failed to store analysis: {str(e)}")
            raise

    async def get_analysis(self, analysis_id: str) -> List[Dict]:
        """Retrieve analysis results for a specific analysis"""
        try:
            object_name = f"analysis/{analysis_id}/anomalies.json"
            data = await asyncio.to_thread(self.client.get_object, MINIO_BUCKET, object_name)
            anomalies = json.loads(data.read().decode('utf-8'))
            return anomalies

        except Exception as e:
            logger.error(f"Failed to retrieve analysis: {str(e)}")
            return []