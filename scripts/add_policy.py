"""Load one short, approved policy excerpt using the configured embedding model."""

import argparse
import os

from rightofreply.db import connect
from rightofreply.embedder import DIMENSIONS, EMBEDDING_MODEL_ENV, Embedder


def add_policy(key: str, text: str) -> bool:
    """Keep cited policy text immutable. Use a distinct key for each excerpt."""
    if not key.strip() or not text.strip():
        raise ValueError("A policy key and non-empty excerpt are required.")
    with connect() as conn:
        chunk = conn.execute(
            """
            INSERT INTO chunks (corpus, document_key, seq, headline, text)
            VALUES ('org', %s, 0, %s, %s)
            ON CONFLICT (document_key, seq) DO NOTHING
            RETURNING id
            """,
            (key, key, text),
        ).fetchone()
        if chunk is None:
            return False
        vector = Embedder().embed([text])[0]
        model = os.getenv(EMBEDDING_MODEL_ENV, "text-embedding-3-small").strip()
        conn.execute(
            "INSERT INTO embeddings (chunk_id, embedding, model, dimensions) VALUES (%s,%s,%s,%s)",
            (chunk["id"], vector, model, DIMENSIONS),
        )
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key")
    parser.add_argument("excerpt")
    args = parser.parse_args()
    if add_policy(args.key, args.excerpt):
        print("Policy excerpt added.")
    else:
        print("Policy key already exists. No changes made.")
