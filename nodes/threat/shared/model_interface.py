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
            # Try local path first, then fall back to model name on hub
            model_path = os.path.join(self.model_dir, model_name)
            if os.path.isdir(model_path):
                logger.info(f"Loading local model from: {model_path}")
                pretrained_source = model_path
            else:
                logger.info(f"Local model not found; attempting to load '{model_name}' from hub")
                pretrained_source = model_name

            # Attempt to load tokenizer and model; for classification models (SecureBERT)
            # we may need different classes. Try causal LM first, then sequence classification.
            try:
                self.tokenizer = AutoTokenizer.from_pretrained(pretrained_source)

                if quantization == "4bit":
                    self.model = AutoModelForCausalLM.from_pretrained(
                        pretrained_source,
                        device_map="auto",
                        load_in_4bit=True
                    )
                elif quantization == "8bit":
                    self.model = AutoModelForCausalLM.from_pretrained(
                        pretrained_source,
                        device_map="auto",
                        load_in_8bit=True
                    )
                else:
                    self.model = AutoModelForCausalLM.from_pretrained(
                        pretrained_source,
                        device_map="auto"
                    )

                # Set up pipeline; use text-generation by default
                self.pipeline = pipeline(
                    "text-generation",
                    model=self.model,
                    tokenizer=self.tokenizer,
                    device=self.device
                )

            except Exception:
                # Try sequence classification (for SecureBERT-like models)
                try:
                    from transformers import AutoModelForSequenceClassification
                    self.tokenizer = AutoTokenizer.from_pretrained(pretrained_source)
                    self.model = AutoModelForSequenceClassification.from_pretrained(pretrained_source)
                    self.pipeline = pipeline(
                        "text-classification",
                        model=self.model,
                        tokenizer=self.tokenizer,
                        device=self.device
                    )
                except Exception as e:
                    logger.error(f"Failed to load any model from {pretrained_source}: {e}")
                    return False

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

    # Adapter methods used by threat AnalysisService
    async def analyze_text(self, text: str) -> Dict:
        """High-level analyze_text returning threat-style dict.

        This method wraps the generic `analyze` pipeline and returns a dict
        with keys commonly expected by the threat analysis service:
        - threat_score (0.0-1.0)
        - classification (label)
        - confidence (0.0-1.0)
        """
        try:
            if not self.pipeline:
                return {"threat_score": 0.0, "classification": "unavailable", "confidence": 0.0}

            # Use a simple prompt to the model to rate threatiness; this is domain-specific
            task_prompt = "Classify the following text for cybersecurity threat presence and provide a score between 0 and 1, label, and confidence."
            result = await self.analyze(text, task_prompt)
            analysis_text = result.get("analysis", "") if result else ""

            # Best-effort parsing: try to extract floats/labels; fallback to defaults
            threat_score = 0.0
            classification = "unknown"
            confidence = 0.0

            # Attempt a naive parse
            try:
                # Look for 'score: X' patterns
                import re
                m = re.search(r"score[:=]\s*([0-9]*\.?[0-9]+)", analysis_text, re.IGNORECASE)
                if m:
                    threat_score = float(m.group(1))
                m2 = re.search(r"label[:=]\s*(\w+)", analysis_text, re.IGNORECASE)
                if m2:
                    classification = m2.group(1)
                m3 = re.search(r"confidence[:=]\s*([0-9]*\.?[0-9]+)", analysis_text, re.IGNORECASE)
                if m3:
                    confidence = float(m3.group(1))
            except Exception:
                pass

            return {"threat_score": threat_score, "classification": classification, "confidence": confidence}

        except Exception as e:
            logger.error(f"Error in analyze_text adapter: {str(e)}")
            return {"threat_score": 0.0, "classification": "error", "confidence": 0.0}

    def is_ready(self) -> bool:
        return self.pipeline is not None