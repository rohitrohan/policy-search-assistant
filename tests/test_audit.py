"""Audit logger tests — validates append-only JSONL contract."""

import json

from audit import AuditLogger


def test_log_creates_valid_jsonl(tmp_path):
    logger = AuditLogger(log_path=tmp_path / "test.jsonl")
    logger.log("test_event", "q123", detail="value")
    line = (tmp_path / "test.jsonl").read_text().strip()
    entry = json.loads(line)
    assert entry["event_type"] == "test_event"
    assert entry["query_id"] == "q123"


def test_log_appends_not_overwrites(tmp_path):
    logger = AuditLogger(log_path=tmp_path / "test.jsonl")
    logger.log("event_1", "q1")
    logger.log("event_2", "q2")
    lines = (tmp_path / "test.jsonl").read_text().strip().split("\n")
    assert len(lines) == 2


def test_log_has_utc_timestamp(tmp_path):
    logger = AuditLogger(log_path=tmp_path / "test.jsonl")
    logger.log("evt", "q1")
    entry = json.loads((tmp_path / "test.jsonl").read_text().strip())
    assert "+00:00" in entry["timestamp"] or entry["timestamp"].endswith("Z")


def test_log_includes_extra_details(tmp_path):
    logger = AuditLogger(log_path=tmp_path / "test.jsonl")
    logger.log("evt", "q1", phi_found=3, custom="val")
    entry = json.loads((tmp_path / "test.jsonl").read_text().strip())
    assert entry["phi_found"] == 3
    assert entry["custom"] == "val"
