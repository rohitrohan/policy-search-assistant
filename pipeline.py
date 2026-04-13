"""Seven-step policy-search pipeline: PHI scan -> embed -> retrieve -> PHI scan context -> generate -> PHI scan -> audit."""

from __future__ import annotations

import logging

from audit import (
    EVENT_DELIVERED,
    EVENT_GENERATION,
    EVENT_PHI_CONTEXT,
    EVENT_PHI_OUTPUT,
    EVENT_PHI_SCAN,
    EVENT_QUERY_RECEIVED,
    EVENT_RETRIEVAL,
    AuditLogger,
)
from config import MIN_EXCERPT_COUNT, SINGLE_EXCERPT_CONFIDENCE_CAP
from engine import EmbeddingClient, PHIDetector, PolicyAnswerer, Retriever, VectorStore
from schema import PlanType, PolicyResponse, SearchQuery

logger = logging.getLogger(__name__)


class Pipeline:

    def __init__(self, store, embedder=None, answerer=None, phi=None, audit=None):
        self.phi = phi or PHIDetector()
        self.audit = audit or AuditLogger()
        self.retriever = Retriever(embedder or EmbeddingClient(), store)
        self.answerer = answerer or PolicyAnswerer()

    def run(self, question: str, plan_type: str | None = None, top_k: int = 5) -> PolicyResponse:
        pt = PlanType(plan_type) if plan_type else None
        query = SearchQuery(question=question, plan_type=pt, top_k=top_k)
        self.audit.log(EVENT_QUERY_RECEIVED, query.query_id, question=question)

        # Step 1: PHI scan input
        masked, phi_in = self.phi.scan_and_mask(question)
        self.audit.log(EVENT_PHI_SCAN, query.query_id, phi_found=len(phi_in))
        if phi_in:
            logger.warning("PHI in query — masked %d entities", len(phi_in))
            query.question = masked

        # Step 2-3: Embed + Retrieve
        result = self.retriever.retrieve(query)
        self.audit.log(
            EVENT_RETRIEVAL,
            query.query_id,
            matches=len(result.matches),
            search_time_ms=result.search_time_ms,
        )

        # Step 4: PHI scan retrieved context (Bedrock Guardrails stand-in)
        for match in result.matches:
            masked_text, phi_ctx = self.phi.scan_and_mask(match.chunk.text)
            if phi_ctx:
                match.chunk.text = masked_text
                logger.info("PHI masked in retrieved chunk %s", match.chunk.chunk_id)
        self.audit.log(EVENT_PHI_CONTEXT, query.query_id, chunks_scanned=len(result.matches))

        # Step 5: Generate
        response = self.answerer.ask(query, result)

        # Business rule: cap confidence when backed by fewer than MIN_EXCERPT_COUNT matches.
        if len(result.matches) < MIN_EXCERPT_COUNT and response.confidence > SINGLE_EXCERPT_CONFIDENCE_CAP:
            response.confidence = SINGLE_EXCERPT_CONFIDENCE_CAP
            if response.caveat is None:
                response.caveat = "Answer based on a single policy excerpt."

        self.audit.log(EVENT_GENERATION, query.query_id, confidence=response.confidence)

        if self.retriever.is_low_confidence(result) and response.caveat is None:
            response.caveat = (
                "Low confidence — retrieved documents may not fully address "
                "this question. Please verify with a supervisor."
            )

        # Step 6: PHI scan output
        masked_answer, phi_out = self.phi.scan_and_mask(response.answer)
        if phi_out:
            response.answer = masked_answer
        self.audit.log(EVENT_PHI_OUTPUT, query.query_id, phi_found=len(phi_out))

        # Step 7: Audit & return
        self.audit.log(EVENT_DELIVERED, query.query_id)
        return response
