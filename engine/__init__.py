"""Engine facade — public API for the policy-search pipeline.

Production: introduce Protocol types (VectorStoreProtocol, EmbeddingProtocol)
so OpenSearch, Guardrails, and CloudWatch implementations swap in via the same
constructor-injection pattern used here for testing.
"""

from .embeddings import EmbeddingClient
from .generator import PolicyAnswerer
from .loader import load_all_documents, load_document
from .prompts import SYSTEM_PROMPT, build_search_prompt
from .redactor import PHIDetector
from .retriever import Retriever
from .store import VectorStore
