import torch
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    BitsAndBytesConfig,
    TrainingArguments
)
from peft import (
    LoraConfig,
    get_peft_model,
    prepare_model_for_kbit_training,
    TaskType
)
from datasets import Dataset
import logging
from typing import Optional, Dict, Any
from .train_config import TrainingConfig

logger = logging.getLogger(__name__)

class SecurityModelTrainer:
    def __init__(self, config: TrainingConfig):
        self.config = config
        self.model = None
        self.tokenizer = None
        self.training_args = None
        
    def setup_model(self):
        """Initialize the model with 4-bit quantization and LoRA"""
        try:
            # 4-bit quantization configuration
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=self.config.use_4bit,
                bnb_4bit_use_double_quant=self.config.use_nested_quant,
                bnb_4bit_quant_type=self.config.bnb_4bit_quant_type,
                bnb_4bit_compute_dtype=getattr(torch, self.config.bnb_4bit_compute_dtype)
            )
            
            # Load base model with quantization
            self.model = AutoModelForSequenceClassification.from_pretrained(
                self.config.model_name,
                quantization_config=bnb_config,
                num_labels=self.config.num_labels,
                trust_remote_code=True,
                device_map="auto"
            )
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.config.model_name,
                trust_remote_code=True
            )
            
            # Prepare model for k-bit training
            self.model = prepare_model_for_kbit_training(self.model)
            
            # Configure LoRA
            lora_config = LoraConfig(
                r=self.config.lora_r,
                lora_alpha=self.config.lora_alpha,
                target_modules=["query", "key", "value"],
                lora_dropout=self.config.lora_dropout,
                bias="none",
                task_type=TaskType.SEQ_CLS
            )
            
            # Apply LoRA
            self.model = get_peft_model(self.model, lora_config)
            
            # Enable gradient checkpointing
            if self.config.gradient_checkpointing:
                self.model.gradient_checkpointing_enable()
            
            logger.info("Model setup completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error setting up model: {str(e)}")
            return False
    
    def setup_training_args(self):
        """Configure training arguments"""
        self.training_args = TrainingArguments(
            output_dir=self.config.output_dir,
            per_device_train_batch_size=self.config.batch_size,
            gradient_accumulation_steps=self.config.gradient_accumulation_steps,
            learning_rate=self.config.learning_rate,
            num_train_epochs=self.config.num_epochs,
            fp16=self.config.fp16,
            logging_steps=self.config.logging_steps,
            save_steps=self.config.save_steps,
            eval_steps=self.config.eval_steps,
            evaluation_strategy="steps",
            save_strategy="steps",
            load_best_model_at_end=True,
            warmup_ratio=self.config.warmup_ratio,
            weight_decay=self.config.weight_decay,
            report_to="tensorboard"
        )
    
    def preprocess_data(self, dataset: Dataset) -> Dataset:
        """Preprocess the dataset for training"""
        def tokenize_function(examples):
            return self.tokenizer(
                examples["text"],
                padding="max_length",
                truncation=True,
                max_length=512
            )
        
        # Tokenize the dataset
        tokenized_dataset = dataset.map(
            tokenize_function,
            batched=True,
            remove_columns=dataset.column_names
        )
        
        return tokenized_dataset
    
    def compute_metrics(self, pred):
        """Compute training metrics"""
        labels = pred.label_ids
        preds = pred.predictions.argmax(-1)
        
        # Calculate accuracy
        accuracy = (preds == labels).mean()
        
        # Calculate per-class metrics
        metrics = {
            "accuracy": accuracy,
            "labels": self.config.labels
        }
        
        return metrics
    
    def train(self, train_dataset: Dataset, eval_dataset: Optional[Dataset] = None):
        """Train the model"""
        try:
            # Setup if not already done
            if self.model is None:
                self.setup_model()
            if self.training_args is None:
                self.setup_training_args()
            
            # Preprocess datasets
            train_dataset = self.preprocess_data(train_dataset)
            if eval_dataset:
                eval_dataset = self.preprocess_data(eval_dataset)
            
            # Initialize trainer
            trainer = Trainer(
                model=self.model,
                args=self.training_args,
                train_dataset=train_dataset,
                eval_dataset=eval_dataset,
                compute_metrics=self.compute_metrics,
            )
            
            # Start training
            logger.info("Starting training...")
            trainer.train()
            
            # Save the final model
            trainer.save_model(self.config.output_dir)
            logger.info(f"Model saved to {self.config.output_dir}")
            
            return True
            
        except Exception as e:
            logger.error(f"Error during training: {str(e)}")
            return False
    
    def save_model(self, output_dir: Optional[str] = None):
        """Save the model"""
        save_dir = output_dir or self.config.output_dir
        try:
            self.model.save_pretrained(save_dir)
            self.tokenizer.save_pretrained(save_dir)
            logger.info(f"Model saved successfully to {save_dir}")
            return True
        except Exception as e:
            logger.error(f"Error saving model: {str(e)}")
            return False