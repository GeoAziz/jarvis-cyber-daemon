"""
Main script to run the entire data collection and training pipeline.
"""
import asyncio
import logging
from pathlib import Path
import argparse
from datetime import datetime

from collectors.orchestrator import ThreatIntelOrchestrator
from pipelines.transformer import DataTransformer
from pipelines.trainer import SecurityModelTrainer

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def main(args):
    # Create output directories
    base_dir = Path(__file__).parent
    data_dir = base_dir / "data"
    model_dir = base_dir / "models"
    
    for dir_path in [data_dir, model_dir]:
        dir_path.mkdir(parents=True, exist_ok=True)

    # 1. Collect threat intelligence data
    logger.info("Starting threat intelligence collection...")
    orchestrator = ThreatIntelOrchestrator(args.collector_config)
    raw_data = await orchestrator.collect_all()
    await orchestrator.save_collected_data(raw_data)
    logger.info("Data collection complete")

    # 2. Transform data for training
    logger.info("Starting data transformation...")
    transformer = DataTransformer(args.transformer_config)
    transformed_data = transformer.transform_all(raw_data)
    
    # Prepare train/val/test splits
    prepared_data = transformer.prepare_training_data(transformed_data)
    transformer.save_prepared_data(prepared_data, data_dir)
    logger.info("Data transformation complete")

    # 3. Train models for each task
    logger.info("Starting model training...")
    trainer = SecurityModelTrainer(args.training_config)
    
    tasks = ['threat_detection', 'vulnerability_assessment', 'incident_response']
    
    for task in tasks:
        logger.info(f"Training {task} model...")
        
        # Setup model
        trainer.setup_model(task)
        
        # Prepare datasets
        datasets = trainer.prepare_datasets(data_dir, task)
        
        # Train model
        task_output_dir = model_dir / task / datetime.now().strftime('%Y%m%d_%H%M%S')
        task_output_dir.mkdir(parents=True)
        
        trainer.train(datasets, task, task_output_dir)
        logger.info(f"Completed training {task} model")

    logger.info("Pipeline execution complete")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run security model training pipeline")
    
    parser.add_argument(
        "--collector-config",
        type=str,
        default="config/collector_config.yml",
        help="Path to collector configuration file"
    )
    
    parser.add_argument(
        "--transformer-config",
        type=str,
        default="config/transformer_config.json",
        help="Path to transformer configuration file"
    )
    
    parser.add_argument(
        "--training-config",
        type=str,
        default="config/training_config.json",
        help="Path to training configuration file"
    )
    
    args = parser.parse_args()
    
    asyncio.run(main(args))