import os
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer
from huggingface_hub import snapshot_download
from loguru import logger

class ModelManager:
    def __init__(self, model_dir):
        self.model_dir = model_dir
        os.makedirs(model_dir, exist_ok=True)
        
    async def download_base_model(self, model_name: str = "mistralai/Mistral-7B-v0.1"):
        """Download base model from HuggingFace"""
        try:
            logger.info(f"Downloading base model: {model_name}")
            model_path = os.path.join(self.model_dir, model_name.split('/')[-1])
            
            if not os.path.exists(model_path):
                # Download model files
                snapshot_download(
                    repo_id=model_name,
                    local_dir=model_path,
                    ignore_patterns=["*.safetensors", "*.bin"]  # Download only essential files
                )
                
            return model_path
            
        except Exception as e:
            logger.error(f"Error downloading model: {str(e)}")
            raise
    
    async def load_model(self, model_path: str):
        """Load model for training or inference"""
        try:
            device = "cuda" if torch.cuda.is_available() else "cpu"
            logger.info(f"Loading model on {device}")
            
            model = AutoModelForSequenceClassification.from_pretrained(model_path)
            tokenizer = AutoTokenizer.from_pretrained(model_path)
            
            model = model.to(device)
            return model, tokenizer
            
        except Exception as e:
            logger.error(f"Error loading model: {str(e)}")
            raise
    
    async def save_model(self, model, tokenizer, model_id: str):
        """Save trained model"""
        try:
            save_path = os.path.join(self.model_dir, model_id)
            os.makedirs(save_path, exist_ok=True)
            
            model.save_pretrained(save_path)
            tokenizer.save_pretrained(save_path)
            
            return save_path
            
        except Exception as e:
            logger.error(f"Error saving model: {str(e)}")
            raise