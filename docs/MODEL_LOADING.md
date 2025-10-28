Model loading and recommended configuration

This document documents how the project loads models and how to configure pre-downloaded or HF-hosted models.

1) Model types

- classification: Sequence classification models (BERT/SecureBERT).
  - Recommended for discrete label outputs (suspicious/benign) and fast inference.
- causal: Causal LMs / instruction-following LLMs (Mistral, Llama-family).
  - Recommended for prompt-based analysis and richer textual explanations.
- auto: Attempt classification first, then causal. Falls back to a small public classification model.

2) Environment variables

- INFERENCE_MODEL: HF model id or local folder name under `INFERENCE_MODEL_DIR`. Example: `ehsanaghaei/SecureBERT` or `mistralai/Mistral-7B`
- INFERENCE_MODEL_DIR: Local host path inside containers where models are pre-downloaded. Default in compose: `/models`.
- INFERENCE_MODEL_TYPE: `auto|classification|causal`. Defaults to `classification` in compose.
- INFERENCE_DEVICE: Optional; e.g. `cuda:0` or `cpu`. If unset, device is auto-selected.
- INFERENCE_MODEL_QUANT: `4bit|8bit|none` — if quantized loading is desired (requires bitsandbytes and compatible hardware/drivers).

3) Pre-downloading models (recommended for reproducibility)

To avoid runtime HF downloads and speed up container startup, pre-download model weights on the host and mount them at `./models` (compose mounts it as `/models` inside containers).

Example using `transformers-cli` or a simple Python script:

```bash
python - <<'PY'
from transformers import AutoTokenizer, AutoModelForSequenceClassification
m='distilbert-base-uncased'
AutoTokenizer.from_pretrained(m, cache_dir='./models/'+m)
AutoModelForSequenceClassification.from_pretrained(m, cache_dir='./models/'+m)
PY
```

Then start the stack (compose will see `./models/<model id>` and ModelInterface will try local load first).

4) Smoke test (manual - heavy)

If you want me to run a smoke test that downloads and loads a real HF model in this environment, I can run it, but it will install heavy dependencies (`torch`, `transformers`, `bitsandbytes`) and requires network access. Tell me the exact model id to try (e.g., `distilbert-base-uncased` for a fast CPU test) and I'll proceed.

5) Notes & caveats

- Quantized 4-bit/8-bit loading requires `bitsandbytes` and compatible CUDA drivers.
- For private HF models, ensure `HF_TOKEN` or appropriate credentials are configured in the environment or local cache.
- The ModelInterface chooses model type by `INFERENCE_MODEL_TYPE` and will fall back to `distilbert-base-uncased` if local loads fail.

6) Compose changes

`docker-compose.yml` mounts `./models` into threat-node and inference-worker at `/models` and sets `INFERENCE_MODEL_DIR=/models`. Update your host `./models` folder before starting the stack to avoid runtime pulls.
