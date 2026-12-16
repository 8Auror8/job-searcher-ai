"""Voyage AI embeddings client (HU-303)."""

from typing import Literal, Protocol

import httpx
import structlog

log = structlog.get_logger()

InputType = Literal["query", "document"]


class EmbeddingError(Exception):
    """Embeddings are not available now. Callers fall back to keyword similarity."""


class Embedder(Protocol):
    model: str

    async def embed(self, texts: list[str], input_type: InputType) -> list[list[float]]: ...


class VoyageEmbedder:
    URL = "https://api.voyageai.com/v1/embeddings"

    def __init__(
        self, api_key: str, model: str, dimensions: int, client: httpx.AsyncClient | None = None
    ) -> None:
        self.model = model
        self.dimensions = dimensions
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._client = client or httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10))

    async def embed(self, texts: list[str], input_type: InputType) -> list[list[float]]:
        body = {
            "input": texts,
            "model": self.model,
            "input_type": input_type,
            "output_dimension": self.dimensions,
            "truncation": True,
        }
        try:
            response = await self._client.post(self.URL, json=body, headers=self._headers)
        except httpx.HTTPError as exc:
            raise EmbeddingError(type(exc).__name__) from None
        if response.status_code != 200:
            raise EmbeddingError(f"HTTP {response.status_code}")
        try:
            payload = response.json()
            rows = sorted(payload["data"], key=lambda row: row["index"])
            vectors = [[float(x) for x in row["embedding"]] for row in rows]
            tokens = payload.get("usage", {}).get("total_tokens")
        except (ValueError, KeyError, TypeError, AttributeError):
            raise EmbeddingError("unexpected response format") from None
        if len(vectors) != len(texts) or any(len(v) != self.dimensions for v in vectors):
            raise EmbeddingError("unexpected number or size of vectors")
        log.info("embeddings_created", model=self.model, texts=len(texts), tokens=tokens)
        return vectors
