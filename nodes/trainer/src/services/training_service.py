import torch
from torch import nn
import torch.optim as optim
import numpy as np
from datetime import datetime
import uuid
from loguru import logger
from typing import Dict, List, Optional
import os
import json
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_linear_schedule_with_warmup,
    DataCollatorWithPadding
)
import pandas as pd
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Dataset

from config import (
    MODEL_DIR,
    DATASET_DIR,
    BATCH_SIZE,
    LEARNING_RATE,
    NUM_EPOCHS,
    MAX_LENGTH,
    WARMUP_STEPS,
    GRADIENT_ACCUMULATION_STEPS
)
from services.model_manager import ModelManager
from shared.model_interface import ModelInterface

class CustomDataset(Dataset):
    def __init__(self, encodings, labels=None):
        self.encodings = encodings
        self.labels = labels

    def __getitem__(self, idx):
        item = {key: torch.tensor(val[idx]) for key, val in self.encodings.items()}
        if self.labels is not None:
            item["labels"] = torch.tensor(self.labels[idx])
        return item

    def __len__(self):
        return len(self.encodings.input_ids)

class TrainingService:
    def __init__(self, storage_service, message_service):
        self.storage_service = storage_service
        self.message_service = message_service
        self.model_manager = ModelManager(MODEL_DIR)
        self.active_jobs = {}
        self.models = {}
        self.model_interface = None
        
        # Ensure directories exist
        os.makedirs(MODEL_DIR, exist_ok=True)
        os.makedirs(DATASET_DIR, exist_ok=True)
    
    async def create_training_job(self, model_config: Dict) -> str:
        """Create a new training job"""
        job_id = str(uuid.uuid4())
        
        self.active_jobs[job_id] = {
            "status": "created",
            "start_time": datetime.utcnow().isoformat(),
            "model_config": model_config,
            "metrics": {}
        }
        
        return job_id
    
    async def run_training_job(self, job_id: str):
        """Execute model training job"""
        try:
            job = self.active_jobs[job_id]
            config = job["model_config"]
            
            self.active_jobs[job_id]["status"] = "preparing"
            
            # Initialize model interface if not already done
            if not self.model_interface:
                self.model_interface = ModelInterface(MODEL_DIR)
            
            # Load base model and tokenizer
            model_name = config.get("base_model", "mistralai/Mistral-7B-v0.1")
            model = await self.model_interface.load_base_model(model_name)
            tokenizer = await self.model_interface.load_tokenizer(model_name)
            
            if not model or not tokenizer:
                raise Exception("Failed to load base model or tokenizer")
            
            # Load and prepare dataset
            dataset_id = config["dataset_id"]
            train_data, val_data = await self._prepare_dataset(dataset_id, tokenizer)
            
            # Setup training components
            self.active_jobs[job_id]["status"] = "training"
            
            # Initialize optimizer with weight decay
            no_decay = ["bias", "LayerNorm.weight"]
            optimizer_grouped_parameters = [
                {
                    "params": [p for n, p in model.named_parameters() 
                              if not any(nd in n for nd in no_decay)],
                    "weight_decay": 0.01,
                },
                {
                    "params": [p for n, p in model.named_parameters() 
                              if any(nd in n for nd in no_decay)],
                    "weight_decay": 0.0,
                },
            ]
            
            optimizer = optim.AdamW(optimizer_grouped_parameters, lr=LEARNING_RATE)
            
            # Create data collator for dynamic padding
            data_collator = DataCollatorWithPadding(tokenizer=tokenizer)
            
            # Create DataLoaders
            train_dataloader = DataLoader(
                train_data, 
                batch_size=BATCH_SIZE, 
                shuffle=True,
                collate_fn=data_collator
            )
            val_dataloader = DataLoader(
                val_data, 
                batch_size=BATCH_SIZE,
                collate_fn=data_collator
            )
            
            # Create learning rate scheduler
            num_training_steps = len(train_dataloader) * NUM_EPOCHS
            scheduler = get_linear_schedule_with_warmup(
                optimizer,
                num_warmup_steps=WARMUP_STEPS,
                num_training_steps=num_training_steps
            )
            
            # Training loop
            best_val_loss = float('inf')
            
            for epoch in range(NUM_EPOCHS):
                # Training phase
                model.train()
                total_train_loss = 0
                
                for step, batch in enumerate(train_dataloader):
                    # Move batch to device
                    batch = {k: v.to(model.device) for k, v in batch.items()}
                    
                    outputs = model(**batch)
                    loss = outputs.loss
                    
                    # Normalize loss for gradient accumulation
                    loss = loss / GRADIENT_ACCUMULATION_STEPS
                    loss.backward()
                    
                    total_train_loss += loss.item()
                    
                    # Gradient accumulation
                    if (step + 1) % GRADIENT_ACCUMULATION_STEPS == 0:
                        optimizer.step()
                        scheduler.step()
                        optimizer.zero_grad()
                
                avg_train_loss = total_train_loss / len(train_dataloader)
                
                # Validation phase
                model.eval()
                total_val_loss = 0
                
                with torch.no_grad():
                    for batch in val_dataloader:
                        batch = {k: v.to(model.device) for k, v in batch.items()}
                        outputs = model(**batch)
                        total_val_loss += outputs.loss.item()
                
                avg_val_loss = total_val_loss / len(val_dataloader)
                
                # Update metrics
                self.active_jobs[job_id]["metrics"][f"epoch_{epoch+1}"] = {
                    "train_loss": float(avg_train_loss),
                    "val_loss": float(avg_val_loss),
                    "learning_rate": scheduler.get_last_lr()[0],
                    "timestamp": datetime.utcnow().isoformat()
                }
                
                # Save best model
                if avg_val_loss < best_val_loss:
                    best_val_loss = avg_val_loss
                    model_id = str(uuid.uuid4())
                    model_path = os.path.join(MODEL_DIR, model_id)
                    model.save_pretrained(model_path)
                    tokenizer.save_pretrained(model_path)
                    
                    # Update best model info
                    self.active_jobs[job_id]["best_model"] = {
                        "model_id": model_id,
                        "val_loss": float(best_val_loss),
                        "epoch": epoch + 1
                    }
                
                # Notify progress
                await self.message_service.publish_training_progress(
                    job_id,
                    epoch + 1,
                    NUM_EPOCHS,
                    float(avg_train_loss),
                    float(avg_val_loss)
                )
            
            # Use best model for final save
            best_model_info = self.active_jobs[job_id]["best_model"]
            model_id = best_model_info["model_id"]
            
            # Update job status
            self.active_jobs[job_id].update({
                "status": "completed",
                "end_time": datetime.utcnow().isoformat(),
                "model_id": model_id,
                "final_metrics": {
                    "best_val_loss": float(best_val_loss),
                    "best_epoch": best_model_info["epoch"]
                }
            })
            
            # Store model info
            self.models[model_id] = {
                "model_id": model_id,
                "base_model": model_name,
                "training_job": job_id,
                "created_at": datetime.utcnow().isoformat(),
                "metrics": self.active_jobs[job_id]["metrics"],
                "final_metrics": self.active_jobs[job_id]["final_metrics"]
            }
            
            # Store in MinIO
            model_path = os.path.join(MODEL_DIR, model_id)
            await self.storage_service.store_model(model_id, model_path, self.models[model_id])
            
        except Exception as e:
            logger.error(f"Training job {job_id} failed: {str(e)}")
            self.active_jobs[job_id].update({
                "status": "failed",
                "error": str(e)
            })
    
    async def get_training_status(self, job_id: str) -> Dict:
        """Get the current status of a training job"""
        return self.active_jobs.get(job_id, {
            "status": "not_found",
            "error": "Training job not found"
        })
    
    async def get_model_info(self, model_id: str) -> Dict:
        """Get model metadata and metrics"""
        return self.models.get(model_id, {
            "status": "not_found",
            "error": "Model not found"
        })
    
    async def deploy_model(self, model_id: str) -> Dict:
        """Deploy a trained model"""
        try:
            if model_id not in self.models:
                return {"error": "Model not found"}
            
            # Load model and tokenizer
            model_path = os.path.join(MODEL_DIR, model_id)
            model = AutoModelForSequenceClassification.from_pretrained(model_path)
            
            # Update model status
            self.models[model_id]["status"] = "deployed"
            self.models[model_id]["deploy_time"] = datetime.utcnow().isoformat()
            
            # Notify deployment
            await self.message_service.publish_model_deployment(model_id)
            
            return {
                "status": "deployed",
                "model_id": model_id,
                "deploy_time": self.models[model_id]["deploy_time"]
            }
            
        except Exception as e:
            logger.error(f"Model deployment failed: {str(e)}")
            return {"error": str(e)}
    
    async def _prepare_dataset(self, dataset_id: str, tokenizer) -> tuple[CustomDataset, CustomDataset]:
        """Prepare dataset for training"""
        try:
            # Load dataset
            dataset_path = await self.storage_service.get_dataset_path(dataset_id)
            df = pd.read_csv(dataset_path)
            
            # Validate required columns
            if "text" not in df.columns or "label" not in df.columns:
                raise ValueError("Dataset must contain 'text' and 'label' columns")
            
            # Split dataset
            train_texts, val_texts, train_labels, val_labels = train_test_split(
                df["text"].tolist(),
                df["label"].tolist(),
                test_size=0.2,
                random_state=42
            )
            
            # Tokenize texts
            train_encodings = tokenizer(
                train_texts,
                truncation=True,
                padding=True,
                max_length=MAX_LENGTH
            )
            val_encodings = tokenizer(
                val_texts,
                truncation=True,
                padding=True,
                max_length=MAX_LENGTH
            )
            
            # Create datasets
            train_dataset = CustomDataset(train_encodings, train_labels)
            val_dataset = CustomDataset(val_encodings, val_labels)
            
            return train_dataset, val_dataset
            
        except Exception as e:
            logger.error(f"Failed to prepare dataset: {str(e)}")
            raise