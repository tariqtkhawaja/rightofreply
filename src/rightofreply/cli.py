"""CLI — a pure API client (ticket 01's front-door invariant).

Every command goes through the API with the operator token; the CLI never
touches Postgres or a source directly. Commands: `ingest`, `embed-pending`,
`classify-pending`, `review-flag`, `draft-pending`, `show-drafts`,
`approve-draft`, `show-articles`, `show-flags`.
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


def cmd_classify_pending(args: argparse.Namespace) -> None:
    payload = _request("POST", "/classify/pending")
    print(
        f"classified {payload['articles_classified']} article(s): "
        f"{payload['flags_raised']} flag(s) raised, "
        f"{payload['flags_replaced']} replaced, {payload['cleared']} cleared"
    )


def cmd_show_flags(args: argparse.Namespace) -> None:
    params = [f"limit={args.limit}"]
    if args.review_state:
        params.append(f"review_state={args.review_state}")
    payload = _request("GET", f"/flags?{'&'.join(params)}")
    for flag in payload["flags"]:
        print(
            f"[{flag['review_state']}] flag {flag['id']} ({flag['tier']}) "
            f"{', '.join(flag['matched_terms'])}"
        )
        print(f'    "{flag["supporting_quote"]}"')
    print(f"\n{payload['total']} flag(s)")


def cmd_show_articles(args: argparse.Namespace) -> None:
    params = [f"limit={args.limit}"]
    if args.status:
        params.append(f"status={args.status}")
    payload = _request("GET", f"/articles?{'&'.join(params)}")
    for article in payload["articles"]:
        print(f"[{article['status']}] {article['headline']}")
        print(f"    {article['url']}")
    print(f"\n{payload['total']} article(s)")


def cmd_review_flag(args: argparse.Namespace) -> None:
    payload = _request("POST", f"/flags/{args.flag_id}/review", {"action": args.action})
    print(
        f"flag {payload['id']} -> {payload['review_state']}"
        + (f" at {payload['reviewed_at']}" if payload["reviewed_at"] else "")
    )


def cmd_draft_pending(args: argparse.Namespace) -> None:
    payload = _request("POST", "/draft/pending")
    print(
        f"drafted {payload['flags_drafted']} flag(s): "
        f"{payload['drafts_created']} draft(s) created, "
        f"{payload['refusals']} refusal(s), "
        f"{payload['citations_verified']} citation(s) verified"
    )


def cmd_show_drafts(args: argparse.Namespace) -> None:
    params = [f"limit={args.limit}"]
    if args.flag_id is not None:
        params.append(f"flag_id={args.flag_id}")
    payload = _request("GET", f"/drafts?{'&'.join(params)}")
    for draft in payload["drafts"]:
        marker = "APPROVED" if draft["approved_at"] else "awaiting review"
        if draft["refusal_state"] != "none":
            print(
                f"[refused] draft {draft['id']} v{draft['version']} "
                f"(flag {draft['flag_id']}): REFUSAL — {draft['refusal_state']}"
            )
            continue
        print(f"[{marker}] draft {draft['id']} v{draft['version']} (flag {draft['flag_id']}):")
        print(draft["text"])
        for citation in draft["citations"]:
            state = "verified" if citation["quote_verified"] else "UNVERIFIED"
            trunc = "…" if len(citation["cited_text"]) > 80 else ""
            print(
                f"    [{state}] ({citation['corpus']}) chunk {citation['chunk_id']}: "
                f'"{citation["cited_text"][:80]}{trunc}"'
            )
        print()
    print(f"{payload['total']} draft(s)")


def cmd_approve_draft(args: argparse.Namespace) -> None:
    payload = _request("POST", f"/drafts/{args.draft_id}/approve")
    print(
        f"approved draft {payload['id']} v{payload['version']} "
        f"(flag {payload['flag_id']}) at {payload['approved_at']}"
    )
    print("Recorded. Nothing was sent — there is no send function to approve.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="rightofreply", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest", help="Run one ingest pull for a source.")
    ingest.add_argument("source", help="Source id, e.g. guardian")
    ingest.set_defaults(func=cmd_ingest)

    embed = sub.add_parser("embed-pending", help="Chunk+embed stored articles.")
    embed.set_defaults(func=cmd_embed_pending)

    classify = sub.add_parser("classify-pending", help="Classify embedded articles.")
    classify.set_defaults(func=cmd_classify_pending)

    flags = sub.add_parser("show-flags", help="List raised flags.")
    flags.add_argument("--review-state", default=None, help="Filter by review state")
    flags.add_argument("--limit", type=int, default=50)
    flags.set_defaults(func=cmd_show_flags)

    show = sub.add_parser("show-articles", help="List ingested articles.")
    show.add_argument("--status", default=None, help="Filter by pipeline status")
    show.add_argument("--limit", type=int, default=50)
    show.set_defaults(func=cmd_show_articles)

    review = sub.add_parser("review-flag", help="Confirm or dismiss a flag.")
    review.add_argument("flag_id", type=int)
    review.add_argument("action", choices=["confirmed", "dismissed"])
    review.set_defaults(func=cmd_review_flag)

    draft = sub.add_parser("draft-pending", help="Draft confirmed flags with retrievable coverage.")
    draft.set_defaults(func=cmd_draft_pending)

    drafts = sub.add_parser("show-drafts", help="Show drafts with their citations.")
    drafts.add_argument("--flag-id", type=int, default=None, help="Filter by flag")
    drafts.add_argument("--limit", type=int, default=50)
    drafts.set_defaults(func=cmd_show_drafts)

    approve = sub.add_parser("approve-draft", help="Record human approval of a draft.")
    approve.add_argument("draft_id", type=int)
    approve.set_defaults(func=cmd_approve_draft)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
