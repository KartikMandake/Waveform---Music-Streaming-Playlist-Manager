import json
import logging
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "time": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname.lower(), "service": "waveform-api",
            "message": record.getMessage(),
        }
        for key in ("request_id", "method", "path", "status", "duration_ms", "trace_id", "span_id", "parent_span_id", "operation", "deleted_count"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        return json.dumps(payload)


def configure_logging():
    logger = logging.getLogger("waveform")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
