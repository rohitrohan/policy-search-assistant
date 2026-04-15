#!/usr/bin/env python3
"""Strands Agents SDK wrapper around the policy-search pipeline."""

import logging
import sys
from functools import lru_cache

from strands import Agent, tool
from strands.models import BedrockModel

from config import AWS_REGION, INDEX_DIR, MAX_TOKENS, MODEL_ID, TEMPERATURE
from engine import VectorStore
from pipeline import Pipeline

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_pipeline():
    return Pipeline(VectorStore.load(INDEX_DIR))


@tool
def search_policies(question: str, plan_type: str = None) -> str:
    """Search healthcare policy documents and return a grounded answer.

    Args:
        question: The policy question to answer.
        plan_type: Optional plan filter — one of medicare_advantage,
                   medicare_part_d, medicaid, commercial, or all.

    Returns:
        A formatted answer with citations and confidence score.
    """
    response = _get_pipeline().run(question, plan_type=plan_type)
    return response.format_response()


# Build the Strands agent
model = BedrockModel(
    model_id=MODEL_ID,
    region_name=AWS_REGION,
    max_tokens=MAX_TOKENS,
    temperature=TEMPERATURE,
)

agent = Agent(
    model=model,
    tools=[search_policies],
    system_prompt=(
        "You are a healthcare policy assistant. Use the search_policies tool "
        "to answer questions about insurance plan policies, benefits, claims, "
        "formulary, and prior-authorization rules. Always cite your sources."
    ),
)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python agent.py 'your policy question here'")
        sys.exit(1)
    question = " ".join(sys.argv[1:])
    result = agent(question)
    print(result)
