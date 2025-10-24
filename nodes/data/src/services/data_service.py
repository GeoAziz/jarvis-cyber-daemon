import os
import pandas as pd
import dask.dataframe as dd
from datetime import datetime
import uuid
from loguru import logger
from typing import Dict, Optional, List
import json
import numpy as np

from config import DATA_DIR
from shared.model_interface import ModelInterface

class DataService:
    def __init__(self, storage_service, message_service):
        self.storage_service = storage_service
        self.message_service = message_service
        self.model = None
        self.processing_status = {}
        
        # Ensure data directory exists
        os.makedirs(DATA_DIR, exist_ok=True)
        
    async def initialize_model(self, model_dir: str):
        """Initialize the model for data analysis"""
        self.model = ModelInterface(model_dir)
        success = await self.model.load_model()
        if not success:
            logger.error("Failed to load model for data analysis")
            return False
        return True
    
    async def store_dataset(self, file) -> str:
        """Store uploaded dataset"""
        try:
            dataset_id = str(uuid.uuid4())
            file_path = os.path.join(DATA_DIR, f"{dataset_id}_{file.filename}")
            
            # Save file locally
            with open(file_path, "wb") as f:
                content = await file.read()
                f.write(content)
            
            # Store metadata
            metadata = {
                "dataset_id": dataset_id,
                "original_filename": file.filename,
                "upload_time": datetime.utcnow().isoformat(),
                "size": len(content),
                "status": "uploaded"
            }
            
            # Store in MinIO
            await self.storage_service.store_dataset(dataset_id, file_path, metadata)
            
            return dataset_id
            
        except Exception as e:
            logger.error(f"Error storing dataset: {str(e)}")
            raise
    
    async def get_dataset(self, dataset_id: str) -> Dict:
        """Get dataset metadata and preview"""
        try:
            metadata = await self.storage_service.get_dataset_metadata(dataset_id)
            if metadata:
                # Add processing status if available
                if dataset_id in self.processing_status:
                    metadata.update(self.processing_status[dataset_id])
            return metadata
            
        except Exception as e:
            logger.error(f"Error retrieving dataset: {str(e)}")
            return {"error": str(e)}
    
    async def process_dataset(self, dataset_id: str):
        """Process a dataset using Dask for parallel processing"""
        try:
            self.processing_status[dataset_id] = {
                "status": "processing",
                "start_time": datetime.utcnow().isoformat()
            }
            
            # Get dataset path
            dataset_path = await self.storage_service.get_dataset_path(dataset_id)
            
            # Read with Dask for large file handling
            df = dd.read_csv(dataset_path)
            
            # Basic processing
            stats = {
                "num_rows": len(df),
                "num_columns": len(df.columns),
                "columns": list(df.columns),
                "dtypes": {str(k): str(v) for k, v in df.dtypes.items()},
                "missing_values": {str(k): int(v) for k, v in df.isnull().sum().compute().items()}
            }
            
            # Model-based analysis if available
            if self.model:
                model_analysis = await self._analyze_dataset_content(df)
                if model_analysis:
                    stats["model_analysis"] = model_analysis
            
            # Store processing results
            self.processing_status[dataset_id].update({
                "status": "completed",
                "end_time": datetime.utcnow().isoformat(),
                "statistics": stats
            })
            
            # Store processed results
            await self.storage_service.store_processing_results(dataset_id, stats)
            
            # Notify other nodes
            await self.message_service.publish_processing_complete(dataset_id, stats)
            
        except Exception as e:
            logger.error(f"Error processing dataset: {str(e)}")
            self.processing_status[dataset_id].update({
                "status": "failed",
                "error": str(e)
            })
    
    async def get_processing_status(self, dataset_id: str) -> Dict:
        """Get the current processing status of a dataset"""
        return self.processing_status.get(dataset_id, {
            "status": "not_found",
            "error": "Dataset processing status not found"
        })
        
    async def _analyze_dataset_content(self, df: dd.DataFrame) -> Dict:
        """Perform deep analysis of dataset content using the model"""
        try:
            analysis_results = {
                "column_insights": {},
                "dataset_insights": {},
                "anomalies": [],
                "patterns": []
            }
            
            # Analyze text columns
            text_columns = [col for col, dtype in df.dtypes.items() if dtype == 'object']
            for column in text_columns:
                # Sample some values for analysis
                sample_values = df[column].sample(n=min(100, len(df))).compute()
                sample_text = " | ".join([str(v) for v in sample_values if pd.notna(v)])
                
                if sample_text:
                    column_analysis = await self.model.analyze_text(sample_text)
                    if column_analysis:
                        analysis_results["column_insights"][str(column)] = {
                            "content_type": column_analysis.get("classification", "unknown"),
                            "sensitivity_score": column_analysis.get("sensitivity_score", 0.0),
                            "quality_score": column_analysis.get("quality_score", 0.0),
                            "confidence": column_analysis.get("confidence", 0.0)
                        }
            
            # Analyze overall dataset patterns
            numeric_columns = [col for col, dtype in df.dtypes.items() if np.issubdtype(dtype, np.number)]
            if numeric_columns:
                stats_df = df[numeric_columns].describe().compute()
                stats_text = " | ".join([f"{col}: mean={stats_df[col]['mean']:.2f}, std={stats_df[col]['std']:.2f}" 
                                       for col in numeric_columns])
                pattern_analysis = await self.model.analyze_text(stats_text)
                
                if pattern_analysis:
                    analysis_results["dataset_insights"] = {
                        "pattern_type": pattern_analysis.get("pattern_type", "unknown"),
                        "complexity_score": pattern_analysis.get("complexity_score", 0.0),
                        "quality_assessment": pattern_analysis.get("quality_assessment", "unknown"),
                        "confidence": pattern_analysis.get("confidence", 0.0)
                    }
            
            return analysis_results
            
        except Exception as e:
            logger.error(f"Error in dataset content analysis: {str(e)}")
            return None