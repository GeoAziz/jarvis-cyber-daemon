import os
from typing import Dict, List, Optional
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
from loguru import logger

class ModelInterface:
    def __init__(self, model_dir: str, device: str = None):
        """Initialize model interface"""
        self.model_dir = model_dir
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model = None
        self.tokenizer = None
        self.pipeline = None
        
    async def load_model(self, model_name: str = "Mistral-7B-v0.1", quantization: str = "4bit"):
        """Load model for inference"""
        try:
            model_path = os.path.join(self.model_dir, model_name)
            logger.info(f"Loading model from: {model_path}")

            # Detect if model_path is a local directory
            is_local = os.path.isdir(model_path)
            local_args = {"local_files_only": True} if is_local else {}

            # Try to load local model first
            try:
                self.tokenizer = AutoTokenizer.from_pretrained(model_path, **local_args)
                if quantization == "4bit":
                    self.model = AutoModelForCausalLM.from_pretrained(
                        model_path,
                        device_map="auto",
                        load_in_4bit=True,
                        **local_args
                    )
                elif quantization == "8bit":
                    self.model = AutoModelForCausalLM.from_pretrained(
                        model_path,
                        device_map="auto",
                        load_in_8bit=True,
                        **local_args
                    )
                else:
                    self.model = AutoModelForCausalLM.from_pretrained(
                        model_path,
                        device_map="auto",
                        **local_args
                    )
            except Exception as e:
                logger.error(f"Local model load failed: {str(e)}. Falling back to public model.")
                # Fallback to public model
                self.tokenizer = AutoTokenizer.from_pretrained("distilbert-base-uncased")
                self.model = AutoModelForCausalLM.from_pretrained("distilbert-base-uncased")

            # Set up pipeline
            self.pipeline = pipeline(
                "text-generation",
                model=self.model,
                tokenizer=self.tokenizer,
                device=self.device
            )

            logger.info(f"Model loaded successfully on {self.device}")
            return True

        except Exception as e:
            logger.error(f"Error loading model: {str(e)}")
            return False
    
    async def generate(
        self,
        prompt: str,
        max_length: int = 100,
        temperature: float = 0.7,
        top_p: float = 0.9,
        top_k: int = 50,
        num_return_sequences: int = 1
    ) -> List[str]:
        """Generate text based on prompt"""
        try:
            if not self.pipeline:
                raise ValueError("Model not loaded. Call load_model first.")
            
            outputs = self.pipeline(
                prompt,
                max_length=max_length,
                temperature=temperature,
                top_p=top_p,
                top_k=top_k,
                num_return_sequences=num_return_sequences,
                pad_token_id=self.tokenizer.eos_token_id
            )
            
            return [output["generated_text"] for output in outputs]
            
        except Exception as e:
            logger.error(f"Error generating text: {str(e)}")
            return []
    
    async def analyze(self, text: str, task_prompt: str) -> Optional[Dict]:
        """Analyze text for specific task"""
        try:
            if not self.pipeline:
                raise ValueError("Model not loaded. Call load_model first.")
            
            # Construct analysis prompt
            full_prompt = f"""Task: {task_prompt}
Text to analyze: {text}
Analysis:"""
            
            # Generate analysis
            analysis = await self.generate(full_prompt, max_length=200)
            
            if analysis:
                return {"task": task_prompt, "input": text, "analysis": analysis[0]}
            return None
            
        except Exception as e:
            logger.error(f"Error analyzing text: {str(e)}")
            return None