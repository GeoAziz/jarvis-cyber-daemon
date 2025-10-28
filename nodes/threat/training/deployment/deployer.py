"""
Model deployment and serving utilities.
"""
import logging
from pathlib import Path
from typing import Dict, List, Optional
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification
import onnx
import onnxruntime as ort
from optimum.onnxruntime import ORTModelForSequenceClassification
import json
import shutil
from datetime import datetime

class SecurityModelDeployer:
    def __init__(self, config_path: str):
        self.logger = logging.getLogger(__name__)
        self.config = self._load_config(config_path)
        
    def prepare_for_deployment(self, 
                             model_path: Path,
                             task_type: str,
                             optimization_level: str = 'medium') -> Path:
        """Prepare model for deployment with optimizations."""
        self.logger.info(f"Preparing {task_type} model for deployment")
        
        # Create deployment directory
        deploy_dir = model_path.parent / f"{task_type}_deployment_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        deploy_dir.mkdir(parents=True)
        
        # Export to ONNX format
        onnx_path = self._export_to_onnx(model_path, deploy_dir, task_type)
        
        # Optimize model
        optimized_path = self._optimize_model(onnx_path, optimization_level)
        
        # Create model package
        package_path = self._create_model_package(
            optimized_path, deploy_dir, task_type
        )
        
        return package_path
    
    def _export_to_onnx(self, model_path: Path, deploy_dir: Path, task_type: str) -> Path:
        """Export PyTorch model to ONNX format."""
        self.logger.info("Exporting to ONNX format")
        
        # Load model and tokenizer
        model = AutoModelForSequenceClassification.from_pretrained(model_path)
        tokenizer = AutoTokenizer.from_pretrained(model_path)
        
        # Convert to ONNX
        onnx_path = deploy_dir / "model.onnx"
        
        dummy_input = tokenizer(
            "This is a test input",
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=512
        )
        
        torch.onnx.export(
            model,
            (dummy_input['input_ids'], dummy_input['attention_mask']),
            onnx_path,
            input_names=['input_ids', 'attention_mask'],
            output_names=['logits'],
            dynamic_axes={
                'input_ids': {0: 'batch_size', 1: 'sequence'},
                'attention_mask': {0: 'batch_size', 1: 'sequence'},
                'logits': {0: 'batch_size'}
            },
            opset_version=12
        )
        
        # Save tokenizer
        tokenizer.save_pretrained(deploy_dir)
        
        return onnx_path
    
    def _optimize_model(self, onnx_path: Path, optimization_level: str) -> Path:
        """Optimize ONNX model for inference."""
        self.logger.info(f"Optimizing model with level: {optimization_level}")
        
        optimized_path = onnx_path.parent / "model_optimized.onnx"
        
        # Optimization configuration
        optimization_config = {
            'low': {
                'enable_transformers_specific_optimizations': True
            },
            'medium': {
                'enable_transformers_specific_optimizations': True,
                'enable_gelu_approximation': True,
                'enable_layer_norm_optimization': True
            },
            'high': {
                'enable_transformers_specific_optimizations': True,
                'enable_gelu_approximation': True,
                'enable_layer_norm_optimization': True,
                'enable_attention_optimization': True,
                'enable_skip_layer_norm_optimization': True
            }
        }
        
        # Load and optimize model
        model = ORTModelForSequenceClassification.from_pretrained(
            onnx_path.parent,
            file_name=onnx_path.name,
            optimization_config=optimization_config[optimization_level]
        )
        
        # Save optimized model
        model.save_pretrained(optimized_path.parent)
        
        return optimized_path
    
    def _create_model_package(self, model_path: Path, deploy_dir: Path, task_type: str) -> Path:
        """Create deployment package with model and metadata."""
        self.logger.info("Creating deployment package")
        
        # Create package directory
        package_dir = deploy_dir / "package"
        package_dir.mkdir(parents=True)
        
        # Copy model files
        shutil.copy2(model_path, package_dir / "model.onnx")
        
        # Copy tokenizer files
        for file in deploy_dir.glob("tokenizer*"):
            shutil.copy2(file, package_dir)
        
        # Create metadata
        metadata = {
            'task_type': task_type,
            'framework': 'onnx',
            'created_at': datetime.now().isoformat(),
            'model_config': self.config['models'][task_type],
            'deployment_config': self.config['deployment'][task_type]
        }
        
        with open(package_dir / "metadata.json", 'w') as f:
            json.dump(metadata, f, indent=2)
        
        # Create deployment config
        deploy_config = {
            'model_path': 'model.onnx',
            'tokenizer_path': '.',
            'max_length': 512,
            'num_labels': self.config['models'][task_type]['num_labels'],
            'optimization_level': self.config['deployment'][task_type]['optimization_level']
        }
        
        with open(package_dir / "config.json", 'w') as f:
            json.dump(deploy_config, f, indent=2)
        
        # Create archive
        archive_path = deploy_dir / f"{task_type}_model_package.tar.gz"
        shutil.make_archive(
            str(archive_path.with_suffix('')),
            'gztar',
            package_dir
        )
        
        return archive_path
    
    def validate_deployment(self, package_path: Path) -> bool:
        """Validate deployed model package."""
        self.logger.info("Validating deployment package")
        
        try:
            # Extract package
            import tempfile
            with tempfile.TemporaryDirectory() as tmp_dir:
                shutil.unpack_archive(package_path, tmp_dir)
                
                # Load and validate model
                onnx_model = onnx.load(Path(tmp_dir) / "package" / "model.onnx")
                onnx.checker.check_model(onnx_model)
                
                # Test inference
                ort_session = ort.InferenceSession(
                    str(Path(tmp_dir) / "package" / "model.onnx")
                )
                
                # Load tokenizer
                tokenizer = AutoTokenizer.from_pretrained(Path(tmp_dir) / "package")
                
                # Run test inference
                test_input = "This is a test input"
                inputs = tokenizer(
                    test_input,
                    return_tensors="np",
                    padding=True,
                    truncation=True
                )
                
                ort_inputs = {
                    'input_ids': inputs['input_ids'],
                    'attention_mask': inputs['attention_mask']
                }
                
                _ = ort_session.run(None, ort_inputs)
                
                self.logger.info("Deployment package validated successfully")
                return True
                
        except Exception as e:
            self.logger.error(f"Deployment validation failed: {str(e)}")
            return False
    
    def _load_config(self, config_path: str) -> Dict:
        """Load deployment configuration."""
        with open(config_path) as f:
            return json.load(f)