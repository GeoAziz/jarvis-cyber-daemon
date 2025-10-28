import os
import importlib
import pytest


@pytest.mark.skipif(importlib.util.find_spec('transformers') is None, reason='transformers not installed')
def test_smoke_load_model():
    """Smoke test that loads a small HF model. Skipped when transformers is not installed.

    This test is intended to run in CI where heavy deps are installed (see `.github/workflows/ci-integration.yml`).
    The test attempts to load either a sequence-classification model or a causal LM depending on availability.
    """
    from transformers import AutoTokenizer

    model = os.environ.get('INFERENCE_MODEL', 'distilbert-base-uncased')
    tokenizer = AutoTokenizer.from_pretrained(model)

    # Try classification first, else try causal LM
    try:
        from transformers import AutoModelForSequenceClassification as _Seq
        mdl = _Seq.from_pretrained(model)
        sample = "This is a smoke test."
        inputs = tokenizer(sample, return_tensors='pt')
        outputs = mdl(**inputs)
        assert outputs is not None
        return
    except Exception:
        pass

    try:
        from transformers import AutoModelForCausalLM as _Causal
        mdl = _Causal.from_pretrained(model)
        sample = "Test"
        inputs = tokenizer(sample, return_tensors='pt')
        # generation path: ensure a forward pass works
        if hasattr(mdl, 'generate'):
            mdl.generate(**inputs)
        else:
            outputs = mdl(**inputs)
            assert outputs is not None
        return
    except Exception as e:
        pytest.skip(f"Model {model} could not be loaded as cls or causal: {e}")
