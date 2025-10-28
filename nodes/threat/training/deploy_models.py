"""
Main script for model deployment.
"""
import argparse
import logging
from pathlib import Path
from deployment.deployer import SecurityModelDeployer
from evaluation.evaluator import SecurityModelEvaluator

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def deploy_models(args):
    """Deploy all trained models."""
    logger.info("Starting model deployment process")
    
    deployer = SecurityModelDeployer(args.deployment_config)
    evaluator = SecurityModelEvaluator(args.model_path, args.training_config)
    
    model_path = Path(args.model_path)
    tasks = ['threat_detection', 'vulnerability_assessment', 'incident_response']
    
    deployment_results = {}
    
    for task in tasks:
        logger.info(f"Processing {task} model")
        task_path = model_path / task
        
        if not task_path.exists():
            logger.warning(f"Model path for {task} not found, skipping...")
            continue
            
        try:
            # Evaluate before deployment
            logger.info(f"Evaluating {task} model")
            evaluation_results = evaluator.evaluate_model(
                test_data=load_test_data(args.data_path, task),
                task_type=task
            )
            
            # Check if model meets deployment criteria
            if meets_deployment_criteria(evaluation_results):
                # Prepare and deploy model
                logger.info(f"Deploying {task} model")
                package_path = deployer.prepare_for_deployment(
                    task_path,
                    task,
                    optimization_level='high'
                )
                
                # Validate deployment
                if deployer.validate_deployment(package_path):
                    deployment_results[task] = {
                        'status': 'success',
                        'package_path': str(package_path),
                        'evaluation': evaluation_results
                    }
                else:
                    deployment_results[task] = {
                        'status': 'validation_failed',
                        'error': 'Deployment validation failed'
                    }
            else:
                deployment_results[task] = {
                    'status': 'evaluation_failed',
                    'error': 'Model did not meet deployment criteria',
                    'evaluation': evaluation_results
                }
                
        except Exception as e:
            logger.error(f"Error deploying {task} model: {str(e)}")
            deployment_results[task] = {
                'status': 'error',
                'error': str(e)
            }
    
    # Save deployment results
    save_deployment_results(deployment_results, model_path)
    
    logger.info("Model deployment process completed")
    return deployment_results

def load_test_data(data_path: str, task: str):
    """Load test data for model evaluation."""
    import pandas as pd
    test_path = Path(data_path) / task / 'test.parquet'
    return pd.read_parquet(test_path)

def meets_deployment_criteria(evaluation_results: dict) -> bool:
    """Check if model meets deployment criteria."""
    metrics = evaluation_results['metrics']
    
    # Define minimum thresholds
    criteria = {
        'accuracy': 0.85,
        'f1-weighted': 0.80,
        'precision-weighted': 0.80,
        'recall-weighted': 0.80
    }
    
    # Check classification report metrics
    report = metrics['classification_report']
    
    return (
        report['accuracy'] >= criteria['accuracy'] and
        report['weighted avg']['f1-score'] >= criteria['f1-weighted'] and
        report['weighted avg']['precision'] >= criteria['precision-weighted'] and
        report['weighted avg']['recall'] >= criteria['recall-weighted']
    )

def save_deployment_results(results: dict, output_path: Path):
    """Save deployment results to file."""
    import json
    from datetime import datetime
    
    output_file = output_path / f"deployment_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    logger.info(f"Deployment results saved to {output_file}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Deploy security models")
    
    parser.add_argument(
        "--model-path",
        type=str,
        required=True,
        help="Path to directory containing trained models"
    )
    
    parser.add_argument(
        "--data-path",
        type=str,
        required=True,
        help="Path to directory containing test data"
    )
    
    parser.add_argument(
        "--deployment-config",
        type=str,
        default="config/deployment_config.json",
        help="Path to deployment configuration file"
    )
    
    parser.add_argument(
        "--training-config",
        type=str,
        default="config/training_config.json",
        help="Path to training configuration file"
    )
    
    args = parser.parse_args()
    
    deploy_models(args)