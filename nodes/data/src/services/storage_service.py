from minio import Minio
from loguru import logger
import json
from io import BytesIO
import os
from typing import Dict, Optional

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
    
    async def store_dataset(self, dataset_id: str, file_path: str, metadata: Dict):
        """Store dataset and metadata in MinIO"""
        try:
            # Store dataset file
            self.client.fput_object(
                MINIO_BUCKET,
                f"datasets/{dataset_id}/data",
                file_path
            )
            
            # Store metadata
            metadata_json = json.dumps(metadata)
            metadata_bytes = metadata_json.encode('utf-8')
            metadata_data = BytesIO(metadata_bytes)
            
            self.client.put_object(
                MINIO_BUCKET,
                f"datasets/{dataset_id}/metadata.json",
                metadata_data,
                length=len(metadata_bytes),
                content_type='application/json'
            )
            
            logger.info(f"Stored dataset {dataset_id}")
            
        except Exception as e:
            logger.error(f"Failed to store dataset: {str(e)}")
            raise
    
    async def get_dataset_metadata(self, dataset_id: str) -> Optional[Dict]:
        """Retrieve dataset metadata"""
        try:
            data = self.client.get_object(
                MINIO_BUCKET,
                f"datasets/{dataset_id}/metadata.json"
            )
            return json.loads(data.read().decode('utf-8'))
            
        except Exception as e:
            logger.error(f"Failed to retrieve dataset metadata: {str(e)}")
            return None
    
    async def get_dataset_path(self, dataset_id: str) -> str:
        """Get local path to dataset file"""
        try:
            file_path = f"datasets/{dataset_id}/data"
            local_path = os.path.join(os.environ.get("DATA_DIR", "/app/data"), dataset_id)
            
            # Download if not exists locally
            if not os.path.exists(local_path):
                self.client.fget_object(
                    MINIO_BUCKET,
                    file_path,
                    local_path
                )
            
            return local_path
            
        except Exception as e:
            logger.error(f"Failed to get dataset path: {str(e)}")
            raise
    
    async def store_processing_results(self, dataset_id: str, results: Dict):
        """Store dataset processing results"""
        try:
            results_json = json.dumps(results)
            results_bytes = results_json.encode('utf-8')
            results_data = BytesIO(results_bytes)
            
            self.client.put_object(
                MINIO_BUCKET,
                f"datasets/{dataset_id}/processing_results.json",
                results_data,
                length=len(results_bytes),
                content_type='application/json'
            )
            
            logger.info(f"Stored processing results for dataset {dataset_id}")
            
        except Exception as e:
            logger.error(f"Failed to store processing results: {str(e)}")
            raise