import json
from io import BytesIO
from unittest.mock import MagicMock

import numpy as np
import pytest

from engine.embeddings import EmbeddingClient
from engine.retriever import Retriever
from engine.store import VectorStore
from schema import ChunkMatch, PlanType, SearchQuery, SearchResult


def _fake_embedder(dim=128):
    client = MagicMock()

    def invoke(**kw):
        vec = np.random.randn(dim).astype(np.float32).tolist()
        return {"body": BytesIO(json.dumps({"embedding": vec}).encode())}

    client.invoke_model.side_effect = invoke
    return EmbeddingClient(bedrock_client=client)


def _seeded_store(make_chunk, dim=128, n=10):
    store = VectorStore(dimension=dim)
    chunks = [make_chunk(chunk_id=f"chunk_{i}") for i in range(n)]
    vecs = [np.random.randn(dim).astype(np.float32).tolist() for _ in range(n)]
    store.add(chunks, vecs)
    return store


def test_retrieve_returns_top_k(make_chunk):
    retriever = Retriever(_fake_embedder(), _seeded_store(make_chunk))
    query = SearchQuery(question="What is PT coverage?", top_k=3)
    result = retriever.retrieve(query)

    assert isinstance(result, SearchResult)
    assert len(result.matches) <= 3
    assert result.query_id == query.query_id
    assert result.search_time_ms > 0


def test_plan_type_scoping(make_chunk):
    store = VectorStore(dimension=128)
    ma = [make_chunk(chunk_id=f"ma_{i}", plan_types=[PlanType.medicare_advantage]) for i in range(3)]
    med = [make_chunk(chunk_id=f"med_{i}", plan_types=[PlanType.medicaid]) for i in range(3)]
    vecs = [np.random.randn(128).astype(np.float32).tolist() for _ in range(6)]
    store.add(ma + med, vecs)

    retriever = Retriever(_fake_embedder(), store)
    result = retriever.retrieve(
        SearchQuery(question="What is the coverage?", plan_type=PlanType.medicaid, top_k=10)
    )
    for match in result.matches:
        assert PlanType.medicaid in match.chunk.plan_types


def test_low_confidence_detection(make_chunk):
    low = SearchResult(
        query_id="t",
        matches=[ChunkMatch(chunk=make_chunk(chunk_id="lo"), similarity_score=0.3)],
        total_chunks_searched=10,
        search_time_ms=1.0,
    )
    assert Retriever.is_low_confidence(low) is True

    high = SearchResult(
        query_id="t",
        matches=[ChunkMatch(chunk=make_chunk(chunk_id="hi"), similarity_score=0.9)],
        total_chunks_searched=10,
        search_time_ms=1.0,
    )
    assert Retriever.is_low_confidence(high) is False


def test_score_floor_drops_low_matches(make_chunk):
    store = _seeded_store(make_chunk, n=5)
    retriever = Retriever(_fake_embedder(), store)
    query = SearchQuery(question="What is PT coverage?", top_k=5)
    result = retriever.retrieve(query)

    from config import CONFIDENCE_THRESHOLD
    for match in result.matches:
        if len(result.matches) > 1:
            assert match.similarity_score >= CONFIDENCE_THRESHOLD


def test_score_floor_keeps_at_least_one(make_chunk):
    retriever = Retriever(_fake_embedder(), _seeded_store(make_chunk, n=1))
    query = SearchQuery(question="What is PT coverage?", top_k=5)
    result = retriever.retrieve(query)
    assert len(result.matches) >= 1


def test_empty_store(make_chunk):
    store = VectorStore(dimension=128)
    result = Retriever(_fake_embedder(), store).retrieve(SearchQuery(question="Any question here?"))
    assert result.matches == []
