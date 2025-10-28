#!/usr/bin/env python3
import argparse
import logging
from pathlib import Path
import sys

from train_config import TrainingConfig
from security_trainer import SecurityModelTrainer
from data_processor import SecurityDataProcessor

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def parse_args():
    parser = argparse.ArgumentParser(description='Train security classification model')
    parser.add_argument('--data-dir', type=str, required=True,
                      help='Directory containing training data')
    parser.add_argument('--output-dir', type=str, required=True,
                      help='Directory to save model and results')
    parser.add_argument('--model-name', type=str, default="ibm-research/CTI-BERT",
                      help='Model to use for training')
    parser.add_argument('--batch-size', type=int, default=1,
                      help='Training batch size')
    parser.add_argument('--epochs', type=int, default=3,
                      help='Number of training epochs')
    parser.add_argument('--learning-rate', type=float, default=2e-4,
                      help='Learning rate')
    return parser.parse_args()

def main():
    args = parse_args()
    
    try:
        # Create output directory
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize data processor
        data_processor = SecurityDataProcessor(args.data_dir)
        
        # Load and process data
        logger.info("Loading and processing data...")
        logs = data_processor.load_json_logs(str(Path(args.data_dir) / "security_logs.json"))
        if not logs:
            logger.error("No data loaded. Exiting.")
            return 1
        
        dataset = data_processor.create_dataset(logs)
        if dataset is None:
            logger.error("Failed to create dataset. Exiting.")
            return 1
        
        # Save processed dataset
        data_processor.save_processed_dataset(dataset, str(output_dir / "processed_data"))
        
        # Initialize training config
        config = TrainingConfig(
            model_name=args.model_name,
            batch_size=args.batch_size,
            num_epochs=args.epochs,
            learning_rate=args.learning_rate,
            output_dir=str(output_dir / "model")
        )
        
        # Initialize trainer
        trainer = SecurityModelTrainer(config)
        
        # Setup model
        logger.info("Setting up model...")
        if not trainer.setup_model():
            logger.error("Failed to set up model. Exiting.")
            return 1
        
        # Start training
        logger.info("Starting training...")
        success = trainer.train(
            train_dataset=dataset["train"],
            eval_dataset=dataset["validation"]
        )
        
        if not success:
            logger.error("Training failed.")
            return 1
        
        logger.info("Training completed successfully!")
        return 0
        
    except Exception as e:
        logger.error(f"An error occurred: {str(e)}")
        return 1

if __name__ == "__main__":
    sys.exit(main())