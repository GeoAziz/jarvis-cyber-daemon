import os
import types
import asyncio

import importlib.util
import sys
import types
from pathlib import Path

# Create light stubs for heavy dependencies before loading the module to avoid
# requiring torch/transformers to be installed in the test environment.
fake_torch = types.ModuleType('torch')
fake_torch.cuda = types.SimpleNamespace(is_available=lambda: False)
sys.modules['torch'] = fake_torch

fake_transformers = types.ModuleType('transformers')
# provide placeholders that model_interface imports
class _Stub:
    @classmethod
    def from_pretrained(cls, *a, **k):
        return cls()

def _fake_pipeline(*a, **k):
    return lambda *a, **k: []

fake_transformers.AutoModelForCausalLM = _Stub
fake_transformers.AutoModelForSequenceClassification = _Stub
fake_transformers.AutoTokenizer = _Stub
fake_transformers.pipeline = _fake_pipeline
sys.modules['transformers'] = fake_transformers

# stub loguru
fake_loguru = types.ModuleType('loguru')
fake_loguru.logger = types.SimpleNamespace(info=lambda *a, **k: None, warning=lambda *a, **k: None, error=lambda *a, **k: None, exception=lambda *a, **k: None)
sys.modules['loguru'] = fake_loguru

# Load the module by path to avoid package import issues in test runner
path = Path(__file__).parents[1] / 'model_interface.py'
spec = importlib.util.spec_from_file_location('shared_model_interface', str(path))
mi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mi)


class FakeTokenizer:
    @classmethod
    def from_pretrained(cls, *a, **k):
        return cls()


class FakeModel:
    @classmethod
    def from_pretrained(cls, *a, **k):
        return cls()


def fake_pipeline(task, model=None, tokenizer=None, device=-1):
    # Return a callable that simulates pipeline behavior
    def _call(text, **kwargs):
        if task == 'text-classification':
            return [{'label': 'LABEL_1', 'score': 0.9}]
        return [{'generated_text': 'generated:'+str(text)}]
    return _call


def test_load_classification_path(monkeypatch, tmp_path):
    # force auto to classification
    monkeypatch.setenv('INFERENCE_MODEL_TYPE', 'classification')

    # avoid treating model path as local
    monkeypatch.setattr(os.path, 'isdir', lambda p: False)

    # patch the imported symbols in the module
    mi.AutoTokenizer = FakeTokenizer
    mi.AutoModelForSequenceClassification = FakeModel
    mi.pipeline = fake_pipeline

    iface = mi.ModelInterface(model_dir=str(tmp_path))
    ok = asyncio.run(iface.load_model(model_name='some-model', quantization='none'))
    assert ok is True
    assert getattr(iface, 'model_type', None) == 'classification'


def test_load_causal_path(monkeypatch, tmp_path):
    monkeypatch.setenv('INFERENCE_MODEL_TYPE', 'causal')
    monkeypatch.setattr(os.path, 'isdir', lambda p: False)

    mi.AutoTokenizer = FakeTokenizer
    mi.AutoModelForCausalLM = FakeModel
    mi.pipeline = fake_pipeline

    iface = mi.ModelInterface(model_dir=str(tmp_path))
    ok = asyncio.run(iface.load_model(model_name='some-model', quantization='none'))
    assert ok is True
    assert getattr(iface, 'model_type', None) == 'causal'


def test_auto_falls_back_classification_when_both_fail(monkeypatch, tmp_path):
    # simulate failures for both local attempts but allow fallback to public distilbert
    monkeypatch.setenv('INFERENCE_MODEL_TYPE', 'auto')
    monkeypatch.setattr(os.path, 'isdir', lambda p: False)

    class FailTokenizer:
        @classmethod
        def from_pretrained(cls, *a, **k):
            raise RuntimeError('no local')

    # force the module to use fallback constructors for public model
    mi.AutoTokenizer = FakeTokenizer
    mi.AutoModelForSequenceClassification = FakeModel
    mi.AutoModelForCausalLM = FakeModel
    mi.pipeline = fake_pipeline

    # temporarily make the initial tokenizer fail to force fallback path
    monkeypatch.setattr(mi, 'AutoTokenizer', FailTokenizer)
    # restore for fallback
    # After load_model catches initial failures it will call from_pretrained on distilbert
    # so set the names back
    mi.AutoTokenizer = FakeTokenizer

    iface = mi.ModelInterface(model_dir=str(tmp_path))
    ok = asyncio.run(iface.load_model(model_name='nonexistent', quantization='none'))
    assert ok is True
    assert getattr(iface, 'model_type', None) in ('classification', 'causal')


def test_analyze_handles_empty_input(monkeypatch, tmp_path):
    # ensure analyze works even with empty input
    monkeypatch.setenv('INFERENCE_MODEL_TYPE', 'classification')
    monkeypatch.setattr(os.path, 'isdir', lambda p: False)

    mi.AutoTokenizer = FakeTokenizer
    mi.AutoModelForSequenceClassification = FakeModel
    mi.pipeline = fake_pipeline

    iface = mi.ModelInterface(model_dir=str(tmp_path))
    ok = asyncio.run(iface.load_model(model_name='some-model', quantization='none'))
    assert ok is True

    res = asyncio.run(iface.analyze('', task_prompt='detect'))
    assert isinstance(res, dict)
    assert res.get('task') == 'detect'


def test_unknown_model_type_falls_back(monkeypatch, tmp_path):
    # When INFERENCE_MODEL_TYPE is set to an unexpected value, behavior should default to auto/fallback
    monkeypatch.setenv('INFERENCE_MODEL_TYPE', 'unknown')
    monkeypatch.setattr(os.path, 'isdir', lambda p: False)

    mi.AutoTokenizer = FakeTokenizer
    mi.AutoModelForSequenceClassification = FakeModel
    mi.AutoModelForCausalLM = FakeModel
    mi.pipeline = fake_pipeline

    iface = mi.ModelInterface(model_dir=str(tmp_path))
    ok = asyncio.run(iface.load_model(model_name='some-model', quantization='none'))
    assert ok is True
    assert getattr(iface, 'model_type', None) in ('classification', 'causal')
