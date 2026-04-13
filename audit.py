"""Append-only JSONL audit log (one JSON object per line, UTC timestamps)."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from config import AUDIT_LOG_PATH

logger = logging.getLogger(__name__)

EVENT_QUERY_RECEIVED = "query_received"
EVENT_PHI_SCAN = "phi_query_scan"
EVENT_RETRIEVAL = "retrieval_complete"
EVENT_GENERATION = "llm_generation"
EVENT_PHI_CONTEXT = "phi_context_scan"
EVENT_PHI_OUTPUT = "phi_output_scan"
EVENT_DELIVERED = "response_delivered"
EVENT_INGEST_START = "ingestion_started"
EVENT_INGEST_DONE = "ingestion_complete"


class AuditLogger:

    def __init__(self, log_path=AUDIT_LOG_PATH):
        self._path = Path(log_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event_type, query_id, **details):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "query_id": query_id,
            **details,
        }
        with open(self._path, "a") as f:
            f.write(json.dumps(entry, default=str) + "\n")
        logger.debug("Audit: %s for %s", event_type, query_id)
