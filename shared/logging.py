import os
import sys
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from loguru import logger

# Context var to hold the current request's trace ID
current_trace_id: ContextVar[str] = ContextVar('trace_id', default='')
current_span_id: ContextVar[str] = ContextVar('span_id', default='')

def get_trace_id() -> str:
    """Get current trace ID or generate a new one."""
    try:
        return current_trace_id.get()
    except LookupError:
        return str(uuid.uuid4())

def get_span_id() -> str:
    """Get current span ID or generate a new one."""
    try:
        return current_span_id.get()
    except LookupError:
        return str(uuid.uuid4())[:8]

class TraceContext:
    """Context manager for trace handling."""
    def __init__(self, trace_id: Optional[str] = None, span_id: Optional[str] = None,
                parent_span_id: Optional[str] = None):
        self.trace_id = trace_id or str(uuid.uuid4())
        self.span_id = span_id or str(uuid.uuid4())[:8]
        self.parent_span_id = parent_span_id
        self._trace_token = None
        self._span_token = None

    def __enter__(self):
        self._trace_token = current_trace_id.set(self.trace_id)
        self._span_token = current_span_id.set(self.span_id)
        return self

    def __exit__(self, *args):
        current_trace_id.reset(self._trace_token)
        current_span_id.reset(self._span_token)

def enrich_log_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """Add standard fields to log record."""
    # Standard fields
    extras = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'trace_id': get_trace_id(),
        'span_id': get_span_id(),
        'level': record['level'].name,
        'message': record['message'],
    }

    # Add file/line if available
    if 'file' in record:
        extras['code.file'] = record['file'].name
        extras['code.line'] = record['line']
        extras['code.function'] = record['function']

    # Add exception info if present
    if 'exception' in record and record['exception']:
        extras['error.type'] = record['exception'].type.__name__
        extras['error.message'] = str(record['exception'].value)
        extras['error.stack'] = record['exception'].traceback

    # Add any bound fields (e.g., service, node_id)
    extras.update(record['extra'])

    return extras

def configure_logging(
    service_name: str = "unknown",
    node_id: Optional[str] = None,
    level: Optional[str] = None,
    json: bool = True
):
    """Configure loguru for structured logging with trace support.
    
    Args:
        service_name: Name of the service for correlation
        node_id: Optional node ID for cluster deployments
        level: Log level (defaults to LOG_LEVEL env var or INFO)
        json: Whether to output JSON (True) or human-readable format (False)
    
    The logger will:
    - Add trace_id and span_id to every log record
    - Use JSON format by default for machine parsing
    - Include standardized fields (timestamp, service, etc.)
    - Support correlation through trace context
    
    Usage:
        ```python
        # In your FastAPI app:
        logger = configure_logging("threat-node", node_id="threat-1")
        
        @app.middleware("http")
        async def add_trace_context(request, call_next):
            trace_id = request.headers.get("X-Trace-ID")
            with TraceContext(trace_id=trace_id):
                return await call_next(request)
        
        # In your code:
        logger.info("Processing request", input=data)
        with TraceContext(parent_span_id=parent_id):
            logger.debug("Starting subtask")
        ```
    """
    # Remove default handlers
    logger.remove()
    
    if level is None:
        level = os.getenv("LOG_LEVEL", "INFO")

    # Determine format based on json flag
    if json:
        # JSON format with standard fields
        logger.add(
            sys.stdout,
            level=level,
            serialize=True,
            enqueue=True,
            colorize=False,
            backtrace=True,
            diagnose=True,
            format=enrich_log_record
        )
    else:
        # Human-readable format with trace info
        fmt = ("<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
               "<level>{level: <8}</level> | "
               "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
               "trace_id={extra[trace_id]} | "
               "<level>{message}</level>")
        logger.add(
            sys.stdout,
            level=level,
            format=fmt,
            enqueue=True,
            colorize=True,
            backtrace=True,
            diagnose=True
        )

    # Bind service name and optional node_id
    bound = logger.bind(
        service=service_name,
        trace_id=get_trace_id(),
        span_id=get_span_id()
    )
    
    if node_id:
        bound = bound.bind(node_id=node_id)

    return bound

def get_request_logger(trace_id: Optional[str] = None) -> logger:
    """Get a logger instance with the given trace ID bound.
    
    Use this in request handlers to ensure all logs are correlated.
    """
    trace = trace_id or get_trace_id()
    return logger.bind(trace_id=trace)
