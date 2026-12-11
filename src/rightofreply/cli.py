"""CLI — a pure API client (ticket 01's front-door invariant).

Every command goes through the API with the operator token; the CLI never
touches Postgres or a source directly. Commands: `ingest`, `show-articles`.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

import httpx

TOKEN_ENV = "RIGHTOFREPLY_OPERATOR_TOKEN"  # noqa: S105 - env var *name*, not a secret
BASE_URL_ENV = "RIGHTOFREPLY_API_BASE"
_DEFAULT_BASE = "http://localhost:8000"


def _headers() -> dict[str, str]:
    token = os.environ.get(TOKEN_ENV, "")
    if not token:
        print(f"error: {TOKEN_ENV} is not set", file=sys.stderr)
        raise SystemExit(2)
    return {"Authorization": f"Bearer {token}"}


def _base_url() -> str:
    return os.environ.get(BASE_URL_ENV, _DEFAULT_BASE).rstrip("/")


def _request(method: str, path: str, json_body: dict[str, Any] | None = None) -> dict[str, Any]:
    response = httpx.request(
        method, f"{_base_url()}{path}", headers=_headers(), json=json_body, timeout=120.0
    )
    payload: dict[str, Any] = response.json()
    if response.status_code >= 400:
        print(f"error: {json.dumps(payload)}", file=sys.stderr)
        raise SystemExit(1)
    return payload


def cmd_ingest(args: argparse.Namespace) -> None:
    payload = _request("POST", "/ingest/run", {"source_id": args.source})
    if not payload["success"]:
        print(
            f"ingest FAILED for {payload['source_id']}; "
            "cursor unchanged, coverage unknown — check server logs",
            file=sys.stderr,
        )
        raise SystemExit(1)
    print(
        f"ingested {payload['source_id']}: "
        f"{payload['inserted']} inserted, {payload['updated']} updated, "
        f"{payload['unchanged']} unchanged; cursor={payload['cursor']}"
    )


def cmd_embed_pending(args: argparse.Namespace) -> None:
    payload = _request("POST", "/embed/pending")
    print(
        f"embedded {payload['articles_chunked']} article(s): "
        f"{payload['chunks_created']} chunks created, "
        f"{payload['chunks_replaced']} replaced, {payload['embedded']} embedded"
    )


def cmd_show_articles(args: argparse.Namespace) -> None:
    params = [f"limit={args.limit}"]
    if args.status:
        params.append(f"status={args.status}")
    payload = _request("GET", f"/articles?{'&'.join(params)}")
    for article in payload["articles"]:
        print(f"[{article['status']}] {article['headline']}")
        print(f"    {article['url']}")
    print(f"\n{payload['total']} article(s)")


def main() -> None:
    parser = argparse.ArgumentParser(prog="rightofreply", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="Run one ingest pull for a source.")
    ingest.add_argument("source", help="Source id, e.g. guardian")
    ingest.set_defaults(func=cmd_ingest)

    embed = sub.add_parser("embed-pending", help="Chunk+embed stored articles.")
    embed.set_defaults(func=cmd_embed_pending)

    show = sub.add_parser("show-articles", help="List ingested articles.")
    show.add_argument("--status", default=None, help="Filter by pipeline status")
    show.add_argument("--limit", type=int, default=50)
    show.set_defaults(func=cmd_show_articles)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
