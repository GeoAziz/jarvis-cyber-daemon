"""
Comprehensive evaluation suite for security models.
"""
import logging
from pathlib import Path
from typing import Dict, List, Optional
import torch
import pandas as pd
import numpy as np
from sklearn.metrics import (
    confusion_matrix, classification_report,
    roc_curve, auc, precision_recall_curve
)
import matplotlib.pyplot as plt
import seaborn as sns
from transformers import AutoTokenizer
import json
from datetime import datetime

class SecurityModelEvaluator:
    def __init__(self, model_path: Path, config_path: str):
        self.logger = logging.getLogger(__name__)
        self.model_path = Path(model_path)
        self.config = self._load_config(config_path)
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
    def evaluate_model(self, test_data: pd.DataFrame, task_type: str) -> Dict:
        """Comprehensive model evaluation."""
        self.logger.info(f"Starting evaluation for {task_type}")
        
        # Load model and tokenizer
        model, tokenizer = self._load_model(task_type)
        
        # Get predictions
        predictions, probabilities = self._get_predictions(model, tokenizer, test_data['text'].tolist())
        true_labels = test_data['label_id'].tolist()
        
        # Calculate metrics
        metrics = self._calculate_metrics(true_labels, predictions, probabilities)
        
        # Generate visualizations
        self._generate_visualizations(true_labels, predictions, probabilities, task_type)
        
        # Error analysis
        error_analysis = self._perform_error_analysis(
            test_data, predictions, probabilities, true_labels
        )
        
        # Combine results
        evaluation_results = {
            'metrics': metrics,
            'error_analysis': error_analysis,
            'timestamp': datetime.now().isoformat()
        }
        
        # Save results
        self._save_results(evaluation_results, task_type)
        
        return evaluation_results
    
    def _load_model(self, task_type: str):
        """Load model and tokenizer for evaluation."""
        model_config = self.config['models'][task_type]
        
        tokenizer = AutoTokenizer.from_pretrained(self.model_path / task_type)
        model = torch.load(self.model_path / task_type / 'pytorch_model.bin')
        model.to(self.device)
        model.eval()
        
        return model, tokenizer
    
    def _get_predictions(self, model, tokenizer, texts: List[str]):
        """Get model predictions and probabilities."""
        predictions = []
        probabilities = []
        
        with torch.no_grad():
            for text in texts:
                inputs = tokenizer(
                    text,
                    truncation=True,
                    max_length=512,
                    return_tensors='pt'
                ).to(self.device)
                
                outputs = model(**inputs)
                probs = torch.softmax(outputs.logits, dim=1)
                pred = torch.argmax(probs, dim=1)
                
                predictions.append(pred.item())
                probabilities.append(probs.cpu().numpy()[0])
        
        return predictions, np.array(probabilities)
    
    def _calculate_metrics(self, true_labels, predictions, probabilities):
        """Calculate comprehensive evaluation metrics."""
        metrics = {
            'classification_report': classification_report(
                true_labels, predictions, output_dict=True
            ),
            'confusion_matrix': confusion_matrix(
                true_labels, predictions
            ).tolist()
        }
        
        # Calculate ROC and PR curves for each class
        n_classes = probabilities.shape[1]
        for i in range(n_classes):
            # ROC curve
            fpr, tpr, _ = roc_curve(
                [1 if l == i else 0 for l in true_labels],
                probabilities[:, i]
            )
            metrics[f'class_{i}_roc_auc'] = auc(fpr, tpr)
            
            # PR curve
            precision, recall, _ = precision_recall_curve(
                [1 if l == i else 0 for l in true_labels],
                probabilities[:, i]
            )
            metrics[f'class_{i}_pr_auc'] = auc(recall, precision)
        
        return metrics
    
    def _generate_visualizations(self, true_labels, predictions, probabilities, task_type):
        """Generate evaluation visualizations."""
        output_dir = self.model_path / task_type / 'evaluation'
        output_dir.mkdir(exist_ok=True)
        
        # Confusion Matrix
        plt.figure(figsize=(10, 8))
        cm = confusion_matrix(true_labels, predictions)
        sns.heatmap(cm, annot=True, fmt='d', cmap='Blues')
        plt.title(f'Confusion Matrix - {task_type}')
        plt.savefig(output_dir / 'confusion_matrix.png')
        plt.close()
        
        # ROC Curves
        plt.figure(figsize=(10, 8))
        n_classes = probabilities.shape[1]
        for i in range(n_classes):
            fpr, tpr, _ = roc_curve(
                [1 if l == i else 0 for l in true_labels],
                probabilities[:, i]
            )
            plt.plot(fpr, tpr, label=f'Class {i}')
        plt.plot([0, 1], [0, 1], 'k--')
        plt.xlabel('False Positive Rate')
        plt.ylabel('True Positive Rate')
        plt.title(f'ROC Curves - {task_type}')
        plt.legend()
        plt.savefig(output_dir / 'roc_curves.png')
        plt.close()
        
        # Prediction Confidence Distribution
        plt.figure(figsize=(10, 8))
        sns.histplot(np.max(probabilities, axis=1), bins=50)
        plt.title(f'Prediction Confidence Distribution - {task_type}')
        plt.xlabel('Confidence')
        plt.ylabel('Count')
        plt.savefig(output_dir / 'confidence_distribution.png')
        plt.close()
    
    def _perform_error_analysis(self, test_data, predictions, probabilities, true_labels):
        """Perform detailed error analysis."""
        errors = []
        for idx, (text, pred, true, probs) in enumerate(zip(
            test_data['text'], predictions, true_labels, probabilities
        )):
            if pred != true:
                errors.append({
                    'text': text,
                    'predicted': pred,
                    'true': true,
                    'confidence': float(probs[pred]),
                    'all_probabilities': probs.tolist()
                })
        
        # Analyze error patterns
        error_analysis = {
            'total_errors': len(errors),
            'error_rate': len(errors) / len(predictions),
            'high_confidence_errors': len([
                e for e in errors 
                if e['confidence'] > 0.9
            ]),
            'error_examples': errors[:10]  # Save first 10 examples
        }
        
        return error_analysis
    
    def _save_results(self, results: Dict, task_type: str):
        """Save evaluation results."""
        output_dir = self.model_path / task_type / 'evaluation'
        output_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = output_dir / f'evaluation_results_{timestamp}.json'
        
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)
            
        self.logger.info(f"Evaluation results saved to {output_file}")
    
    def _load_config(self, config_path: str) -> Dict:
        """Load evaluation configuration."""
        with open(config_path) as f:
            return json.load(f)