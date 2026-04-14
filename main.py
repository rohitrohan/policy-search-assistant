#!/usr/bin/env python3
"""Demo: run the five sample queries against the FAISS index (or rebuild first with --rebuild)."""

import argparse
import logging

from config import DATA_DIR, EMBEDDING_DIMENSION, INDEX_DIR
from engine import (
    EmbeddingClient,
    VectorStore,
    load_all_documents,
)
from pipeline import Pipeline

logger = logging.getLogger(__name__)

# questions a contact-center agent might actually type mid-call
SAMPLE_QUERIES = [
    ("What is the prior authorization process for physical therapy?", "medicare_advantage"),
    ("What are the copays for mental health services?", None),
    ("A member's claim was denied with code CO-197. What should I tell them?", None),
    ("What is the formulary tier structure and what are the copays for generic drugs?", "medicare_part_d"),
    ("A member's doctor is leaving the network. What are their options?", "medicare_advantage"),
]

SEP = "=" * 60


def build_index():
    docs, chunks = load_all_documents(DATA_DIR)
    logger.info("Loaded %d docs, %d chunks from %s", len(docs), len(chunks), DATA_DIR)

    embedder = EmbeddingClient()
    texts = [f"{c.section_header}: {c.text}" for c in chunks]
    embeddings = embedder.embed_batch(texts)

    store = VectorStore(dimension=EMBEDDING_DIMENSION)
    store.add(chunks, embeddings)
    store.save(INDEX_DIR)
    logger.info("Wrote %d vectors to %s", store.size, INDEX_DIR)
    return store, embedder


def run_queries(store: VectorStore, embedder: EmbeddingClient):
    pipe = Pipeline(store, embedder=embedder)

    for i, (question, pt_raw) in enumerate(SAMPLE_QUERIES, 1):
        response = pipe.run(question, plan_type=pt_raw)

        cite_lines = [
            f"  [{c.doc_id}] {c.doc_title} > {c.section}" for c in response.citations
        ]
        caveat_line = f"Caveat: {response.caveat}\n" if response.caveat else ""
        print(f"""
{SEP}
Query {i}/{len(SAMPLE_QUERIES)}: {response.question}
Plan Scope: {response.plan_type_scope}
Confidence: {response.confidence:.0%}
{caveat_line}
{response.answer}

Citations:
{chr(10).join(cite_lines)}
{SEP}""")


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    parser = argparse.ArgumentParser(description="Policy Search Assistant demo")
    parser.add_argument("--rebuild", action="store_true", help="Re-embed docs before querying")
    args = parser.parse_args()

    if args.rebuild:
        store, embedder = build_index()
        run_queries(store, embedder)
        return

    try:
        store = VectorStore.load(INDEX_DIR)
    except FileNotFoundError:
        logger.warning("No index at %s — rebuilding", INDEX_DIR)
        store, embedder = build_index()
        run_queries(store, embedder)
        return

    run_queries(store, EmbeddingClient())


if __name__ == "__main__":
    main()
