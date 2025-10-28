
import os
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
        # Only import torch and set device if not in test mode
        if os.getenv("DISTILBERT_TEST_MODE", "0") != "1":
            import torch
            self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        else:
            self.device = "cpu"
        

    async def load_model(self, model_name: str = "Mistral-7B-v0.1", quantization: str = "4bit"):
        """
        Load model for inference. If the environment variable DISTILBERT_TEST_MODE=1 is set, always use distilbert-base-uncased for fast CI/tests.
        """
        try:
            # Test/CI override: force distilbert for fast tests
            if os.getenv("DISTILBERT_TEST_MODE", "0") == "1":
                logger.warning("DISTILBERT_TEST_MODE=1: Forcing use of distilbert-base-uncased for tests/CI.")
                self.tokenizer = AutoTokenizer.from_pretrained("distilbert-base-uncased")
                self.model = AutoModelForSequenceClassification.from_pretrained("distilbert-base-uncased")
                self.model_type = 'classification'
                self.pipeline = pipeline(
                    'text-classification',
                    model=self.model,
                    tokenizer=self.tokenizer,
                    device=-1
                )
                logger.info("Test model loaded successfully as classification on CPU.")
                return True
            model_path = os.path.join(self.model_dir, model_name)
            logger.info(f"Loading model from: {model_path}")

            # Detect if model_path is a local directory
            is_local = os.path.isdir(model_path)
            local_args = {"local_files_only": True} if is_local else {}

            # Allow explicit override of model type: 'auto' | 'classification' | 'causal'
            desired_type = os.getenv("INFERENCE_MODEL_TYPE", "auto").lower()

            # helper to choose proper device arg for transformers pipeline
            def _device_arg(dev_str: Optional[str]):
                if not dev_str:
                    return -1
                ds = str(dev_str).lower()
                if 'cuda' in ds or 'gpu' in ds:
                    return 0
                return -1

            tried = []

            # First, attempt classification models if requested or auto
            if desired_type in ("classification", "auto"):
                try:
                    self.tokenizer = AutoTokenizer.from_pretrained(model_path, **local_args)
                    if quantization == "4bit":
                        self.model = AutoModelForSequenceClassification.from_pretrained(
                            model_path,
                            device_map="auto",
                            load_in_4bit=True,
                            **local_args
                        )
                    elif quantization == "8bit":
                        self.model = AutoModelForSequenceClassification.from_pretrained(
                            model_path,
                            device_map="auto",
                            load_in_8bit=True,
                            **local_args
                        )
                    else:
                        self.model = AutoModelForSequenceClassification.from_pretrained(
                            model_path,
                            device_map="auto",
                            **local_args
                        )
                    self.model_type = 'classification'
                except Exception as e:
                    tried.append(('classification', str(e)))

            # If classification not set, try causal LM when requested or auto
            if not getattr(self, 'model_type', None) and desired_type in ("causal", "auto"):
                try:
                    # tokenizer may already be set from classification attempt
                    if not getattr(self, 'tokenizer', None):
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
                    self.model_type = 'causal'
                except Exception as e:
                    tried.append(('causal', str(e)))

            # If neither worked, fall back to a small public model (distilbert) as classification
            if not getattr(self, 'model_type', None):
                logger.error(f"Failed to load model '{model_name}' locally for types tried: {tried}. Falling back to distilbert-base-uncased (classification)")
                try:
                    self.tokenizer = AutoTokenizer.from_pretrained("distilbert-base-uncased")
                    self.model = AutoModelForSequenceClassification.from_pretrained("distilbert-base-uncased")
                    self.model_type = 'classification'
                except Exception as e:
                    logger.error(f"Fallback public model load failed: {e}")
                    return False

            # Set up pipeline according to detected model type
            pipe_task = 'text-classification' if self.model_type == 'classification' else 'text-generation'
            self.pipeline = pipeline(
                pipe_task,
                model=self.model,
                tokenizer=self.tokenizer,
                device=_device_arg(self.device)
            )

            logger.info(f"Model loaded successfully as {self.model_type} on device={self.device}")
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

            # If the loaded model is classification, call the pipeline and format results
            if getattr(self, 'model_type', None) == 'classification':
                res = self.pipeline(prompt, top_k=top_k)
                out = []
                # pipeline may return list of dicts or a list of lists depending on parameters
                if isinstance(res, list):
                    for r in res:
                        if isinstance(r, list):
                            for it in r:
                                out.append(f"{it.get('label')}:{it.get('score')}")
                        else:
                            out.append(f"{r.get('label')}:{r.get('score')}")
                else:
                    out.append(str(res))
                return out

            # Otherwise treat as generation
            outputs = self.pipeline(
                prompt,
                max_length=max_length,
                temperature=temperature,
                top_p=top_p,
                top_k=top_k,
                num_return_sequences=num_return_sequences,
                pad_token_id=getattr(self.tokenizer, 'eos_token_id', None)
            )
            return [output.get("generated_text", "") for output in outputs]

        except Exception as e:
            logger.error(f"Error generating text: {str(e)}")
            return []
    
    async def analyze(self, text: str, task_prompt: str) -> Optional[Dict]:
        """Analyze text for specific task"""
        try:
            if not self.pipeline:
                raise ValueError("Model not loaded. Call load_model first.")

            # Classification models return structured labels/scores
            if getattr(self, 'model_type', None) == 'classification':
                res = self.pipeline(text, top_k=5)
                return {"task": task_prompt, "input": text, "classification": res}

            # Otherwise use generation-based analysis
            full_prompt = f"""Task: {task_prompt}
Text to analyze: {text}
Analysis:"""
            analysis = await self.generate(full_prompt, max_length=200)
            if analysis:
                return {"task": task_prompt, "input": text, "analysis": analysis[0]}
            return None
            
        except Exception as e:
            logger.error(f"Error analyzing text: {str(e)}")
            return None