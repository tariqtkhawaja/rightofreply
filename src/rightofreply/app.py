"""The FastAPI application factory.

Default-deny boundary (ticket 01): every route is authenticated except an
explicit public allowlist containing only /health. The boundary is applied
once here, never per-route.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from rightofreply.auth import AuthResult, authenticate_header
from rightofreply.classifier import ClassifierError
from rightofreply.classify_pipeline import run_classify_pending
from rightofreply.db import DatabaseConfigError, fetch_all
from rightofreply.draft_pipeline import run_draft_pending
from rightofreply.drafter import DrafterError
from rightofreply.embed_pipeline import run_embed_pending
from rightofreply.embedder import EmbeddingError
from rightofreply.errors import error_response
from rightofreply.ingest import SOURCES, run_ingest
from rightofreply.ratelimit import BucketStore, _limit_for_route
from rightofreply.request_errors import RequestError, request_error_handler
from rightofreply.schemas import (
    ArticleListResponse,
    ArticleResponse,
    ClassifyRunResponse,
    DraftCitationResponse,
    DraftListResponse,
    DraftResponse,
    DraftRunResponse,
    EchoRequest,
    EchoResponse,
    EmbedRunResponse,
    FlagListResponse,
    FlagResponse,
    FlagReviewRequest,
    HealthResponse,
    IngestRunRequest,
    IngestRunResponse,
    WhoamiResponse,
)

logger = logging.getLogger(__name__)

# The explicit public allowlist. Only /health — ticket 01's boundary rule.
PUBLIC_PATHS = frozenset({"/health"})


def create_app() -> FastAPI:
    app = FastAPI(title="rightofreply", docs_url=None, redoc_url=None, openapi_url=None)
    buckets = BucketStore()

    @app.middleware("http")
    async def default_deny(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path in PUBLIC_PATHS:
            return await call_next(request)
        result: AuthResult = authenticate_header(request.headers.get("Authorization"))
        if not result.authenticated or result.operator is None:
            return JSONResponse(status_code=401, content=result.error_body)
        request.state.principal = result.operator

        # Rate limiting (ticket 03): per-route, bearer-token-keyed, after auth.
        bucket = buckets.bucket_for(
            request.url.path, result.operator.name, _limit_for_route(request.url.path)
        )
        if not bucket.try_consume():
            return JSONResponse(
                status_code=429,
                content=error_response("rate_limited", "Rate limit exceeded."),
            )
        return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # One error language: 422s use the shared shape too (ticket 03).
        return JSONResponse(
            status_code=422,
            content=error_response("validation_error", "Request validation failed."),
        )

    @app.exception_handler(404)
    async def not_found_handler(request: Request, exc: Exception) -> JSONResponse:
        # Same error *shape*, honest code: 404s stay in the shared vocabulary
        # without leaking route existence through the body.
        return JSONResponse(
            status_code=404,
            content=error_response("not_found", "Resource not found."),
        )

    @app.get("/health", response_model=HealthResponse, tags=["public"])
    async def health() -> HealthResponse:
        return HealthResponse(status="ok")

    @app.get("/whoami", response_model=WhoamiResponse, tags=["operator"])
    async def whoami(request: Request) -> WhoamiResponse:
        return WhoamiResponse(operator=request.state.principal.name)

    @app.post("/echo", response_model=EchoResponse, tags=["operator"])
    async def echo(body: EchoRequest) -> EchoResponse:
        return EchoResponse(text=body.text)

    # --- Pipeline surface (ticket 09): stage runners behind the API, one
    # vocabulary, ticket-01 error shape throughout. CLI is a pure client.

    @app.post("/ingest/run", response_model=IngestRunResponse, tags=["pipeline"])
    async def ingest_run(body: IngestRunRequest) -> IngestRunResponse:
        if body.source_id not in SOURCES:
            raise RequestError(422, "unknown_source", "Unknown source id.")
        result = run_ingest(body.source_id)
        outcome = result.outcome
        return IngestRunResponse(
            source_id=result.source_id,
            success=result.success,
            inserted=outcome.inserted if outcome else 0,
            updated=outcome.updated if outcome else 0,
            unchanged=outcome.unchanged if outcome else 0,
            cursor=result.new_cursor,
        )

    @app.post("/embed/pending", response_model=EmbedRunResponse, tags=["pipeline"])
    async def embed_pending() -> EmbedRunResponse:
        # The runner is idempotent (ticket 09's pinned requirement): a re-run
        # chunks+embeds nothing. Embedding failures roll back per article and
        # surface as a 500 in the shared shape — the article stays `stored`.
        result = run_embed_pending()
        return EmbedRunResponse(
            articles_chunked=result.articles_chunked,
            chunks_created=result.chunks_created,
            chunks_replaced=result.chunks_replaced,
            embedded=result.embedded,
        )

    @app.get("/articles", response_model=ArticleListResponse, tags=["pipeline"])
    async def articles(
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> ArticleListResponse:
        if status is not None and status not in {
            "ingested",
            "stored",
            "embedded",
            "classified",
            "flagged",
        }:
            raise RequestError(422, "unknown_status", "Unknown article status filter.")
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        # `where` is a fixed constant chosen above, not user input; all values
        # are parameterized. (bandit S608 silenced for that reason.)
        where = "WHERE status = %s" if status else ""
        params: tuple[str | int, ...] = (status,) if status else ()
        # `where` is a fixed constant chosen above (never user input) and all
        # values are parameterized — S608 is a false positive here.
        count_query = f"SELECT count(*) AS n FROM articles {where}"  # noqa: S608
        list_query = f"""
            SELECT id, source_id, url, headline, published_at, updated_at,
                   attribution, status, classified_concerns
              FROM articles {where}
             ORDER BY published_at DESC NULLS LAST, id DESC
             LIMIT %s OFFSET %s
            """  # noqa: S608
        total_rows = fetch_all(count_query, params)
        rows = fetch_all(list_query, params + (limit, offset))
        return ArticleListResponse(
            articles=[ArticleResponse(**row) for row in rows],
            total=total_rows[0]["n"],
        )

    @app.post("/classify/pending", response_model=ClassifyRunResponse, tags=["pipeline"])
    async def classify_pending() -> ClassifyRunResponse:
        # Tier-1 direct mentions are deterministic; Tier-2 causes call the
        # configured LLM. Idempotent: a re-run classifies nothing new. A
        # classification failure rolls back per article and surfaces as a 500
        # in the shared shape — the article stays `embedded`.
        result = run_classify_pending()
        return ClassifyRunResponse(
            articles_classified=result.articles_classified,
            flags_raised=result.flags_raised,
            flags_replaced=result.flags_replaced,
            cleared=result.cleared,
        )

    @app.get("/flags", response_model=FlagListResponse, tags=["pipeline"])
    async def flags_endpoint(
        review_state: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> FlagListResponse:
        if review_state is not None and review_state not in {
            "raised",
            "confirmed",
            "dismissed",
            "drafted",
        }:
            raise RequestError(422, "unknown_review_state", "Unknown flag review state filter.")
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        # `where` is a fixed constant chosen above, not user input; all values
        # are parameterized. (bandit S608 silenced for that reason.)
        where = "WHERE review_state = %s" if review_state else ""
        params: tuple[str | int, ...] = (review_state,) if review_state else ()
        count_query = f"SELECT count(*) AS n FROM flags {where}"  # noqa: S608
        list_query = f"""
            SELECT id, article_id, tier, matched_terms, supporting_quote,
                   quote_verified, review_state, raised_at, reviewed_at
              FROM flags {where}
             ORDER BY raised_at DESC, id DESC
             LIMIT %s OFFSET %s
            """  # noqa: S608
        total_rows = fetch_all(count_query, params)
        rows = fetch_all(list_query, params + (limit, offset))
        return FlagListResponse(
            flags=[FlagResponse(**row) for row in rows],
            total=total_rows[0]["n"],
        )

    @app.post("/flags/{flag_id}/review", response_model=FlagResponse, tags=["pipeline"])
    async def flag_review(flag_id: int, body: FlagReviewRequest) -> FlagResponse:
        """The human review act (ticket 09): confirm (→ the draft queue) or
        dismiss (recorded as history). A `raised` flag can never become a
        draft — the human gate is mechanical, not advisory. Every review act
        stamps `reviewed_at` — for `confirmed`, that stamp is also the retry
        trigger for a previously refused flag (ticket 19): the draft queue
        skips refusals minted since the last review act."""
        rows = fetch_all("SELECT id FROM flags WHERE id = %s", (flag_id,))
        if not rows:
            raise RequestError(404, "not_found", "Resource not found.")
        state = body.action
        updated = fetch_all(
            """
            UPDATE flags
               SET review_state = %s,
                   reviewed_at = now()
             WHERE id = %s
            RETURNING id, article_id, tier, matched_terms, supporting_quote,
                      quote_verified, review_state, raised_at, reviewed_at
            """,
            (state, flag_id),
        )
        return FlagResponse(**updated[0])

    @app.post("/draft/pending", response_model=DraftRunResponse, tags=["pipeline"])
    async def draft_pending() -> DraftRunResponse:
        # The product stage (ticket 17): confirmed flags → cited drafts for
        # human review. Refusal states record why the drafter was never
        # invoked. A drafter failure rolls back per flag and surfaces as a
        # 500 in the shared shape — the flag stays `confirmed`.
        result = run_draft_pending()
        return DraftRunResponse(
            flags_drafted=result.flags_drafted,
            drafts_created=result.drafts_created,
            refusals=result.refusals,
            citations_verified=result.citations_verified,
        )

    @app.get("/drafts", response_model=DraftListResponse, tags=["pipeline"])
    async def drafts_endpoint(
        flag_id: int | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> DraftListResponse:
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        where = "WHERE d.flag_id = %s" if flag_id is not None else ""
        params: tuple[int, ...] = (flag_id,) if flag_id is not None else ()
        count_query = f"SELECT count(*) AS n FROM drafts d {where}"  # noqa: S608
        list_query = f"""
            SELECT d.id, d.flag_id, d.version, d.text, d.refusal_state,
                   d.created_at, d.approved_at
              FROM drafts d {where}
             ORDER BY d.created_at DESC, d.id DESC
             LIMIT %s OFFSET %s
            """  # noqa: S608
        total_rows = fetch_all(count_query, params)
        rows = fetch_all(list_query, params + (limit, offset))
        draft_ids = [row["id"] for row in rows]
        by_draft: dict[int, list[dict[str, Any]]] = {}
        if draft_ids:
            citations = fetch_all(
                """
                SELECT draft_id, seq, chunk_id, corpus, cited_text, quote_verified
                  FROM draft_citations
                 WHERE draft_id = ANY(%s)
                 ORDER BY draft_id, seq
                """,
                (draft_ids,),
            )
            for citation in citations:
                by_draft.setdefault(citation["draft_id"], []).append(citation)
        drafts = [
            DraftResponse(
                **row,
                citations=[
                    DraftCitationResponse(**{k: v for k, v in citation.items() if k != "draft_id"})
                    for citation in by_draft.get(row["id"], [])
                ],
            )
            for row in rows
        ]
        return DraftListResponse(drafts=drafts, total=total_rows[0]["n"])

    @app.post("/drafts/{draft_id}/approve", response_model=DraftResponse, tags=["pipeline"])
    async def draft_approve(draft_id: int) -> DraftResponse:
        """The human approval gate (ticket 10's mitigation 5): approval is
        the only publication path — and there is no publication path. The
        act is recorded per draft version, nothing is ever sent."""
        rows = fetch_all(
            "SELECT id, approved_at, refusal_state FROM drafts WHERE id = %s", (draft_id,)
        )
        if not rows:
            raise RequestError(404, "not_found", "Resource not found.")
        if rows[0]["refusal_state"] != "none":
            # A refusal row records why the drafter was never invoked — there
            # is no draft to approve. Review's next acts are re-drafting (a
            # new version) or dismissing the flag.
            raise RequestError(
                422, "refusal_not_approvable", "A refusal row has no draft to approve."
            )
        if rows[0]["approved_at"] is not None:
            raise RequestError(409, "already_approved", "Draft is already approved.")
        updated = fetch_all(
            """
            UPDATE drafts SET approved_at = now()
             WHERE id = %s AND approved_at IS NULL
            RETURNING id, flag_id, version, text, refusal_state,
                      created_at, approved_at
            """,
            (draft_id,),
        )
        if not updated:
            raise RequestError(409, "already_approved", "Draft is already approved.")
        row = updated[0]
        citations = fetch_all(
            """
            SELECT seq, chunk_id, corpus, cited_text, quote_verified
              FROM draft_citations
             WHERE draft_id = %s
             ORDER BY seq
            """,
            (draft_id,),
        )
        return DraftResponse(
            **row,
            citations=[DraftCitationResponse(**citation) for citation in citations],
        )

    @app.exception_handler(RequestError)
    async def request_error_route(request: Request, exc: RequestError) -> JSONResponse:
        return await request_error_handler(request, exc)

    @app.exception_handler(DatabaseConfigError)
    async def database_config_error_handler(
        request: Request, exc: DatabaseConfigError
    ) -> JSONResponse:
        # Storage-side misconfiguration is a server problem: shared shape,
        # honest 500, loud in logs (ticket 09's failure invariant).
        logger.error("Database misconfiguration: %s", exc)
        return JSONResponse(
            status_code=500,
            content=error_response("storage_unavailable", "Storage is unavailable."),
        )

    @app.exception_handler(EmbeddingError)
    async def embedding_error_handler(request: Request, exc: EmbeddingError) -> JSONResponse:
        logger.error("Embedding failed: %s", exc)
        return JSONResponse(
            status_code=500,
            content=error_response("embedding_unavailable", "Embedding is unavailable."),
        )

    @app.exception_handler(ClassifierError)
    async def classifier_error_handler(request: Request, exc: ClassifierError) -> JSONResponse:
        # Classification failure (endpoint down, unverifiable quote): shared
        # shape, honest 500, loud in logs. The rolled-back transaction already
        # left the article `embedded` — state says what happened.
        logger.error("Classification failed: %s", exc)
        return JSONResponse(
            status_code=500,
            content=error_response("classification_unavailable", "Classification is unavailable."),
        )

    @app.exception_handler(DrafterError)
    async def drafter_error_handler(request: Request, exc: DrafterError) -> JSONResponse:
        # Drafting failure (endpoint down, citation gate rejected the draft):
        # shared shape, honest 500, loud in logs. The rolled-back transaction
        # already left the flag `confirmed` — state says what happened.
        logger.error("Drafting failed: %s", exc)
        return JSONResponse(
            status_code=500,
            content=error_response("drafting_unavailable", "Drafting is unavailable."),
        )

    return app
