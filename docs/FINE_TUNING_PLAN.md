# Fine-Tuning Plan for JARVIS Threat Detection - Phased Approach

## Implementation Strategy (Updated October 28, 2025)

### Hardware Context
- Current Hardware:
  - GPU: NVIDIA Quadro M1000M (2GB VRAM)
  - CPU: Intel i7-6820HQ (8 cores)
  - RAM: 16GB
  - Storage: ~1TB available

### Two-Phase Implementation

#### Phase 1: Local Hardware (Current)
Models feasible with 2GB VRAM:
1. `ibm-research/CTI-BERT` (Security Audit)
   - Size: ~110M parameters
   - Task: Classification & analysis
   - Memory with 4-bit: ~1.2GB VRAM

2. `ehsanaghaei/SecureBERT` (NLP Security)
   - Size: ~125M parameters
   - Task: Security text analysis
   - Memory with 4-bit: ~1.3GB VRAM

3. `microsoft/deberta-v3-small` (IAM tasks)
   - Size: ~66M parameters
   - Task: Policy analysis
   - Memory with 4-bit: ~0.8GB VRAM

#### Phase 2: Cloud Hardware (Future)
Models requiring cloud GPU:
1. `ZySec-AI/SecurityLLM`
   - Size: ~7B parameters
   - Requirements: 16GB+ VRAM
   - Cloud options: A100, V100

2. `meta/llama-2-7b`
   - Size: 7B parameters
   - Requirements: 16GB+ VRAM
   - Cloud options: A100, V100

### Why Axolotl?
1. **Production-Ready Framework**
   - Optimized for performance with Flash Attention, Xformers, and FSDP
   - Multi-GPU and multi-node training support
   - Quantization-aware training (QAT) capabilities
   - Built-in support for LoRA and QLoRA

2. **Security Model Compatibility**
   - Direct support for our target models:
     - ZySec-AI/SecurityLLM
     - Llama-2-7b
     - SecureBERT variants
   - Flexible architecture for custom security tasks

3. **Performance Features**
   - Flash Attention for faster training
   - 4-bit and 8-bit quantization
   - Gradient accumulation
   - Sequence parallelism for long contexts

## Setup and Configuration

### Infrastructure Readiness
1. **Model Interface** (✅ READY)
   - Location: `/nodes/threat/shared/model_interface.py`
   - Capabilities:
     - Supports both generation and classification tasks
     - 4-bit and 8-bit quantization support
     - Fallback behavior implemented
     - Test mode with DistilBERT support

2. **Training Service** (✅ READY)
   - Location: `/nodes/trainer/src/services/training_service.py`
   - Features:
     - Gradient accumulation
     - Learning rate scheduling with warmup
     - Model checkpointing
     - Progress monitoring
     - Validation metrics tracking
     - MinIO integration for model storage

### Target Models
1. Primary Candidates:
   - ZySec-AI/SecurityLLM (Cybersecurity-specialized)
   - meta/llama-2-7b (For fine-tuning on cyber logs)

2. Secondary Options:
   - ibm-research/CTI-BERT (For classification tasks)
   - ehsanaghaei/SecureBERT (For NLP security tasks)

## Missing Components

### 1. Dataset Requirements
- [ ] **Threat Logs Collection**
  - Network traffic patterns
  - Known attack signatures
  - Incident reports
  - Alert logs

- [ ] **Dataset Structure**
  - Input format requirements
  - Label categories
  - Validation split criteria

### 2. Evaluation Framework
- [ ] **Security-Specific Metrics**
  - False positive rate
  - False negative rate
  - Threat detection accuracy
  - Attack classification accuracy
  - Response time metrics

### 3. Domain-Specific Components
- [ ] **Preprocessing Pipeline**
  - Log normalization
  - Feature extraction
  - Security pattern recognition

## Next Steps

### Immediate Implementation Plan (Phase 1)

1. **Local Environment Setup**
   ```bash
   # Basic setup
   pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
   pip install transformers datasets peft evaluate
   
   # Memory optimization packages
   pip install bitsandbytes accelerate
   ```

2. **Memory-Optimized Training Setup**
   ```python
   from transformers import AutoModelForSequenceClassification, BitsAndBytesConfig
   from peft import LoraConfig, prepare_model_for_kbit_training
   
   # 4-bit quantization config
   bnb_config = BitsAndBytesConfig(
       load_in_4bit=True,
       bnb_4bit_quant_type="nf4",
       bnb_4bit_compute_dtype=torch.float16,
       bnb_4bit_use_double_quant=True
   )
   
   # Minimal LoRA config for 2GB VRAM
   lora_config = LoraConfig(
       r=4,                # Reduced rank
       lora_alpha=16,
       lora_dropout=0.05,
       bias="none",
       task_type="CAUSAL_LM"
   )
   ```

2. **Dataset Format (JSON)**
   ```json
   {
     "text": "Detected suspicious SSH login attempts from IP 192.168.1.100, 50 failed attempts in 5 minutes",
     "label": "potential_brute_force",
     "severity": "high",
     "metadata": {
       "source": "auth.log",
       "timestamp": "2025-10-28T10:15:00Z"
     }
   }
   ```

3. **Data Collection & Processing Pipeline**
   - Security Log Sources:
     - Authentication logs (SSH, admin portals)
     - Network traffic patterns (Wireshark/pcap)
     - IDS/IPS alerts
     - Firewall logs
     - System audit logs

   - Processing Steps:
     ```python
     def process_security_log(log_entry):
         return {
             "text": format_log_for_training(log_entry),
             "label": classify_threat_type(log_entry),
             "metadata": extract_metadata(log_entry)
         }
     ```

4. **Data Validation & Split**
   - Training: 80% of dataset
   - Validation: 10% of dataset
   - Test: 10% of dataset
   - Validation script to ensure data quality

### Phase 1 Implementation: Local Training

1. **Model Training Pipeline**
   ```python
   from transformers import TrainingArguments, Trainer
   
   def setup_model_for_task(task_name):
       models = {
           "security_audit": "ibm-research/CTI-BERT",
           "iam": "microsoft/deberta-v3-small",
           "nlp_security": "ehsanaghaei/SecureBERT"
       }
       
       # Load model with 4-bit quantization
       model = AutoModelForSequenceClassification.from_pretrained(
           models[task_name],
           quantization_config=bnb_config,
           device_map="auto"
       )
       model = prepare_model_for_kbit_training(model)
       return apply_lora(model, lora_config)
   
   # Training arguments optimized for 2GB VRAM
   training_args = TrainingArguments(
       output_dir=f"./results_{task_name}",
       per_device_train_batch_size=1,
       gradient_accumulation_steps=16,
       learning_rate=2e-4,
       fp16=True,
       gradient_checkpointing=True,
       max_steps=1000,
       logging_steps=10,
       save_steps=100,
       eval_steps=100,
   )
   
   # Fallback Model: Llama-2-7b
   base_model: meta-llama/Llama-2-7b-hf
   model_type: LlamaForCausalLM
   ```

2. **Training Method Selection**
   - QLoRA (Quantized LoRA)
     - Memory efficient
     - Maintains model quality
     - Faster training
   ```yaml
   adapter: lora
   lora_r: 8
   lora_alpha: 32
   lora_dropout: 0.05
   ```

3. **Performance Optimization**
   ```yaml
   # Speed optimizations
   use_flash_attention: true
   sequence_len: 2048
   sample_packing: true
   
   # Memory optimizations
   gradient_checkpointing: true
   gradient_accumulation_steps: 4
   ```

4. **Evaluation Metrics**
   - Security-specific metrics:
     ```python
     def evaluate_security_metrics(predictions, targets):
         return {
             "threat_detection_accuracy": compute_threat_accuracy(predictions, targets),
             "false_positive_rate": compute_fp_rate(predictions, targets),
             "false_negative_rate": compute_fn_rate(predictions, targets),
             "mean_response_time": compute_response_time(predictions),
             "attack_type_precision": compute_attack_precision(predictions, targets)
         }
     ```

### Phase 2 Planning: Cloud Training Setup

1. **Cloud Environment Preparation**
   ```bash
   # Example for Google Cloud with A100
   gcloud compute instances create training-instance \
       --machine-type=a2-highgpu-1g \
       --zone=us-central1-a \
       --boot-disk-size=200GB \
       --image-family=pytorch-latest-gpu
   
   # Start training with our config
   axolotl train config/finetune/axolotl-config.yml \
     --num_gpus 4 \
     --deepspeed deepspeed_configs/zero3.json
   ```

2. **Multi-GPU Training Setup**
   ```yaml
   # deepspeed_configs/zero3.json
   {
     "zero_optimization": {
       "stage": 3,
       "offload_optimizer": true,
       "offload_param": true
     },
     "fp16": {
       "enabled": true
     },
     "bf16": {
       "enabled": false
     }
   }
   ```

3. **Training Monitoring**
   - WandB Integration:
     ```yaml
     wandb:
       project: jarvis-threat-detection
       tags: ["security", "threat-detection"]
     ```
   - Metrics to Track:
     - Training/validation loss
     - Threat detection accuracy
     - False positive/negative rates
     - GPU utilization
     - Training throughput

4. **Checkpointing & Early Stopping**
   ```yaml
   save_steps: 200
   eval_steps: 100
   early_stopping:
     patience: 3
     threshold: 0.01
   ```

### Phase 4: Model Deployment & Integration

1. **Model Export & Quantization**
   ```python
   # Export LoRA weights
   from axolotl.utils.models import export_lora_weights
   
   export_lora_weights(
       base_model="ZySec-AI/SecurityLLM",
       lora_weights="models/threat_detection_lora",
       output_dir="models/merged_model",
       quantization="4bit"
   )
   ```

2. **Integration with JARVIS**
   ```python
   # Update ModelInterface for Axolotl compatibility
   class ModelInterface:
       async def load_model(self, model_path: str):
           config = AxolotlConfig.from_file(
               "config/finetune/axolotl-config.yml"
           )
           self.model = await load_axolotl_model(
               model_path, 
               config,
               device_map="auto"
           )
   ```

3. **A/B Testing Setup**
   - Canary deployment with traffic splitting
   - Automated performance comparison
   - Rollback triggers based on metrics

4. **Production Monitoring**
   ```yaml
   # Prometheus metrics
   metrics:
     - threat_detection_latency
     - false_positive_rate_prod
     - model_confidence_scores
     - resource_utilization
   
   # Grafana dashboards
   dashboards:
     - threat_detection_performance
     - model_metrics
     - resource_monitoring
   ```

## Technical Notes (Updated October 28, 2025)

### Implemented Model Architectures

1. **Threat Detection Model (CTI-BERT)**
```python
# Configuration:
- Base Model: ibm-research/CTI-BERT
- Parameters: ~110M
- Memory Usage (4-bit): ~1.2GB VRAM
- Tasks: Threat classification, anomaly detection
- Quantization: 4-bit with NF4
```

2. **Vulnerability Assessment Model (SecureBERT)**
```python
# Configuration:
- Base Model: ehsanaghaei/SecureBERT
- Parameters: ~125M
- Memory Usage (4-bit): ~1.3GB VRAM
- Tasks: Vulnerability analysis, severity assessment
- Quantization: 4-bit with NF4
```

3. **Incident Response Model (DeBERTa-v3-small)**
```python
# Configuration:
- Base Model: microsoft/deberta-v3-small
- Parameters: ~66M
- Memory Usage (4-bit): ~0.8GB VRAM
- Tasks: Incident classification, response recommendation
- Quantization: 4-bit with NF4
```

### Data Collection Infrastructure
```python
# Implemented Collectors:
- ThreatIntelCollector: Core threat feeds
- VendorIntelCollector: Vendor-specific data
- SpecializedIntelCollector: Domain-specific collection
- AsyncOrchestrator: Concurrent data gathering
```

### Training Pipeline Features
```python
# Core Features:
- 4-bit Quantization (bitsandbytes)
- LoRA fine-tuning
- Gradient Accumulation
- Mixed Precision Training
- Automatic Memory Optimization
- Progress Tracking & Metrics
```

### Deployment Features
```python
# Production Capabilities:
- ONNX Export & Optimization
- Model Packaging
- Validation Tools
- Performance Monitoring
- Error Analysis
- Fallback Mechanisms
```

## Resources Required

1. **Compute Requirements**
   - GPU with 16GB+ VRAM for full model
   - Storage for dataset (estimated 100GB+)
   - Memory for training (32GB+ recommended)

2. **Storage Requirements**
   - Dataset storage in MinIO
   - Model checkpoint storage
   - Evaluation results storage

3. **Monitoring Requirements**
   - Grafana dashboards
   - Prometheus metrics
   - Log aggregation

## Implementation Timeline with Axolotl

1. **Environment Setup & Data Preparation**: 1-2 weeks
   - Axolotl installation and testing
   - Dataset collection and formatting
   - Configuration setup and validation

2. **Initial Fine-tuning**: 1-2 weeks
   - Base model selection
   - LoRA configuration
   - Training runs and hyperparameter tuning

3. **Optimization & Evaluation**: 1-2 weeks
   - Performance optimization
   - Security metrics implementation
   - Model evaluation and validation

4. **Production Integration**: 1-2 weeks
   - Model export and quantization
   - JARVIS integration
   - A/B testing setup

Total Estimated Time: 4-8 weeks (40% faster with Axolotl)

## Performance Expectations

### Phase 1 (Local Hardware)
1. **Training Metrics**
   - Batch Size: 1 with gradient accumulation
   - Training Time: 2-4 hours per model
   - Memory Usage: ~1.8GB VRAM peak
   - Expected Accuracy: 85-90% on specific tasks

2. **Model Performance**
   - CTI-BERT: Strong on security audit tasks
   - SecureBERT: Good for NLP security analysis
   - DeBERTa-small: Efficient for IAM tasks

### Phase 2 (Cloud Hardware)
1. **Training Capabilities**
   - Full-scale model training
   - Larger batch sizes (32+)
   - Faster training cycles
   - Multi-GPU support

2. **Resource Requirements**
   - GPU: NVIDIA A100 (preferred) or RTX 4090
   - VRAM: 24GB minimum (with 4-bit quantization)
   - Storage: 100GB for datasets and checkpoints

3. **Expected Metrics**
   - Threat Detection Accuracy: >90%
   - False Positive Rate: <5%
   - Inference Latency: <100ms
   - Model Size: ~4GB (quantized)

## Implementation Roadmap

### Phase 1: Local Development (Current Hardware)
1. **Week 1-2: Initial Setup**
   - Set up development environment
   - Prepare CTI-BERT for security auditing
   - Create basic dataset pipeline

2. **Week 3-4: First Model Training**
   - Train CTI-BERT with minimal dataset
   - Validate memory usage and performance
   - Optimize training parameters

3. **Week 5-6: Expand to Other Models**
   - Add SecureBERT for NLP tasks
   - Implement IAM model with DeBERTa
   - Create model switching logic

4. **Week 7-8: Integration & Testing**
   - Integrate with existing systems
   - Implement fallback mechanisms
   - Performance testing and optimization

### Phase 2: Cloud Scale-up (Future)
1. **Preparation**
   - Cloud infrastructure setup
   - Data pipeline scaling
   - Security configurations

2. **Migration**
   - Move training to cloud
   - Scale up model sizes
   - Implement distributed training

3. **Integration**
   - Merge cloud and local systems
   - Set up model serving
   - Performance monitoring

## Current Progress Tracking (Updated October 28, 2025)

### Completed Components ✅

1. **Data Collection Infrastructure**
   - [x] Comprehensive threat intel collectors
   - [x] Vendor-specific collectors (MSRC, VirusTotal, Mandiant, CrowdStrike)
   - [x] Specialized security collectors
   - [x] Async data collection with error handling
   - [x] Multi-source integration framework

2. **Data Processing Pipeline**
   - [x] Validation schemas using Pydantic
   - [x] Data transformation logic
   - [x] Training data preparation
   - [x] Data quality checks
   - [x] Automatic dataset splitting

3. **Model Selection & Configuration**
   - [x] CTI-BERT for threat detection (~110M parameters)
   - [x] SecureBERT for vulnerability assessment (~125M parameters)
   - [x] DeBERTa-v3-small for incident response (~66M parameters)
   - [x] Memory optimization configurations
   - [x] 4-bit quantization setup

4. **Training Pipeline**
   - [x] Memory-efficient training implementation
   - [x] LoRA fine-tuning support
   - [x] Gradient accumulation
   - [x] Multi-task training support
   - [x] Progress tracking and metrics

5. **Evaluation Framework**
   - [x] Comprehensive metrics implementation
   - [x] Visualization tools
   - [x] Error analysis system
   - [x] Performance validation

6. **Deployment System**
   - [x] ONNX optimization
   - [x] Model packaging
   - [x] Validation tools
   - [x] Deployment configuration

### Pending Tasks 🚀

1. **Data Collection & Processing**
   - [ ] Execute initial data collection from sources
   - [ ] Process and validate collected data
   - [ ] Create training/validation/test splits
   - [ ] Verify data quality and balance

2. **Model Training**
   - [ ] Initial training runs for all models
   - [ ] Hyperparameter optimization
   - [ ] Performance validation
   - [ ] Error analysis and improvements

3. **Production Integration**
   - [ ] Integration testing
   - [ ] Performance monitoring setup
   - [ ] Fallback mechanisms
   - [ ] Production deployment procedures

### Next Steps

1. **Immediate Actions**
   - Begin data collection process
   - Validate data quality
   - Start initial training runs
   - Monitor memory usage and performance

2. **Short-term Goals**
   - Complete first training iteration
   - Evaluate model performance
   - Optimize based on results
   - Prepare for production deployment

3. **Medium-term Goals**
   - Scale to full dataset
   - Implement continuous training
   - Deploy to production
   - Monitor real-world performance

## Contact & Resources

- Repository: jarvis-cyber-daemon
- Branch: main
- Key Files:
  - `/nodes/threat/shared/model_interface.py`
  - `/nodes/trainer/src/services/training_service.py`
  - `/docs/FINE_TUNING_PLAN.md` (this document)