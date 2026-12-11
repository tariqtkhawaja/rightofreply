"""The FastAPI application factory.

Default-deny boundary (ticket 01): every route is authenticated except an
explicit public allowlist containing only /health. The boundary is applied
once here, never per-route.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from rightofreply.auth import AuthResult, authenticate_header
from rightofreply.classifier import ClassifierError
from rightofreply.classify_pipeline import run_classify_pending
from rightofreply.db import DatabaseConfigError, fetch_all
from rightofreply.embed_pipeline import run_embed_pending
from rightofreply.errors import error_response
from rightofreply.ingest import SOURCES, run_ingest
from rightofreply.ratelimit import BucketStore, _limit_for_route
from rightofreply.request_errors import RequestError, request_error_handler
from rightofreply.schemas import (
    ArticleListResponse,
    ArticleResponse,
    ClassifyRunResponse,
    EchoRequest,
    EchoResponse,
    EmbedRunResponse,
    FlagListResponse,
    FlagResponse,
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

    return app
