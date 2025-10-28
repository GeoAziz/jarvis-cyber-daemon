# Structured JSON Logging — Jarvis Cyber Daemon

This project uses `loguru` for logging. To make logs structured and machine-readable, logs are emitted as JSON.

Why structured logs?
- Easier ingestion into log systems (ELK, Loki, Splunk).
- Fields like `service`, `node_id`, and `timestamp` make correlation and alerting simpler.

What we added
- `shared/logging.py` — a small helper that configures `loguru` with JSON serialization and returns a bound logger containing `service` and optional `node_id` fields.

How to use in services
1. Import and configure in your entrypoint (already done for the threat node):

```python
from shared.logging import configure_logging
app.logger = configure_logging("threat", "threat-1")
app.logger.info("service started")
```

2. In other modules, either use `from loguru import logger` to get the global logger, or accept an injected logger. Prefer the bound logger returned by `configure_logging` when you need `service` / `node_id` added automatically.

Log format example (JSON):
{
  "time": "2025-10-27T12:34:56.789Z",
  "level": "INFO",
  "message": "service started",
  "service": "threat",
  "node_id": "threat-1",
  "extra_field": "value"
}

Notes
- `loguru` is already in `nodes/threat/requirements.txt` so no new dependency is required.
- If you prefer `structlog` in future, we can migrate; for now `loguru` provides a lightweight JSON output that suits our needs.

Next steps I can take if you want:
- Wire the `configure_logging` call into other nodes' `main.py` files.
- Add a small test that asserts logs are valid JSON and include `service` and `node_id`.
