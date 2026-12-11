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

from rightofreply.auth import AuthResult, authenticate_header
from rightofreply.errors import error_response
from rightofreply.ratelimit import BucketStore, _limit_for_route
from rightofreply.schemas import EchoRequest, EchoResponse, HealthResponse, WhoamiResponse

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

    return app
