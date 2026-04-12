"""Embed the question, search FAISS, return a SearchResult."""

import logging
import time

from config import CONFIDENCE_THRESHOLD, OVERFETCH_MULTIPLIER
from engine.embeddings import EmbeddingClient
from engine.store import VectorStore
from schema import ChunkMatch, SearchQuery, SearchResult

logger = logging.getLogger(__name__)


class Retriever:

    def __init__(self, embedding_client: EmbeddingClient, vector_store: VectorStore):
        self.embedder = embedding_client
        self.store = vector_store

    def retrieve(self, query: SearchQuery) -> SearchResult:
        start = time.time()

        qvec = self.embedder.embed_text(query.question)
        raw = self.store.search(
            query_vector=qvec,
            top_k=query.top_k,
            plan_type_filter=query.plan_type,
            overfetch_multiplier=OVERFETCH_MULTIPLIER,
        )
        if not raw:
            logger.info(
                "No retrieval matches for query_id=%s (plan_type=%s)",
                query.query_id,
                query.plan_type,
            )

        matches = [
            ChunkMatch(chunk=chunk, similarity_score=max(0.0, min(1.0, score)))
            for chunk, score in raw
        ]
        matches = self._apply_score_floor(matches, query.query_id)

        return SearchResult(
            query_id=query.query_id,
            matches=matches,
            total_chunks_searched=self.store.size,
            search_time_ms=round((time.time() - start) * 1000, 2),
        )

    def _apply_score_floor(
        self, matches: list[ChunkMatch], query_id: str
    ) -> list[ChunkMatch]:
        kept = [m for m in matches if m.similarity_score >= CONFIDENCE_THRESHOLD]
        if len(kept) < len(matches):
            logger.info(
                "Score floor dropped %d/%d matches for query_id=%s (threshold=%.2f)",
                len(matches) - len(kept),
                len(matches),
                query_id,
                CONFIDENCE_THRESHOLD,
            )
        return kept if kept else matches[:1]

    @staticmethod
    def is_low_confidence(result: SearchResult) -> bool:
        if not result.matches:
            logger.debug(
                "Low confidence: query_id=%s had no retrieval matches",
                result.query_id,
            )
            return True
        top_score = result.matches[0].similarity_score
        is_low = top_score < CONFIDENCE_THRESHOLD
        logger.debug(
            "Confidence check: query_id=%s top_score=%.3f threshold=%.3f low=%s",
            result.query_id,
            top_score,
            CONFIDENCE_THRESHOLD,
            is_low,
        )
        return is_low
