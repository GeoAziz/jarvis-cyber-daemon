import os
import re
from typing import Dict, List, Optional

from transformers import AutoModelForCausalLM, AutoModelForSequenceClassification, AutoTokenizer, pipeline
from loguru import logger


class ModelInterface:
    def __init__(self, model_dir: str, device: str = None):
        """Initialize model interface"""
        self.model_dir = model_dir
        self.model = None
        self.tokenizer = None
        self.pipeline = None
        self.pipeline_task = None  # 'text-generation' or 'text-classification'

        # Only import torch and set device if not in test mode
        if os.getenv("DISTILBERT_TEST_MODE", "0") != "1":
            try:
                import torch  # type: ignore
                self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
            except Exception:
                # If torch is not available, fall back to CPU
                self.device = "cpu"
        else:
            self.device = "cpu"

    async def load_model(self, model_name: str = "Mistral-7B-v0.1", quantization: str = "4bit") -> bool:
        """
        Load model for inference. If the environment variable DISTILBERT_TEST_MODE=1 is set,
        always use distilbert-base-uncased for fast CI/tests.
        """
        try:
            # Test/CI override: force distilbert for fast tests
            if os.getenv("DISTILBERT_TEST_MODE", "0") == "1":
                logger.warning("DISTILBERT_TEST_MODE=1: Forcing use of distilbert-base-uncased for tests/CI.")
                self.tokenizer = AutoTokenizer.from_pretrained("distilbert-base-uncased")
                self.model = AutoModelForSequenceClassification.from_pretrained("distilbert-base-uncased")
                self.pipeline = pipeline(
                    "text-classification",
                    model=self.model,
                    tokenizer=self.tokenizer,
                    device=-1
                )
                self.pipeline_task = "text-classification"
                logger.info("Test model loaded successfully as classification on CPU.")
                return True

            # Try local path first, then fall back to model name on hub
            model_path = os.path.join(self.model_dir, model_name)
            if os.path.isdir(model_path):
                logger.info(f"Loading local model from: {model_path}")
                pretrained_source = model_path
            else:
                logger.info(f"Local model not found; attempting to load '{model_name}' from hub")
                pretrained_source = model_name

            # Determine pipeline device argument (transformers pipeline expects int device or -1)
            device_arg = -1 if self.device == "cpu" else 0

            # Attempt to load tokenizer and model; try causal LM first, then sequence classification.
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
                    device=device_arg
                )
                self.pipeline_task = "text-generation"

            except Exception:
                # Try sequence classification (for classification models)
                try:
                    self.tokenizer = AutoTokenizer.from_pretrained(pretrained_source)
                    self.model = AutoModelForSequenceClassification.from_pretrained(pretrained_source)
                    self.pipeline = pipeline(
                        "text-classification",
                        model=self.model,
                        tokenizer=self.tokenizer,
                        device=device_arg
                    )
                    self.pipeline_task = "text-classification"
                except Exception as e:
                    logger.error(f"Failed to load any model from {pretrained_source}: {e}")
                    return False

            logger.info(f"Model loaded successfully (task={self.pipeline_task}) on {self.device}")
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

            if self.pipeline_task == "text-generation":
                outputs = self.pipeline(
                    prompt,
                    max_length=max_length,
                    temperature=temperature,
                    top_p=top_p,
                    top_k=top_k,
                    num_return_sequences=num_return_sequences,
                    pad_token_id=getattr(self.tokenizer, "eos_token_id", None)
                )
                return [output.get("generated_text", "") for output in outputs]

            elif self.pipeline_task == "text-classification":
                # For classification pipelines, return label(s) and score(s) as strings
                outputs = self.pipeline(prompt, top_k=num_return_sequences)
                return [f"{o.get('label','')}: {o.get('score',0.0)}" for o in outputs]

            else:
                logger.error("Unsupported pipeline task.")
                return []
        except Exception as e:
            logger.error(f"Error generating text: {str(e)}")
            return []

    async def analyze(self, text: str, task_prompt: str) -> Optional[Dict]:
        """Analyze text for specific task"""
        try:
            if not self.pipeline:
                raise ValueError("Model not loaded. Call load_model first.")

            # Construct analysis prompt
            full_prompt = f"Task: {task_prompt}\nText to analyze: {text}\nAnalysis:"
            # Generate analysis (use generation for analysis)
            analysis_list = await self.generate(full_prompt, max_length=200, num_return_sequences=1)

            if analysis_list:
                return {"task": task_prompt, "input": text, "analysis": analysis_list[0]}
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

            task_prompt = "Classify the following text for cybersecurity threat presence and provide a score between 0 and 1, label, and confidence."
            result = await self.analyze(text, task_prompt)
            analysis_text = result.get("analysis", "") if result else ""

            # Best-effort parsing: try to extract floats/labels; fallback to defaults
            threat_score = 0.0
            classification = "unknown"
            confidence = 0.0

            # Look for 'score: X' or 'score = X'
            m = re.search(r"score[:=]\s*([0-9]*\.?[0-9]+)", analysis_text, re.IGNORECASE)
            if m:
                try:
                    threat_score = float(m.group(1))
                    # Clip to [0,1]
                    threat_score = max(0.0, min(1.0, threat_score))
                except Exception:
                    threat_score = 0.0

            # Look for label or classification
            m2 = re.search(r"(label|classification)[:=]\s*([A-Za-z0-9_\- ]+)", analysis_text, re.IGNORECASE)
            if m2:
                classification = m2.group(2).strip()

            # Look for confidence
            m3 = re.search(r"confidence[:=]\s*([0-9]*\.?[0-9]+)", analysis_text, re.IGNORECASE)
            if m3:
                try:
                    confidence = float(m3.group(1))
                    confidence = max(0.0, min(1.0, confidence))
                except Exception:
                    confidence = 0.0

            return {"threat_score": threat_score, "classification": classification, "confidence": confidence}
        except Exception as e:
            logger.error(f"Error in analyze_text: {str(e)}")
            return {"threat_score": 0.0, "classification": "error", "confidence": 0.0}