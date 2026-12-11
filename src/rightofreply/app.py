"""The FastAPI application factory.

Default-deny boundary (ticket 01): every route is authenticated except an
explicit public allowlist containing only /health. The boundary is applied
once here, never per-route.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from rightofreply.auth import authenticate_header
from rightofreply.errors import error_response
from rightofreply.ratelimit import BucketStore, _limits_from_env
from rightofreply.schemas import EchoRequest, EchoResponse, WhoamiResponse

# The explicit public allowlist. Only /health — ticket 01's boundary rule.
PUBLIC_PATHS = frozenset({"/health"})

# Per-route limits (ticket 03): tight cap on LLM-touching routes, low default
# elsewhere. LLM routes land with the pipeline; the split is declared now.
LLM_ROUTES: frozenset[str] = frozenset()


def _limit_for(path: str) -> tuple[int, float]:
    default_per_min, llm_per_min = _limits_from_env()
    per_min = llm_per_min if path in LLM_ROUTES else default_per_min
    return per_min, per_min / 60.0


def create_app() -> FastAPI:
    app = FastAPI(title="rightofreply", docs_url=None, redoc_url=None, openapi_url=None)
    buckets = BucketStore()

    @app.middleware("http")
    async def default_deny(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path in PUBLIC_PATHS:
            return await call_next(request)
        result = authenticate_header(request.headers.get("Authorization"))
        if isinstance(result, dict):  # the shared 401 error body
            return JSONResponse(status_code=401, content=result)
        request.state.principal = result

        # Rate limiting (ticket 03): bearer-token-keyed, after auth succeeds.
        limit_cfg = _limit_for(request.url.path)
        bucket = buckets.bucket_for_key(result.name, limit_cfg)
        if not bucket.try_consume():
            return JSONResponse(
                status_code=429,
                content=error_response("rate_limited", "Rate limit exceeded."),
            )
        return await call_next(request)

    @app.exception_handler(404)
    async def deny_unknown_routes(request: Request, exc: Exception) -> JSONResponse:
        # Unknown routes get the auth vocabulary, not a route-existence oracle.
        return JSONResponse(
            status_code=404,
            content=error_response("unauthorized", "Authentication required."),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # One error language: 422s use the shared shape too (ticket 03).
        return JSONResponse(
            status_code=422,
            content=error_response("validation_error", "Request validation failed."),
        )

    @app.get("/health", tags=["public"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/whoami", response_model=WhoamiResponse, tags=["operator"])
    async def whoami(request: Request) -> WhoamiResponse:
        return WhoamiResponse(operator=request.state.principal.name)

    @app.post("/echo", response_model=EchoResponse, tags=["operator"])
    async def echo(body: EchoRequest) -> EchoResponse:
        return EchoResponse(text=body.text)

    return app
