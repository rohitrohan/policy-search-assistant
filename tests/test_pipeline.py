"""Pipeline orchestration tests."""

import json

from unittest.mock import MagicMock

from audit import AuditLogger
from pipeline import Pipeline
from schema import (
    ChunkMatch,
    Citation,
    PolicyResponse,
    SearchResult,
)


def _build_pipeline(make_chunk, tmp_path, answerer_response=None):
    """Wire up a Pipeline with fully mocked components."""
    chunk = make_chunk()
    store = MagicMock()
    embedder = MagicMock()
    embedder.embed.return_value = [0.0] * 1024
    store.size = 1

    retriever_mock = MagicMock()
    retriever_mock.retrieve.return_value = SearchResult(
        query_id="test1234",
        matches=[ChunkMatch(chunk=chunk, similarity_score=0.85)],
        total_chunks_searched=10,
        search_time_ms=1.5,
    )
    retriever_mock.is_low_confidence.return_value = False

    default_response = PolicyResponse(
        query_id="test1234",
        question="test question",
        answer="Physical therapy is covered for 30 visits per year.",
        citations=[Citation(doc_title="Test Document", section="Test Section", doc_id="POL-001")],
        confidence=0.92,
        plan_type_scope="medicare_advantage",
    )
    answerer = MagicMock()
    answerer.ask.return_value = answerer_response or default_response

    audit = AuditLogger(log_path=tmp_path / "audit.jsonl")

    pipe = Pipeline(store, embedder=embedder, answerer=answerer, audit=audit)
    # Replace the internally-created retriever with our mock
    pipe.retriever = retriever_mock

    return pipe, tmp_path / "audit.jsonl"


def test_pipeline_runs_full_flow(make_chunk, tmp_path):
    pipe, audit_path = _build_pipeline(make_chunk, tmp_path)
    response = pipe.run("test question")

    # Single excerpt → pipeline caps confidence at SINGLE_EXCERPT_CONFIDENCE_CAP
    assert response.confidence == 0.75
    assert response.caveat == "Answer based on a single policy excerpt."
    assert response.answer.startswith("Physical therapy")

    lines = audit_path.read_text().strip().split("\n")
    events = [json.loads(l)["event_type"] for l in lines]
    assert events == [
        "query_received",
        "phi_query_scan",
        "retrieval_complete",
        "phi_context_scan",
        "llm_generation",
        "phi_output_scan",
        "response_delivered",
    ]


def test_pipeline_masks_phi_in_question(make_chunk, tmp_path):
    pipe, _ = _build_pipeline(make_chunk, tmp_path)
    pipe.run("Coverage for SSN 123-45-6789?")

    # The retriever should have been called (question gets masked before retrieval)
    call_args = pipe.retriever.retrieve.call_args[0][0]
    assert "123-45-6789" not in call_args.question
    assert "[SSN_REDACTED]" in call_args.question


def test_pipeline_masks_phi_in_answer(make_chunk, tmp_path):
    resp = PolicyResponse(
        query_id="test1234",
        question="test question",
        answer="Contact member at SSN 123-45-6789 for details on coverage.",
        citations=[Citation(doc_title="Test Document", section="Test Section", doc_id="POL-001")],
        confidence=0.90,
        plan_type_scope="all",
    )
    pipe, _ = _build_pipeline(make_chunk, tmp_path, answerer_response=resp)
    result = pipe.run("test question")

    assert "123-45-6789" not in result.answer
    assert "[SSN_REDACTED]" in result.answer


def test_pipeline_masks_phi_in_retrieved_context(make_chunk, tmp_path):
    """Retrieved chunks containing PHI are masked before the LLM sees them."""
    pipe, _ = _build_pipeline(make_chunk, tmp_path)

    # Inject PHI into the chunk that the retriever returns
    pipe.retriever.retrieve.return_value.matches[0].chunk.text = (
        "Member SSN 123-45-6789 is enrolled in Plan A."
    )
    pipe.run("test question")

    # The answerer should have received masked context
    call_args = pipe.answerer.ask.call_args
    result_arg = call_args[0][1]  # second positional arg is SearchResult
    chunk_text = result_arg.matches[0].chunk.text
    assert "123-45-6789" not in chunk_text
    assert "[SSN_REDACTED]" in chunk_text


def test_pipeline_adds_caveat_on_low_confidence(make_chunk, tmp_path):
    pipe, _ = _build_pipeline(make_chunk, tmp_path)
    # Add a second match so the single-excerpt cap doesn't set its own caveat first
    matches = pipe.retriever.retrieve.return_value.matches
    matches.append(ChunkMatch(chunk=make_chunk(), similarity_score=0.80))
    pipe.retriever.is_low_confidence.return_value = True
    result = pipe.run("test question")

    assert result.caveat is not None
    assert "Low confidence" in result.caveat
