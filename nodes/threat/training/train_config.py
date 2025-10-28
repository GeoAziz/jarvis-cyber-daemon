from dataclasses import dataclass
from typing import Optional, List

@dataclass
class TrainingConfig:
    # Model configuration
    model_name: str = "ibm-research/CTI-BERT"  # Starting with CTI-BERT for security auditing
    model_type: str = "bert"
    num_labels: int = 5  # Adjust based on your security classification needs
    
    # Training hyperparameters
    batch_size: int = 1
    gradient_accumulation_steps: int = 16
    learning_rate: float = 2e-4
    num_epochs: int = 3
    warmup_ratio: float = 0.1
    weight_decay: float = 0.01
    
    # LoRA configuration
    lora_r: int = 4
    lora_alpha: int = 16
    lora_dropout: float = 0.05
    
    # Paths
    output_dir: str = "models/threat_detection/cti_bert"
    cache_dir: str = ".cache"
    
    # 4-bit quantization settings
    use_4bit: bool = True
    use_nested_quant: bool = True
    bnb_4bit_compute_dtype: str = "float16"
    bnb_4bit_quant_type: str = "nf4"
    
    # Training optimizations
    gradient_checkpointing: bool = True
    fp16: bool = True
    
    # Evaluation settings
    eval_steps: int = 100
    save_steps: int = 200
    logging_steps: int = 10
    
    # Early stopping
    early_stopping_patience: int = 3
    early_stopping_threshold: float = 0.01
    
    # Labels for security classification
    labels: List[str] = None

    def __post_init__(self):
        if self.labels is None:
            self.labels = [
                "normal",
                "suspicious",
                "malicious",
                "critical",
                "unknown"
            ]
            self.num_labels = len(self.labels)