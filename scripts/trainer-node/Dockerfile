FROM python:3.11-slim
WORKDIR /app
COPY src/ /app
RUN apt-get update && apt-get install -y curl git wget unzip && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir torch transformers datasets accelerate huggingface_hub ollama loguru rich python-dotenv
EXPOSE 8000
CMD ["python", "main.py"]
