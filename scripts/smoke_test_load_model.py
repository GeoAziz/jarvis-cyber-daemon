#!/usr/bin/env python3
"""Simple smoke test that loads a small HF model to validate dependencies.

This script is intentionally minimal: it loads tokenizer + model and exits.
Use it from CI or locally after installing `torch` and `transformers`.
"""
import os
import sys

MODEL = os.environ.get('INFERENCE_MODEL', 'distilbert-base-uncased')


def main():
    print(f"Smoke test: loading model {MODEL}")
    try:
        from transformers import AutoTokenizer
        from transformers import AutoModelForSequenceClassification, AutoModelForCausalLM
    except Exception as e:
        print("Missing transformers or other dependency:", e)
        return 2

    tokenizer = None
    try:
        tokenizer = AutoTokenizer.from_pretrained(MODEL)
    except Exception as e:
        print("Failed to load tokenizer:", e)
        return 3

    # Try sequence-classification first, then fall back to causal LM
    try:
        print(f"Trying sequence-classification load for model {MODEL}")
        model = AutoModelForSequenceClassification.from_pretrained(MODEL)
        print("Sequence-classification model and tokenizer loaded successfully")
        sample = "Test input"
        inputs = tokenizer(sample, return_tensors='pt')
        outputs = model(**inputs)
        print("Forward pass OK. Output keys:", list(outputs.keys()) if hasattr(outputs, 'keys') else type(outputs))
        return 0
    except Exception as e:
        print("Sequence-classification load failed, trying causal LM fallback:", e)

    try:
        print(f"Trying causal LM load for model {MODEL}")
        model = AutoModelForCausalLM.from_pretrained(MODEL)
        print("Causal LM model and tokenizer loaded successfully")
        sample = "Test"
        inputs = tokenizer(sample, return_tensors='pt')
        # prefer generate when available
        if hasattr(model, 'generate'):
            # simple generation to validate model works
            model.generate(**inputs, max_new_tokens=5)
            print("Generation call OK")
        else:
            outputs = model(**inputs)
            print("Forward pass OK. Output:", type(outputs))
        return 0
    except Exception as e:
        print("Failed to load or run the model as sequence-classification or causal LM:", e)
        return 4


if __name__ == '__main__':
    sys.exit(main())
