import uuid
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from config import QUERY_ID_LENGTH

__all__ = [
    "DocumentCategory",
    "PlanType",
    "PolicyDocument",
    "DocumentChunk",
    "SearchQuery",
    "ChunkMatch",
    "SearchResult",
    "Citation",
    "PolicyResponse",
]


def _new_query_id() -> str:
    # Short IDs are easier to skim in logs than full UUIDs.
    return str(uuid.uuid4())[:QUERY_ID_LENGTH]


class DocumentCategory(str, Enum):
    benefits = "benefits"
    prior_authorization = "prior_authorization"
    claims = "claims"
    formulary = "formulary"
    network = "network"
    workflow = "workflow"


class PlanType(str, Enum):
    medicare_advantage = "medicare_advantage"
    medicare_part_d = "medicare_part_d"
    medicaid = "medicaid"
    commercial = "commercial"
    # Store this on chunks that apply across every line of business.
    all = "all"


class PolicyDocument(BaseModel):
    """Document metadata pulled from the markdown frontmatter."""
    doc_id: str
    title: str
    category: DocumentCategory
    plan_types: list[PlanType]
    effective_date: str
    version: str = "1.0"
    source_path: str


class DocumentChunk(BaseModel):
    """A chunk we can embed and later cite back to the source doc."""
    chunk_id: str
    doc_id: str
    title: str
    section_header: str
    text: str
    category: DocumentCategory
    plan_types: list[PlanType]
    chunk_index: int
    char_offset: int


class SearchQuery(BaseModel):
    query_id: str = Field(default_factory=_new_query_id)
    question: str = Field(min_length=5)
    plan_type: Optional[PlanType] = None
    member_state: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)


class ChunkMatch(BaseModel):
    chunk: DocumentChunk
    similarity_score: float = Field(ge=0.0, le=1.0)


class SearchResult(BaseModel):
    query_id: str
    matches: list[ChunkMatch]
    total_chunks_searched: int
    search_time_ms: float


class Citation(BaseModel):
    doc_title: str = Field(description="Document title from the retrieved excerpts")
    section: str = Field(description="Section header from the retrieved excerpts")
    doc_id: str = Field(description="Document identifier from the retrieved excerpts")


class PolicyResponse(BaseModel):
    """Structured answer returned from the model."""
    query_id: str = Field(default="")
    question: str
    answer: str = Field(min_length=10)
    citations: list[Citation] = Field(min_length=0)
    confidence: float = Field(ge=0.0, le=1.0)
    plan_type_scope: str = Field(description="Plan scope for the answer")
    caveat: Optional[str] = Field(
        default=None,
        description="Warning shown when the answer needs extra verification",
    )

    def format_response(self) -> str:
        """Format answer with confidence, caveat, and citations for display."""
        caveat = f"\nCaveat: {self.caveat}" if self.caveat else ""
        cites = "\n".join(
            f"  - {c.doc_title} > {c.section} ({c.doc_id})" for c in self.citations
        )
        return (
            f"Confidence: {self.confidence:.0%}{caveat}\n\n"
            f"{self.answer}\n\nCitations:\n{cites}"
        )
