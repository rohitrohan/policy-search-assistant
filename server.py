#!/usr/bin/env python3
"""FastAPI server exposing the policy-search pipeline over HTTP."""

import logging
from functools import lru_cache
from typing import Optional

from fastapi import FastAPI
from pydantic import BaseModel

from config import INDEX_DIR
from engine import VectorStore
from pipeline import Pipeline
from schema import PolicyResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = FastAPI(title="Policy Search Assistant", version="1.0.0")


@lru_cache(maxsize=1)
def _get_pipeline():
    return Pipeline(VectorStore.load(INDEX_DIR))


class QueryRequest(BaseModel):
    question: str
    plan_type: Optional[str] = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/query", response_model=PolicyResponse)
def handle_query(req: QueryRequest):
    return _get_pipeline().run(req.question, plan_type=req.plan_type)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
