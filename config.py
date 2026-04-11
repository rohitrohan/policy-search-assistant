import os
from pathlib import Path

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "us.anthropic.claude-sonnet-4-20250514-v1:0")
EMBEDDING_MODEL_ID = os.getenv("BEDROCK_EMBEDDING_MODEL_ID", "amazon.titan-embed-text-v2:0")
EMBEDDING_DIMENSION = 1024
MAX_TOKENS = 2048
TEMPERATURE = 0.0  # keep answers reproducible for audits
TOP_K = 5
OVERFETCH_MULTIPLIER = 3
CONFIDENCE_THRESHOLD = 0.65
SINGLE_EXCERPT_CONFIDENCE_CAP = 0.75  # cap when < MIN_EXCERPT_COUNT matches
MIN_EXCERPT_COUNT = 2
QUERY_ID_LENGTH = 8
BEDROCK_API_VERSION = "bedrock-2023-05-31"
CHUNK_SIZE = 1500
CHUNK_OVERLAP = 200

_ROOT = Path(__file__).parent
DATA_DIR = str(_ROOT / "data" / "policy_documents")
INDEX_DIR = str(_ROOT / "index")
OUTPUT_DIR = str(_ROOT / "output")
AUDIT_LOG_PATH = str(_ROOT / "output" / "audit_log.jsonl")
FAISS_INDEX_FILENAME = "faiss.index"
METADATA_FILENAME = "metadata.json"
