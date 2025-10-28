import os
from loguru import logger
import sys


def configure_logging(service_name: str = "unknown", node_id: str | None = None, level: str | None = None):
    """Configure loguru for JSON structured logging and return a bound logger.

    - Adds a stdout sink with JSON serialization so logs can be consumed by logging pipelines.
    - Binds `service` and `node_id` to every record for easier correlation.
    """
    # Remove default handlers to avoid duplicate logs
    logger.remove()

    if level is None:
        level = os.getenv("LOG_LEVEL", "INFO")

    # Create structured JSON output on stdout
    logger.add(sys.stdout, level=level, serialize=True, enqueue=True)

    bound = logger.bind(service=service_name)
    if node_id:
        bound = bound.bind(node_id=node_id)

    return bound


def get_simple_logger():
    """Return a plain logger (unbound) if needed elsewhere."""
    return logger
