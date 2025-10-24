from minio import Minio
from loguru import logger
import json
import os
from io import BytesIO
from typing import Dict, Optional
import shutil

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
    
    async def store_model(self, model_id: str, model_path: str, metadata: Dict):
        """Store model files and metadata in MinIO"""
        try:
            # Create a zip archive of the model directory
            zip_path = f"{model_path}.zip"
            shutil.make_archive(model_path, 'zip', model_path)
            
            # Upload model files
            self.client.fput_object(
                MINIO_BUCKET,
                f"models/{model_id}/model.zip",
                zip_path
            )
            
            # Store metadata
            metadata_json = json.dumps(metadata)
            metadata_bytes = metadata_json.encode('utf-8')
            metadata_data = BytesIO(metadata_bytes)
            
            self.client.put_object(
                MINIO_BUCKET,
                f"models/{model_id}/metadata.json",
                metadata_data,
                length=len(metadata_bytes),
                content_type='application/json'
            )
            
            # Clean up zip file
            os.remove(zip_path)
            
            logger.info(f"Stored model {model_id}")
            
        except Exception as e:
            logger.error(f"Failed to store model: {str(e)}")
            raise
    
    async def get_model_path(self, model_id: str) -> Optional[str]:
        """Get path to model files"""
        try:
            model_path = os.path.join(os.environ.get("MODEL_DIR", "/app/models"), model_id)
            zip_path = f"{model_path}.zip"
            
            # Download if not exists locally
            if not os.path.exists(model_path):
                self.client.fget_object(
                    MINIO_BUCKET,
                    f"models/{model_id}/model.zip",
                    zip_path
                )
                shutil.unpack_archive(zip_path, model_path, 'zip')
                os.remove(zip_path)
            
            return model_path
            
        except Exception as e:
            logger.error(f"Failed to get model path: {str(e)}")
            return None
    
    async def get_dataset_path(self, dataset_id: str) -> str:
        """Get path to dataset file"""
        try:
            dataset_path = os.path.join(os.environ.get("DATASET_DIR", "/app/data"), dataset_id)
            
            # Download if not exists locally
            if not os.path.exists(dataset_path):
                self.client.fget_object(
                    MINIO_BUCKET,
                    f"datasets/{dataset_id}/data",
                    dataset_path
                )
            
            return dataset_path
            
        except Exception as e:
            logger.error(f"Failed to get dataset path: {str(e)}")
            raise