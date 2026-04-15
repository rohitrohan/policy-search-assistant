import json
from io import BytesIO
from unittest.mock import MagicMock

import pytest

from engine.redactor import PHIDetector
from schema import DocumentCategory, DocumentChunk, PlanType


@pytest.fixture
def make_chunk():
    def _factory(
        chunk_id="POL-001_chunk_0",
        doc_id="POL-001",
        title="Test Document",
        section="Test Section",
        text=None,
        category=DocumentCategory.benefits,
        plan_types=None,
    ):
        return DocumentChunk(
            chunk_id=chunk_id,
            doc_id=doc_id,
            title=title,
            section_header=section,
            text=text or f"Content for {chunk_id}",
            category=category,
            plan_types=plan_types or [PlanType.medicare_advantage],
            chunk_index=0,
            char_offset=0,
        )

    return _factory


@pytest.fixture
def fake_bedrock():
    def _factory(response_json):
        client = MagicMock()
        body = BytesIO(
            json.dumps(
                {
                    "content": [{"type": "text", "text": json.dumps(response_json)}],
                    "stop_reason": "end_turn",
                }
            ).encode()
        )
        client.invoke_model.return_value = {"body": body}
        return client
    return _factory


@pytest.fixture
def detector():
    return PHIDetector()
