# 🤖 ML Engineer Guide

## Role Overview
As an ML Engineer in the Super Jarvis project, you are responsible for:
- Managing and fine-tuning the Mistral-7B model
- Setting up and maintaining the training pipeline
- Model evaluation and validation
- Integration with other nodes
- Performance optimization

## Quick Start

### 1. Environment Setup
```bash
# 1. Clone the repository
git clone https://github.com/GeoAziz/jarvis-cyber-daemon.git
cd jarvis-cyber-daemon

# 2. Setup trainer node
./scripts/setup/setup_trainer_node.sh
```

### 2. Scripts You'll Use

#### Model Management (`/scripts/models/`)
1. **Initialize Models**
   ```bash
   ./scripts/models/init_models.sh
   ```
   - Downloads Mistral-7B
   - Sets up model registry
   - Configures quantization
   - Uploads to MinIO

2. **Trainer Node Setup**
   ```bash
   ./scripts/setup/setup_trainer_node.sh
   ```
   - Configures GPU environment
   - Sets up training pipeline
   - Initializes monitoring

## Model Architecture

### 1. Base Model
- **Model**: Mistral-7B
- **Storage**: MinIO (`models/mistral-7b/`)
- **Quantization**: 4-bit (default)
- **Deployment**: Distributed across nodes

### 2. Model Interface
```python
from shared.model_interface import ModelInterface

# Initialize model
model = ModelInterface("/path/to/model")
await model.load_model()

# Run inference
result = await model.analyze_text("input text")
```

## Training Pipeline

### 1. Data Preparation
```python
# Example training data format
{
    "text": "input text",
    "label": "classification",
    "metadata": {
        "source": "source_type",
        "timestamp": "2025-10-16T00:00:00Z"
    }
}
```

### 2. Training Configuration
- Batch size: 32 (configurable)
- Learning rate: 0.001
- Epochs: 10
- Gradient accumulation steps: 4
- Warmup steps: 100

### 3. Training Process
```bash
# Start training job
curl -X POST http://localhost:8004/model/train \
  -H "Content-Type: application/json" \
  -d '{
    "dataset_id": "your_dataset_id",
    "model_config": {
      "batch_size": 32,
      "learning_rate": 0.001,
      "num_epochs": 10
    }
  }'
```

## Model Deployment

### 1. Saving Models
- Models are saved to MinIO
- Version control through model registry
- Automatic metadata tracking

### 2. Deployment Process
```bash
# Deploy model
curl -X POST http://localhost:8004/model/{model_id}/deploy
```

### 3. Model Registry
```json
{
    "models": {
        "mistral-7b": {
            "base_model": "mistralai/Mistral-7B-v0.1",
            "path": "/models/Mistral-7B-v0.1",
            "quantization": "4bit",
            "created_at": "2025-10-16T00:00:00Z",
            "status": "base"
        }
    }
}
```

## Performance Optimization

### 1. GPU Utilization
- Monitor GPU memory usage
- Optimize batch sizes
- Use gradient accumulation

### 2. Inference Optimization
- 4-bit quantization
- Batch inference when possible
- Cache frequent requests

### 3. Memory Management
- Clear cache between batches
- Monitor memory leaks
- Use appropriate precision

## Model Evaluation

### 1. Metrics
- Training loss
- Validation loss
- Inference time
- Memory usage

### 2. Validation Process
```bash
# Validate model
curl -X POST http://localhost:8004/model/{model_id}/validate \
  -H "Content-Type: application/json" \
  -d '{
    "validation_data": {
      "dataset_id": "validation_set_id"
    }
  }'
```

### 3. Monitoring
- Track training progress
- Monitor model performance
- Log inference results

## Integration Points

### 1. Threat Node
- Threat classification
- Anomaly detection
- Pattern recognition

### 2. Data Node
- Dataset analysis
- Feature extraction
- Data quality assessment

### 3. OSINT Node
- Text analysis
- Source classification
- Content evaluation

## Troubleshooting Guide

### 1. Training Issues
- Check GPU allocation
- Verify data pipeline
- Monitor loss curves

### 2. Inference Issues
- Check model loading
- Verify input format
- Monitor response times

### 3. Integration Issues
- Check API endpoints
- Verify model paths
- Monitor service logs

## Best Practices

### 1. Model Management
- Version control models
- Document changes
- Regular evaluation
- Backup model artifacts

### 2. Training
- Start with small datasets
- Validate data quality
- Monitor resources
- Log experiments

### 3. Deployment
- Test before deployment
- Gradual rollout
- Monitor performance
- Have rollback plan

## Daily Operations

### 1. Morning Checks
- Verify model status
- Check training jobs
- Monitor resources

### 2. Maintenance
- Update model registry
- Clean old checkpoints
- Optimize storage

### 3. Monitoring
- Check training metrics
- Verify inference times
- Monitor GPU usage

## Security Considerations

### 1. Model Security
- Secure model storage
- Access control
- Input validation

### 2. Data Security
- Encrypt sensitive data
- Secure transfer
- Access logging

### 3. API Security
- Authentication
- Rate limiting
- Input sanitization