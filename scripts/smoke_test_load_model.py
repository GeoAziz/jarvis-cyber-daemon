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
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
    except Exception as e:
        print("Missing transformers or other dependency:", e)
        return 2

    try:
        tokenizer = AutoTokenizer.from_pretrained(MODEL)
        model = AutoModelForSequenceClassification.from_pretrained(MODEL)
        print("Model and tokenizer loaded successfully")
        # quick inference shape check
        sample = "Test input"
        inputs = tokenizer(sample, return_tensors='pt')
        outputs = model(**inputs)
        print("Forward pass OK. Output keys:", list(outputs.keys()) if hasattr(outputs, 'keys') else type(outputs))
        return 0
    except Exception as e:
        print("Failed to load or run the model:", e)
        return 3


if __name__ == '__main__':
    sys.exit(main())
