import json
from io import BytesIO
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from config import EMBEDDING_DIMENSION
from engine.embeddings import EmbeddingClient


def _fake_bedrock(dim=EMBEDDING_DIMENSION):
    client = MagicMock()

    def invoke(modelId, contentType, accept, body):
        return {"body": BytesIO(json.dumps({"embedding": [0.1] * dim}).encode())}

    client.invoke_model.side_effect = invoke
    return client


def test_embed_text_returns_correct_dimensions():
    mock = _fake_bedrock()
    client = EmbeddingClient(bedrock_client=mock)
    result = client.embed_text("test query")
    assert len(result) == EMBEDDING_DIMENSION
    mock.invoke_model.assert_called_once()


def test_embed_batch():
    mock = _fake_bedrock()
    client = EmbeddingClient(bedrock_client=mock)
    results = client.embed_batch(["text one", "text two", "text three"])
    assert len(results) == 3
    assert all(len(r) == EMBEDDING_DIMENSION for r in results)
    assert mock.invoke_model.call_count == 3


def test_propagates_bedrock_errors():
    mock = MagicMock()
    mock.invoke_model.side_effect = ClientError(
        {"Error": {"Code": "ThrottlingException", "Message": "Rate exceeded"}},
        "InvokeModel",
    )
    client = EmbeddingClient(bedrock_client=mock)
    with pytest.raises(ClientError):
        client.embed_text("test")
