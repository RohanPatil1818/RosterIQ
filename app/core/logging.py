import json
import logging
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {'time': datetime.now(timezone.utc).isoformat(), 'level': record.levelname, 'event': record.getMessage()}
        for field in ('route', 'status', 'duration_ms', 'error_type'):
            if hasattr(record, field):
                payload[field] = getattr(record, field)
        return json.dumps(payload)


def configure_logging():
    logger = logging.getLogger('rosteriq')
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
