"""Chunk policy docs, embed them, and save a FAISS index."""

import argparse
import logging
import time

from audit import EVENT_INGEST_DONE, EVENT_INGEST_START, AuditLogger
from config import DATA_DIR, EMBEDDING_DIMENSION, INDEX_DIR
from engine import EmbeddingClient, VectorStore, load_all_documents

logger = logging.getLogger(__name__)


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    parser = argparse.ArgumentParser(description="Build FAISS index from policy documents")
    parser.add_argument("--data-dir", default=DATA_DIR, help="Folder with policy markdown")
    parser.add_argument("--index-dir", default=INDEX_DIR, help="Where to write the index")
    args = parser.parse_args()

    audit = AuditLogger()
    start = time.time()

    docs, chunks = load_all_documents(args.data_dir)
    logger.info("Loaded %d docs, %d chunks from %s", len(docs), len(chunks), args.data_dir)
    audit.log(
        EVENT_INGEST_START,
        query_id="ingest",
        doc_count=len(docs),
        chunk_count=len(chunks),
    )

    embedder = EmbeddingClient()
    # section_header + body gives the model a bit of hierarchy to latch onto
    texts = [f"{c.section_header}: {c.text}" for c in chunks]
    embeddings = embedder.embed_batch(texts)
    audit.log("embeddings_generated", query_id="ingest", embedding_count=len(embeddings))

    store = VectorStore(dimension=EMBEDDING_DIMENSION)
    store.add(chunks, embeddings)
    store.save(args.index_dir)

    elapsed = time.time() - start
    logger.info("Wrote %d vectors to %s in %.1fs", store.size, args.index_dir, elapsed)
    audit.log(EVENT_INGEST_DONE, query_id="ingest", elapsed_seconds=round(elapsed, 2))


if __name__ == "__main__":
    main()
