import pytest
from pydantic import ValidationError

from schema import (
    Citation,
    DocumentCategory,
    DocumentChunk,
    PlanType,
    PolicyDocument,
    PolicyResponse,
    SearchQuery,
)


def test_valid_query():
    q = SearchQuery(question="What is PT coverage?")
    assert q.query_id
    assert "PT coverage" in q.question
    assert q.plan_type is None
    assert q.top_k == 5


def test_short_question_rejected():
    with pytest.raises(ValidationError):
        SearchQuery(question="Hi")


def test_top_k_bounds():
    with pytest.raises(ValidationError):
        SearchQuery(question="Valid question here", top_k=0)
    with pytest.raises(ValidationError):
        SearchQuery(question="Valid question here", top_k=25)


def test_confidence_out_of_range():
    with pytest.raises(ValidationError):
        PolicyResponse(
            question="test question here",
            answer="A valid answer that is long enough.",
            citations=[Citation(doc_title="Doc", section="Section", doc_id="POL-001")],
            confidence=1.5,
            plan_type_scope="all",
        )


def test_empty_citations_allowed_for_stub():
    r = PolicyResponse(
        question="test question here",
        answer="No relevant policy excerpts were found for this question.",
        citations=[],
        confidence=0.0,
        plan_type_scope="none",
    )
    assert r.citations == []


def test_valid_response():
    r = PolicyResponse(
        question="What is the copay?",
        answer="The copay is $40 per visit for in-network providers.",
        citations=[Citation(doc_title="Benefits", section="PT Coverage", doc_id="POL-001")],
        confidence=0.85,
        plan_type_scope="medicare_advantage",
    )
    assert r.confidence == 0.85
    assert r.caveat is None


def test_schema_generation():
    schema = PolicyResponse.model_json_schema()
    assert "properties" in schema
    assert "confidence" in schema["properties"]
    assert "citations" in schema["properties"]


def test_policy_document_defaults():
    doc = PolicyDocument(
        doc_id="POL-TEST",
        title="Test Policy",
        category=DocumentCategory.benefits,
        plan_types=[PlanType.medicare_advantage, PlanType.all],
        effective_date="2025-01-01",
        source_path="test.md",
    )
    assert doc.version == "1.0"
    assert len(doc.plan_types) == 2


def test_chunk_round_trips_through_model_dump():
    chunk = DocumentChunk(
        chunk_id="POL-001_chunk_0",
        doc_id="POL-001",
        title="Benefits Summary",
        section_header="PT Coverage",
        text="Physical therapy is covered.",
        category=DocumentCategory.benefits,
        plan_types=[PlanType.medicare_advantage],
        chunk_index=0,
        char_offset=0,
    )
    data = chunk.model_dump()
    assert data["section_header"] == "PT Coverage"
    assert data["category"] == "benefits"
