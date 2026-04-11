import json

import boto3

from config import AWS_REGION, EMBEDDING_DIMENSION, EMBEDDING_MODEL_ID


class EmbeddingClient:
    """Bedrock Titan Text Embeddings v2."""

    def __init__(self, bedrock_client=None):
        self._client = bedrock_client or boto3.client(
            "bedrock-runtime", region_name=AWS_REGION
        )
        self.model_id = EMBEDDING_MODEL_ID
        self.dim = EMBEDDING_DIMENSION

    @property
    def dimension(self):
        return self.dim

    def embed_text(self, text: str) -> list[float]:
        resp = self._client.invoke_model(
            modelId=self.model_id,
            contentType="application/json",
            accept="application/json",
            body=json.dumps({"inputText": text}),
        )
        return json.loads(resp["body"].read())["embedding"]

    def embed_batch(self, texts):
        # Titan has no batch API — fine for demo-sized corpora
        return [self.embed_text(t) for t in texts]
