# Model Provisioning Guide

This project does **not** include pre-trained model weights in the repository. To run the threat node or any ML-powered service, you must provision models locally or in MinIO/S3 using the provided script.

## Quick Start: Download and Register a Model

1. **Install requirements** (Python 3.11+, pip):
   ```sh
   pip install -r scripts/models/requirements.txt
   ```
   (You may also need `transformers`, `torch`, `safetensors`, and `boto3`.)

2. **Run the provisioning script:**
   ```sh
   bash scripts/models/init_models.sh
   ```
   - By default, this downloads `mistralai/Mistral-7B-v0.1` from Hugging Face and can upload it to MinIO if configured.
   - Edit the script to change the model name or destination.

3. **Check MinIO or local `/models` directory** for the downloaded model.

## For CI and Local Testing
- The codebase supports using a lightweight model (e.g., `distilbert-base-uncased`) for fast tests. See below for how to override the model for tests.

## Troubleshooting
- **Out of memory?** Use a smaller model or quantized weights (see script options).
- **Private model?** Set your Hugging Face token in the environment: `export HUGGINGFACE_TOKEN=...`
- **No MinIO?** The script can save models locally if MinIO is not configured.

## Advanced: Custom Model Paths
- Set the `MODEL_PATH` or `INFERENCE_MODEL` environment variable to point to your downloaded model directory or Hugging Face model id.

---
For more, see `docs/MODEL_LOADING.md` and the comments in `scripts/models/init_models.sh`.
