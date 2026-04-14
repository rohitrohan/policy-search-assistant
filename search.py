#!/usr/bin/env python3
"""CLI: one question against the saved FAISS index."""

import argparse
import logging

from config import INDEX_DIR
from engine import VectorStore
from pipeline import Pipeline
from schema import PlanType

logger = logging.getLogger(__name__)

SEP = "=" * 60


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    parser = argparse.ArgumentParser(description="Search policy documents")
    parser.add_argument("question", help="Question to search")
    parser.add_argument("--plan-type", choices=[pt.value for pt in PlanType], default=None)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--index-dir", default=INDEX_DIR)
    args = parser.parse_args()

    store = VectorStore.load(args.index_dir)
    pipe = Pipeline(store)
    response = pipe.run(args.question, plan_type=args.plan_type, top_k=args.top_k)

    formatted = response.format_response()
    if response.caveat:
        formatted = formatted.replace("Caveat:", "\u26a0 Caveat:")

    print(f"""
{SEP}
Question: {response.question}
Plan Scope: {response.plan_type_scope}
{formatted}
{SEP}
""")


if __name__ == "__main__":
    main()
