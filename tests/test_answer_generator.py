import json
from io import BytesIO
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from engine.generator import PolicyAnswerer
from schema import (
    ChunkMatch,
    DocumentCategory,
    PlanType,
    PolicyResponse,
    SearchQuery,
    SearchResult,
)

MOCK_LLM_RESPONSE = {
    "question": "What is the prior auth process for PT?",
    "answer": (
        "Physical therapy requires prior authorization after 20 visits per calendar year. "
        "Submit via the Provider Portal, fax, or phone. Standard turnaround is 5 business days, "
        "urgent requests are processed within 72 hours."
    ),
    "citations": [
        {
            "doc_title": "Prior Authorization Policy",
            "section": "Services Requiring Prior Authorization",
            "doc_id": "POL-002",
        },
    ],
    "confidence": 0.92,
    "plan_type_scope": "medicare_advantage",
    "caveat": None,
}


def _search_result(make_chunk, query_id="test123"):
    chunk = make_chunk(
        chunk_id="POL-002_chunk_0",
        doc_id="POL-002",
        title="Prior Authorization Policy",
        section="Services Requiring Prior Authorization",
        text="Physical therapy beyond 20 visits requires prior authorization.",
        category=DocumentCategory.prior_authorization,
        plan_types=[PlanType.medicare_advantage],
    )
    return SearchResult(
        query_id=query_id,
        matches=[ChunkMatch(chunk=chunk, similarity_score=0.88)],
        total_chunks_searched=50,
        search_time_ms=12.5,
    )


def test_generates_valid_policy_response(make_chunk, fake_bedrock):
    gen = PolicyAnswerer(bedrock_client=fake_bedrock(MOCK_LLM_RESPONSE))
    query = SearchQuery(
        question="What is the prior auth process for PT?",
        plan_type=PlanType.medicare_advantage,
    )
    result = gen.ask(query, _search_result(make_chunk, query.query_id))

    assert isinstance(result, PolicyResponse)
    assert result.query_id == query.query_id
    assert len(result.citations) >= 1
    assert result.confidence == 0.92
    assert result.caveat is None


def test_rejects_citation_outside_retrieved_excerpt(make_chunk, fake_bedrock):
    bad_response = {
        **MOCK_LLM_RESPONSE,
        "citations": [
            {
                "doc_title": "Another Policy",
                "section": "Different Section",
                "doc_id": "POL-999",
            }
        ],
    }
    gen = PolicyAnswerer(bedrock_client=fake_bedrock(bad_response))
    query = SearchQuery(question="What is the prior auth process for PT?")

    with pytest.raises(ValueError, match="outside the retrieved excerpts"):
        gen.ask(query, _search_result(make_chunk, query.query_id))


def test_handles_markdown_fences(make_chunk):
    wrapped = "```json\n%s\n```" % json.dumps(MOCK_LLM_RESPONSE)
    mock = MagicMock()
    body = BytesIO(
        json.dumps(
            {"content": [{"type": "text", "text": wrapped}], "stop_reason": "end_turn"}
        ).encode()
    )
    mock.invoke_model.return_value = {"body": body}

    gen = PolicyAnswerer(bedrock_client=mock)
    query = SearchQuery(question="What is the prior auth process for PT?")
    result = gen.ask(query, _search_result(make_chunk, query.query_id))
    assert isinstance(result, PolicyResponse)


def test_handles_unclosed_markdown_fence(make_chunk):
    wrapped = "```json\n%s" % json.dumps(MOCK_LLM_RESPONSE)
    mock = MagicMock()
    body = BytesIO(
        json.dumps(
            {"content": [{"type": "text", "text": wrapped}], "stop_reason": "end_turn"}
        ).encode()
    )
    mock.invoke_model.return_value = {"body": body}

    gen = PolicyAnswerer(bedrock_client=mock)
    query = SearchQuery(question="What is the prior auth process for PT?")
    result = gen.ask(query, _search_result(make_chunk, query.query_id))
    assert isinstance(result, PolicyResponse)


def test_raises_on_invalid_json(make_chunk):
    mock = MagicMock()
    body = BytesIO(
        json.dumps(
            {
                "content": [{"type": "text", "text": "This is not valid JSON"}],
                "stop_reason": "end_turn",
            }
        ).encode()
    )
    mock.invoke_model.return_value = {"body": body}

    gen = PolicyAnswerer(bedrock_client=mock)
    query = SearchQuery(question="What is the prior auth process for PT?")
    with pytest.raises((ValidationError, json.JSONDecodeError)):
        gen.ask(query, _search_result(make_chunk, query.query_id))


def test_raises_when_content_list_missing(make_chunk):
    mock = MagicMock()
    body = BytesIO(json.dumps({"stop_reason": "end_turn"}).encode())
    mock.invoke_model.return_value = {"body": body}

    gen = PolicyAnswerer(bedrock_client=mock)
    query = SearchQuery(question="What is the prior auth process for PT?")
    with pytest.raises(ValueError, match="missing content list"):
        gen.ask(query, _search_result(make_chunk, query.query_id))


def test_raises_when_text_field_missing(make_chunk):
    mock = MagicMock()
    body = BytesIO(
        json.dumps({"content": [{"type": "text"}], "stop_reason": "end_turn"}).encode()
    )
    mock.invoke_model.return_value = {"body": body}

    gen = PolicyAnswerer(bedrock_client=mock)
    query = SearchQuery(question="What is the prior auth process for PT?")
    with pytest.raises(ValueError, match="missing text field"):
        gen.ask(query, _search_result(make_chunk, query.query_id))


def test_citation_fields_pinned_to_chunk_metadata(make_chunk, fake_bedrock):
    drifted = {
        **MOCK_LLM_RESPONSE,
        "citations": [
            {
                "doc_title": "prior authorization policy",  # wrong case
                "section": "Services Requiring Prior Authorization",
                "doc_id": "POL-002",
            }
        ],
    }
    gen = PolicyAnswerer(bedrock_client=fake_bedrock(drifted))
    query = SearchQuery(question="What is the prior auth process for PT?")
    result = gen.ask(query, _search_result(make_chunk, query.query_id))

    assert result.citations[0].doc_title == "Prior Authorization Policy"
    assert result.citations[0].section == "Services Requiring Prior Authorization"


def test_empty_matches_returns_stub():
    gen = PolicyAnswerer(bedrock_client=MagicMock())
    query = SearchQuery(question="What is the prior auth process for PT?")
    empty_result = SearchResult(
        query_id=query.query_id,
        matches=[],
        total_chunks_searched=50,
        search_time_ms=5.0,
    )

    response = gen.ask(query, empty_result)

    assert isinstance(response, PolicyResponse)
    assert response.confidence == 0.0
    assert response.citations == []
    assert response.caveat == "No matching documents found in the knowledge base."
    gen._bedrock.invoke_model.assert_not_called()
