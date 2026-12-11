"""Keyless mock LLM providers for the README's five-minute tour: deterministic
keyword embeddings + an OpenAI-compatible drafter that returns a draft citing
real chunk text. No network, no API keys, no cost.

Run: .venv/bin/python scripts/mock_llm.py  (listens on 127.0.0.1:9911)
"""

from __future__ import annotations

import json
import re

from fastapi import FastAPI, Request

app = FastAPI()


@app.post("/embeddings")
async def embeddings(request: Request) -> dict[str, object]:
    payload = await request.json()
    vectors = []
    for text in payload["input"]:
        # Deterministic keyword vectors (mirrors the test embedder): same
        # keyword → same direction → cosine distance 0, clearing the floor.
        if "housing" in text.casefold():
            vectors.append([1.0] + [0.0] * 1535)
        else:
            vectors.append([0.0, 1.0] + [0.0] * 1534)
    return {"data": [{"index": i, "embedding": v} for i, v in enumerate(vectors)]}


@app.post("/chat/completions")
async def chat_completions(request: Request) -> dict[str, object]:
    payload = await request.json()
    user_prompt = payload["messages"][1]["content"]

    # Harvest chunk ids + texts from *this* prompt's grounding lines only.
    # (Process-wide retention would let a draft cite a chunk from an earlier,
    # unrelated request — and the citation gate checks against the database,
    # so such a citation could pass verification.)
    news_texts: dict[int, str] = {}
    for match in re.finditer(r"chunk (\d+) \[(news|org)\] \(datamarked\): (.*)", user_prompt):
        if match.group(2) == "news":
            news_texts[int(match.group(1))] = match.group(3)

    # A news chunk from this prompt is the one to cite (verbatim, so the
    # mechanical gate passes). Strip datamark separators for the citation.
    if news_texts:
        chunk_id = max(news_texts)
        cited = news_texts[chunk_id].replace("«»", "")
        # The gate matches case-insensitively against the chunk text; cite a
        # short prefix we know is in the chunk (the first 60 chars of the
        # de-datamarked text, stripped of the interleaved marks).
        cited = "".join(cited.split("«»"))[:60]
        content = json.dumps(
            {
                "text": "Draft right-of-reply text grounded in the retrieved coverage.",
                "citations": [{"chunk_id": chunk_id, "cited_text": cited}],
            }
        )
    else:  # pragma: no cover
        content = json.dumps({"text": "Draft.", "citations": []})
    return {"choices": [{"message": {"content": content}}]}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=9911, log_level="warning")
