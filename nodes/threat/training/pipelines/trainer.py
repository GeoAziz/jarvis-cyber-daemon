"""
Training pipeline for security models using collected threat intelligence.
"""
import logging
from pathlib import Path
from typing import Dict, List, Optional, Union
import torch
from torch.utils.data import DataLoader, Dataset
import pandas as pd
import numpy as np
from transformers import (
    AutoTokenizer, AutoModelForSequenceClassification,
    TrainingArguments, Trainer, DataCollatorWithPadding
)
from peft import (
    LoraConfig, get_peft_model, prepare_model_for_kbit_training,
    TaskType
)
import evaluate
from dataclasses import dataclass
import json

@dataclass
class SecurityDataset(Dataset):
    """Dataset for security-related text classification"""
    texts: List[str]
    labels: List[int]
    tokenizer: AutoTokenizer
    max_length: int = 512

    def __len__(self):
        return len(self.texts)

    def __getitem__(self, idx):
        text = str(self.texts[idx])
        encoding = self.tokenizer(
            text,
            truncation=True,
            max_length=self.max_length,
            padding='max_length',
            return_tensors='pt'
        )
        
        return {
            'input_ids': encoding['input_ids'].flatten(),
            'attention_mask': encoding['attention_mask'].flatten(),
            'labels': torch.tensor(self.labels[idx], dtype=torch.long)
        }

class SecurityModelTrainer:
    def __init__(self, config_path: str):
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config(config_path)
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.metrics = evaluate.combine([
            evaluate.load('accuracy'),
            evaluate.load('f1'),
            evaluate.load('precision'),
            evaluate.load('recall')
        ])

    def setup_model(self, task_type: str):
        """Initialize model with appropriate configuration."""
        model_config = self.config['models'][task_type]
        
        # Load tokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(model_config['model_name'])
        
        # Configure 4-bit quantization for memory efficiency
        bnb_config = self._get_bnb_config()
        
        # Load base model with quantization
        self.model = AutoModelForSequenceClassification.from_pretrained(
            model_config['model_name'],
            num_labels=model_config['num_labels'],
            quantization_config=bnb_config,
            device_map='auto'
        )
        
        # Prepare model for k-bit training
        self.model = prepare_model_for_kbit_training(self.model)
        
        # Add LoRA adapters
        lora_config = self._get_lora_config(task_type)
        self.model = get_peft_model(self.model, lora_config)
        
        self.logger.info(f"Model setup complete for {task_type}")

    def prepare_datasets(self, data_dir: Path, task_type: str) -> Dict[str, SecurityDataset]:
        """Prepare datasets for training."""
        datasets = {}
        
        for split in ['train', 'validation', 'test']:
            df = pd.read_parquet(data_dir / task_type / f"{split}.parquet")
            
            datasets[split] = SecurityDataset(
                texts=df['text'].tolist(),
                labels=df['label_id'].tolist(),
                tokenizer=self.tokenizer
            )
            
        self.logger.info(f"Prepared datasets for {task_type}")
        return datasets

    def train(self, 
              datasets: Dict[str, SecurityDataset],
              task_type: str,
              output_dir: Path):
        """Train the model."""
        training_args = self._get_training_args(task_type, output_dir)
        
        trainer = Trainer(
            model=self.model,
            args=training_args,
            train_dataset=datasets['train'],
            eval_dataset=datasets['validation'],
            tokenizer=self.tokenizer,
            data_collator=DataCollatorWithPadding(self.tokenizer),
            compute_metrics=self._compute_metrics
        )
        
        # Train the model
        self.logger.info("Starting training...")
        trainer.train()
        
        # Evaluate on test set
        self.logger.info("Evaluating on test set...")
        metrics = trainer.evaluate(datasets['test'])
        
        # Save metrics
        metrics_path = output_dir / f"{task_type}_metrics.json"
        with open(metrics_path, 'w') as f:
            json.dump(metrics, f, indent=2)
            
        self.logger.info(f"Training complete. Metrics saved to {metrics_path}")
        
        # Save model
        trainer.save_model(output_dir / task_type)
        self.logger.info(f"Model saved to {output_dir / task_type}")

    def _get_bnb_config(self):
        """Get bitsandbytes configuration for 4-bit quantization."""
        return {
            'load_in_4bit': True,
            'bnb_4bit_quant_type': 'nf4',
            'bnb_4bit_compute_dtype': torch.float16,
            'bnb_4bit_use_double_quant': True
        }

    def _get_lora_config(self, task_type: str) -> LoraConfig:
        """Get LoRA configuration for the specified task."""
        lora_config = self.config['lora'][task_type]
        return LoraConfig(
            r=lora_config.get('r', 8),
            lora_alpha=lora_config.get('alpha', 32),
            lora_dropout=lora_config.get('dropout', 0.1),
            bias='none',
            task_type=TaskType.SEQ_CLS,
            target_modules=lora_config.get('target_modules', ['q_proj', 'v_proj'])
        )

    def _get_training_args(self, task_type: str, output_dir: Path) -> TrainingArguments:
        """Get training arguments."""
        training_config = self.config['training'][task_type]
        
        return TrainingArguments(
            output_dir=str(output_dir / f"{task_type}_checkpoints"),
            num_train_epochs=training_config.get('epochs', 3),
            per_device_train_batch_size=training_config.get('batch_size', 8),
            gradient_accumulation_steps=training_config.get('gradient_accumulation_steps', 4),
            learning_rate=training_config.get('learning_rate', 2e-4),
            fp16=True,
            logging_steps=50,
            evaluation_strategy='steps',
            eval_steps=100,
            save_strategy='steps',
            save_steps=100,
            load_best_model_at_end=True,
            metric_for_best_model='f1',
            greater_is_better=True
        )

    def _compute_metrics(self, eval_pred):
        """Compute evaluation metrics."""
        predictions, labels = eval_pred
        predictions = np.argmax(predictions, axis=1)
        
        return self.metrics.compute(predictions=predictions, references=labels)

    def _load_config(self, config_path: str) -> Dict:
        """Load training configuration."""
        with open(config_path) as f:
            return json.load(f)