"""Request/response schemas — the API's one design vocabulary (ticket 03).

Strict models: extra="forbid", bounded fields declared here, response_model
on every route. Limits live in one place.
"""

from __future__ import annotations

from datetime import datetime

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


# --- Pipeline surface (ticket 09's fixed vocabulary) -----------------------


class IngestRunRequest(BaseModel):
    """Body of POST /ingest/run. `source_id` names a config-declared source
    (ticket 07's register); unknown ids are a validation error."""

    model_config = {"extra": "forbid"}

    source_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9-]+$")


class IngestRunResponse(BaseModel):
    source_id: str
    success: bool
    inserted: int
    updated: int
    unchanged: int
    cursor: str | None


class EmbedRunResponse(BaseModel):
    """Body of POST /embed/pending — what the chunk+embed stage did. Counts
    mirror `EmbedRunResult` so the CLI reports the runner's outcome verbatim."""

    model_config = {"extra": "forbid"}

    articles_chunked: int
    chunks_created: int
    chunks_replaced: int
    embedded: int


class ArticleResponse(BaseModel):
    """The article as the API shows it. Pipeline internals (`state_changed_at`
    etc.) stay behind the surface; review-relevant fields are exposed."""

    model_config = {"extra": "forbid"}

    id: int
    source_id: str
    url: str
    headline: str
    published_at: datetime | None
    updated_at: datetime | None
    attribution: str | None
    status: str
    classified_concerns: bool | None


class ArticleListResponse(BaseModel):
    model_config = {"extra": "forbid"}

    articles: list[ArticleResponse]
    total: int
