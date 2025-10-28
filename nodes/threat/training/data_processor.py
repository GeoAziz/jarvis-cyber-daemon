import logging
from typing import List, Dict, Any, Optional
from datasets import Dataset, DatasetDict
import pandas as pd
import json
from pathlib import Path

logger = logging.getLogger(__name__)

class SecurityDataProcessor:
    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir)
        self.label_map = {
            "normal": 0,
            "suspicious": 1,
            "malicious": 2,
            "critical": 3,
            "unknown": 4
        }
    
    def process_log_entry(self, entry: Dict[str, Any]) -> Dict[str, Any]:
        """Process a single log entry"""
        try:
            # Extract basic fields
            processed = {
                "text": entry.get("text", ""),
                "label": self.label_map.get(entry.get("label", "unknown"), 4),
                "severity": entry.get("severity", "low"),
            }
            
            # Add metadata if available
            if "metadata" in entry:
                processed["source"] = entry["metadata"].get("source", "unknown")
                processed["timestamp"] = entry["metadata"].get("timestamp", "")
            
            return processed
        except Exception as e:
            logger.error(f"Error processing log entry: {str(e)}")
            return None
    
    def load_json_logs(self, file_path: str) -> List[Dict[str, Any]]:
        """Load logs from JSON file"""
        try:
            with open(file_path, 'r') as f:
                logs = json.load(f)
            return logs
        except Exception as e:
            logger.error(f"Error loading JSON file {file_path}: {str(e)}")
            return []
    
    def create_dataset(self, 
                      logs: List[Dict[str, Any]], 
                      split_ratios: Optional[Dict[str, float]] = None) -> DatasetDict:
        """Create a dataset from processed logs"""
        if split_ratios is None:
            split_ratios = {"train": 0.8, "validation": 0.1, "test": 0.1}
        
        try:
            # Process all logs
            processed_logs = []
            for log in logs:
                processed = self.process_log_entry(log)
                if processed:
                    processed_logs.append(processed)
            
            # Convert to DataFrame
            df = pd.DataFrame(processed_logs)
            
            # Calculate split sizes
            total_size = len(df)
            train_size = int(total_size * split_ratios["train"])
            val_size = int(total_size * split_ratios["validation"])
            
            # Split the data
            train_df = df[:train_size]
            val_df = df[train_size:train_size + val_size]
            test_df = df[train_size + val_size:]
            
            # Create datasets
            dataset_dict = DatasetDict({
                "train": Dataset.from_pandas(train_df),
                "validation": Dataset.from_pandas(val_df),
                "test": Dataset.from_pandas(test_df)
            })
            
            return dataset_dict
            
        except Exception as e:
            logger.error(f"Error creating dataset: {str(e)}")
            return None
    
    def save_processed_dataset(self, dataset: DatasetDict, output_dir: str):
        """Save the processed dataset"""
        try:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            dataset.save_to_disk(str(output_path))
            logger.info(f"Dataset saved to {output_path}")
            return True
        except Exception as e:
            logger.error(f"Error saving dataset: {str(e)}")
            return False
    
    def load_processed_dataset(self, input_dir: str) -> Optional[DatasetDict]:
        """Load a processed dataset"""
        try:
            dataset = DatasetDict.load_from_disk(input_dir)
            logger.info(f"Dataset loaded from {input_dir}")
            return dataset
        except Exception as e:
            logger.error(f"Error loading dataset: {str(e)}")
            return None