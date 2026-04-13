"""Orchestrates the 6-step query pipeline: PHI scan -> retrieve -> generate -> caveat -> PHI scan -> audit."""

import logging
from dataclasses import dataclass
from typing import Optional

from audit import AuditLogger
from engine.generator import PolicyAnswerer
from engine.redactor import PHIDetector
from engine.retriever import Retriever
from schema import PolicyResponse, SearchQuery

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    response: PolicyResponse
    input_phi_count: int
    output_phi_count: int


class Pipeline:

    def __init__(
        self,
        retriever: Retriever,
        answerer: Optional[PolicyAnswerer] = None,
        phi_detector: Optional[PHIDetector] = None,
        audit_logger: Optional[AuditLogger] = None,
    ):
        self.retriever = retriever
        self.answerer = answerer or PolicyAnswerer()
        self.phi = phi_detector or PHIDetector()
        self.audit = audit_logger or AuditLogger()

    def run(self, query: SearchQuery) -> PipelineResult:
        self.audit.log("query_received", query.query_id, question=query.question)

        # 1. PHI scan on input
        masked_q, phi_in = self.phi.scan_and_mask(query.question)
        self.audit.log("phi_query_scan", query.query_id, phi_found=len(phi_in))
        if phi_in:
            logger.warning("PHI in query — masked %d entities", len(phi_in))
            query.question = masked_q

        # 2. Retrieve
        search_result = self.retriever.retrieve(query)
        self.audit.log(
            "retrieval_complete",
            query.query_id,
            matches=len(search_result.matches),
            search_time_ms=search_result.search_time_ms,
        )

        # 3. Generate
        response = self.answerer.ask(query, search_result)
        self.audit.log("llm_generation", query.query_id, confidence=response.confidence)

        # 4. Low-confidence caveat
        if self.retriever.is_low_confidence(search_result):
            response.caveat = (
                "Low confidence — retrieved documents may not fully address "
                "this question. Please verify with a supervisor."
            )

        # 5. PHI scan on output
        masked_a, phi_out = self.phi.scan_and_mask(response.answer)
        if phi_out:
            response.answer = masked_a
        self.audit.log("phi_output_scan", query.query_id, phi_found=len(phi_out))

        # 6. Audit completion
        self.audit.log("response_delivered", query.query_id)

        return PipelineResult(
            response=response,
            input_phi_count=len(phi_in),
            output_phi_count=len(phi_out),
        )
