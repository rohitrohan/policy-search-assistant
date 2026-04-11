"""FAISS flat index + JSON sidecar for chunk metadata."""

import json
import logging
from pathlib import Path
from typing import Optional

import faiss
import numpy as np

from config import FAISS_INDEX_FILENAME, INDEX_DIR, METADATA_FILENAME
from schema import DocumentChunk, PlanType

logger = logging.getLogger(__name__)


# Production: replace with OpenSearch Serverless client (same add/search/save/load contract).
class VectorStore:

    def __init__(self, dimension: int):
        self.dimension = dimension
        self._index = faiss.IndexFlatIP(dimension)  # cosine after L2 norm
        self._metadata: dict[int, dict] = {}
        self._chunks: dict[int, DocumentChunk] = {}

    @property
    def size(self):
        return self._index.ntotal

    def add(self, chunks, embeddings):
        if not chunks:
            return

        vectors = np.array(embeddings, dtype=np.float32)
        faiss.normalize_L2(vectors)

        start_id = self._index.ntotal
        self._index.add(vectors)

        for i, chunk in enumerate(chunks):
            idx = start_id + i
            self._chunks[idx] = chunk
            self._metadata[idx] = {
                "chunk_id": chunk.chunk_id,
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "section_header": chunk.section_header,
                "category": chunk.category.value,
                "plan_types": [pt.value for pt in chunk.plan_types],
            }

    def search(
        self,
        query_vector,
        top_k=5,
        plan_type_filter: Optional[PlanType] = None,
        overfetch_multiplier=3,
    ):
        if self._index.ntotal == 0:
            return []

        vector = np.array([query_vector], dtype=np.float32)
        faiss.normalize_L2(vector)

        fetch_k = min(top_k * overfetch_multiplier, self._index.ntotal)
        scores, indices = self._index.search(vector, fetch_k)

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx == -1:
                continue

            chunk = self._chunks[int(idx)]

            if (
                plan_type_filter
                and plan_type_filter != PlanType.all
                and plan_type_filter not in chunk.plan_types
                and PlanType.all not in chunk.plan_types
            ):
                continue

            results.append((chunk, float(score)))
            if len(results) >= top_k:
                break

        return results

    def save(self, directory=INDEX_DIR):
        dp = Path(directory)
        dp.mkdir(parents=True, exist_ok=True)

        faiss.write_index(self._index, str(dp / FAISS_INDEX_FILENAME))

        sidecar = {
            "metadata": {str(k): v for k, v in self._metadata.items()},
            "chunks": {str(k): chunk.model_dump() for k, chunk in self._chunks.items()},
        }
        (dp / METADATA_FILENAME).write_text(
            json.dumps(sidecar, indent=2, default=str),
            encoding="utf-8",
        )
        logger.info("Saved index (%d vectors) to %s", self._index.ntotal, directory)

    @classmethod
    def load(cls, directory=INDEX_DIR):
        dp = Path(directory)
        index = faiss.read_index(str(dp / FAISS_INDEX_FILENAME))

        store = cls(index.d)
        store._index = index

        raw = json.loads((dp / METADATA_FILENAME).read_text(encoding="utf-8"))
        store._metadata = {int(k): v for k, v in raw["metadata"].items()}
        store._chunks = {
            int(k): DocumentChunk.model_validate(v)
            for k, v in raw["chunks"].items()
        }

        logger.info("Loaded index (%d vectors) from %s", store.size, directory)
        return store
