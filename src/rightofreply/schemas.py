"""Request/response schemas — the API's one design vocabulary (ticket 03).

Strict models: extra="forbid", bounded fields declared here, response_model
on every route. Limits live in one place.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str


class WhoamiResponse(BaseModel):
    operator: str


class EchoRequest(BaseModel):
    model_config = {"extra": "forbid"}

    text: str = Field(min_length=1, max_length=10_000)


class EchoResponse(BaseModel):
    text: str
