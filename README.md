# Policy/Benefit/Workflow Search Assistant

A RAG-based search assistant that provides contact center agents instant, cited answers from policy documents — eliminating the need to navigate multiple applications to resolve a single inquiry.

## Problem Statement

Healthcare contact center agents currently navigate 5-7 disconnected systems to answer member questions about benefits, prior authorization, claims, and provider networks. Estimated average handle time: 8-12 minutes per call. This assistant consolidates policy knowledge into a single semantic search interface.

## Architecture

```
[Agent types question]
        │
   (1) PHI SCAN QUERY ──── Regex masks any PHI in the agent's question
        │
   (2) EMBED QUERY ─────── Bedrock Titan → 1024-dim vector
        │
   (3) RETRIEVE ─────────── FAISS similarity search (over-fetch 3×, filter, rank)
        │
   (4) PHI SCAN CONTEXT ── Scan retrieved chunks for PHI before LLM sees them
        │                   (Bedrock Guardrails stand-in)
        │
   (5) GENERATE ANSWER ──── Retrieved chunks + query → Bedrock Claude
        │                   → Pydantic-validated PolicyResponse with citations
        │
   (6) PHI SCAN OUTPUT ──── Defense-in-depth: scan LLM answer for PHI leakage
        │
   (7) RETURN + AUDIT ───── Cited answer → agent; every step → audit_log.jsonl
```

## Key Design Decisions

| Decision | Choice | Why |
|----------|--------|-----|
| **Embedding model** | Bedrock Titan V2 | Data sovereignty — embeddings generated within AWS VPC. Same billing/IAM as rest of stack. Avoids requiring a separate third-party BAA. |
| **Vector store** | FAISS (IndexFlatIP) | Runs in-VPC, exact search in microseconds at 50-100 chunks. Production: IndexIVFFlat at 100K+ or pgvector for ACID. |
| **Chunking** | Structure-aware (##/### headers) | Fixed-size chunking splits mid-paragraph → LLM hallucinates missing context. Section-aware chunks preserve semantic boundaries. |
| **PHI protection** | Deterministic regex | Auditable, explainable, zero dependencies. Layer Comprehend Medical in production for clinical entities. |
| **Similarity metric** | Cosine (IP on L2-normalized) | Standard for text embeddings; normalized vectors make inner product = cosine. |
| **LLM call pattern** | Single call, structured JSON output | Latency: 1 round-trip. Cost: 1× tokens. Claude handles synthesis + citation + confidence in one pass. |

## Project Structure

```
├── search.py                   CLI: single query search (entry point)
├── agent.py                    Strands Agent: agentic tool-use (entry point)
├── server.py                   FastAPI server: REST API (entry point)
├── main.py                     Demo runner: 5 sample queries
├── ingest.py                   CLI: build FAISS index from policy docs
├── pipeline.py                 Seven-step pipeline orchestrator
├── config.py                   All tunable parameters
├── schema.py                   Pydantic models (documents, queries, responses)
├── audit.py                    Append-only JSONL audit logger
├── pyproject.toml              Pytest config
├── Dockerfile                  Container build
├── requirements.txt            Python dependencies
├── engine/
│   ├── __init__.py             Facade exports
│   ├── loader.py               Markdown loading + structure-aware chunking
│   ├── embeddings.py           Bedrock Titan embedding client
│   ├── store.py                FAISS index + metadata sidecar
│   ├── retriever.py            Query → embed → search → filter → rank
│   ├── generator.py            Context assembly + Bedrock Claude → PolicyResponse
│   ├── redactor.py             PHI/PII scan + masking
│   └── prompts.py              System + user prompts
├── data/policy_documents/      5 realistic Medicare policy documents
├── index/                      Pre-built FAISS index
└── tests/                      Full test suite across 10 test files
```

## Quick Start

```bash
# Requires Python 3.12+
pip install -r requirements.txt

# Build the FAISS index from policy documents
python ingest.py

# Run the full demo (5 sample queries)
python main.py

# Three entry points:

# 1. CLI search
python search.py "What is the prior auth process for physical therapy?" --plan-type medicare_advantage

# 2. Strands Agent (agentic tool-use pattern)
# Uses a tool-use loop: the agent decides when to call search, refine, or answer.
python agent.py "What is the prior auth process for physical therapy?"

# 3. FastAPI server
uvicorn server:app --port 8000
# Then: curl -X POST http://localhost:8000/query -H 'Content-Type: application/json' -d '{"question": "..."}'

# Note: main.py / search.py / server.py require AWS credentials with Bedrock access.
# Tests run fully offline — no AWS credentials needed.

# Or run with Docker
docker build -t policy-search .

# Run the demo (default CMD) — mount local AWS creds
docker run --rm -v ~/.aws:/root/.aws:ro -e AWS_PROFILE=your-profile-name policy-search

# Run the FastAPI server
docker run --rm -v ~/.aws:/root/.aws:ro -e AWS_PROFILE=your-profile-name -p 8000:8000 policy-search uvicorn server:app --host 0.0.0.0 --port 8000
# Query the server
# curl -X POST http://localhost:8000/query \
#   -H 'Content-Type: application/json' \
#   -d '{"question": "What is the prior auth process for physical therapy?"}'

# Run tests inside the container
docker run --rm policy-search python -m pytest tests/ -v
```

## AWS Credentials

Running the demo (`main.py`), CLI search (`search.py`), FastAPI server (`server.py`), and agent (`agent.py`) requires AWS credentials with Amazon Bedrock access. The pre-built FAISS index is included in the repo, so you only need credentials for the embedding and LLM calls at query time.

### Required IAM permissions

Your AWS profile needs the `AmazonBedrockFullAccess` managed policy (or equivalent) to invoke:
- `bedrock-runtime:InvokeModel` for both the embedding model (Titan Text Embeddings v2) and the answer model (Claude Sonnet 4)

### Setup

```bash
# Option 1: AWS CLI profile (recommended)
export AWS_PROFILE=your-profile-name

# Option 2: Environment variables
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_REGION=us-east-1  # default if not set
```

### What works without credentials

| Component | AWS Required? |
|-----------|--------------|
| `pytest tests/ -v` | No — all tests use mock Bedrock clients |
| `python ingest.py` | Yes — calls Bedrock Titan for embeddings |
| `python main.py` | Yes — queries use Bedrock for embedding + LLM |
| `python search.py "..."` | Yes — same as above |
| `uvicorn server:app` | No at startup; Yes for `/query` endpoint |
| `python agent.py "..."` | Yes — uses Bedrock via Strands |

## Running Tests

```bash
python -m pytest tests/ -v
```

All tests run offline using mock Bedrock clients — no AWS credentials required for testing.

## Sample Policy Documents

| Document | Category | Content |
|----------|----------|---------|
| `medicare_benefits_summary.md` | Benefits | PT coverage, mental health, DME, preventive care |
| `prior_authorization_policy.md` | Prior Auth | PA-required services, submission process, turnaround times |
| `claims_denial_workflow.md` | Claims | Denial codes (CO-4/16/29/96/97/197), agent scripts, appeal deadlines |
| `formulary_drug_coverage.md` | Formulary | Tier structure, step therapy, quantity limits, Part D donut hole |
| `provider_network_rules.md` | Network | In-network vs OON, emergency coverage, continuity of care |

## Production Considerations

- **Scaling embeddings:** Swap sequential `embed_batch` for SageMaker batch transform at 10K+ chunks
- **Scaling vector search:** Move from IndexFlatIP to OpenSearch Serverless (SharePoint connector, managed scaling) or pgvector for ACID/SQL joins
- **PHI protection:** Layer Amazon Comprehend Medical for clinical entity detection beyond regex patterns
- **Monitoring:** Integrate CloudWatch metrics for latency, confidence distribution, and PHI detection rates
- **Multi-tenancy:** Add tenant_id to metadata sidecar for client isolation within shared index
- **CI/CD:** Run `pytest tests/ -v` in pipeline; gate merges on passing tests and coverage thresholds

## HIPAA Compliance

- PHI scanned at input, retrieved context, AND output (defense-in-depth)
- All pipeline steps logged to append-only JSONL audit trail
- Embeddings generated within AWS VPC (no data egress)
- FAISS index runs in-process (no third-party vector DB BAA)
- Deterministic PHI masking for auditability
