"""Embedder (ticket 08): any OpenAI-compatible /embeddings endpoint via env.

`EMBEDDING_API_BASE` / `EMBEDDING_API_KEY` / `EMBEDDING_MODEL` — the vendor is
a config change, never a code change. The embeddings table carries per-row
model/dimensions so re-embedding with a different model is a table operation.
"""

from __future__ import annotations

import os

import httpx

EMBEDDING_API_BASE_ENV = "EMBEDDING_API_BASE"
EMBEDDING_API_KEY_ENV = "EMBEDDING_API_KEY"
EMBEDDING_MODEL_ENV = "EMBEDDING_MODEL"
DIMENSIONS = 1536  # text-embedding-3-small at full dims (ticket 08)


class EmbeddingError(RuntimeError):
    """Embedding call failed. Loud, like every pipeline failure (ticket 09)."""


class Embedder:
    """Embeds batched texts against an OpenAI-compatible endpoint."""

    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self._http_client = http_client

    def _config(self) -> tuple[str, str, str]:
        base = os.environ.get(EMBEDDING_API_BASE_ENV, "").strip()
        key = os.environ.get(EMBEDDING_API_KEY_ENV, "").strip()
        model = os.environ.get(EMBEDDING_MODEL_ENV, "text-embedding-3-small").strip()
        if not base or not key:
            raise EmbeddingError(
                f"{EMBEDDING_API_BASE_ENV}/{EMBEDDING_API_KEY_ENV} not set; cannot embed."
            )
        return base.rstrip("/"), key, model

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch; order preserved. Raises EmbeddingError on any
        transport or payload failure."""
        if not texts:
            return []
        base, key, model = self._config()
        try:
            if self._http_client is not None:
                response = self._http_client.post(
                    f"{base}/embeddings",
                    headers={"Authorization": f"Bearer {key}"},
                    json={"model": model, "input": texts},
                )
            else:
                with httpx.Client(timeout=60.0) as client:
                    response = client.post(
                        f"{base}/embeddings",
                        headers={"Authorization": f"Bearer {key}"},
                        json={"model": model, "input": texts},
                    )
            response.raise_for_status()
            payload = response.json()
            data = sorted(payload["data"], key=lambda item: item["index"])
            vectors = [item["embedding"] for item in data]
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"Embedding request failed: {exc}") from exc
        except (KeyError, TypeError, ValueError) as exc:
            raise EmbeddingError(f"Embedding response malformed: {exc}") from exc
        if len(vectors) != len(texts):
            raise EmbeddingError(f"Embedding count mismatch: sent {len(texts)}, got {len(vectors)}")
        return vectors
