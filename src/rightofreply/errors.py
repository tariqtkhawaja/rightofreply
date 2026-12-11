"""Shared API error vocabulary.

One error shape across 401/403/422/429 — the API's single error language
(per ticket 03: extending ticket 01's 401 vocabulary).
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody


def error_response(code: str, message: str) -> dict[str, Any]:
    return ErrorResponse(error=ErrorBody(code=code, message=message)).model_dump()
