"""Errors the API raises deliberately, in the shared shape.

`RequestError` is for honest rejections of bad requests (unknown source id,
unknown status filter): the handler speaks the one error vocabulary — same
shape as 401/422/429, with the code that says what happened.
"""

from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse

from rightofreply.errors import error_response


class RequestError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


async def request_error_handler(request: Request, exc: RequestError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response(exc.code, exc.message),
    )
