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


class ClassifyRunResponse(BaseModel):
    """Body of POST /classify/pending — what the classify stage did. Counts
    mirror `ClassifyRunResult` so the CLI reports the runner's outcome verbatim."""

    model_config = {"extra": "forbid"}

    articles_classified: int
    flags_raised: int
    flags_replaced: int
    cleared: int


class FlagResponse(BaseModel):
    """One raised flag — reviewable evidence, never a boolean. The quote is
    mechanically verified at raise time (`quote_verified`); review state and
    timestamps expose ticket 09's review lifecycle."""

    model_config = {"extra": "forbid"}

    id: int
    article_id: int
    tier: str
    matched_terms: list[str]
    supporting_quote: str
    quote_verified: bool
    review_state: str
    raised_at: datetime
    reviewed_at: datetime | None


class FlagListResponse(BaseModel):
    model_config = {"extra": "forbid"}

    flags: list[FlagResponse]
    total: int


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


# --- Draft surface (ticket 17) -----------------------------------------------


class FlagReviewRequest(BaseModel):
    """Body of POST /flags/{id}/review — the human decision on a flag.
    `confirmed` moves the flag into the draft queue; `dismissed` records the
    dismissal as history (ticket 09's review lifecycle)."""

    model_config = {"extra": "forbid"}

    action: str = Field(pattern=r"^(confirmed|dismissed)$")


class DraftCitationResponse(BaseModel):
    model_config = {"extra": "forbid"}

    seq: int
    # NULL for a fabricated citation (the chunk it names does not exist —
    # migration 005); corpus is then 'unknown' and quote_verified is always
    # FALSE. Stored so review sees the fabrication rather than losing it.
    chunk_id: int | None
    corpus: str
    cited_text: str
    quote_verified: bool


class DraftResponse(BaseModel):
    """One draft — the review packet's core. Citations are structured data
    with the gate's stored verdict; refusal drafts carry the refusal state and
    no citations. Approval is recorded per version."""

    model_config = {"extra": "forbid"}

    id: int
    flag_id: int
    version: int
    text: str
    refusal_state: str
    created_at: datetime
    approved_at: datetime | None
    citations: list[DraftCitationResponse]


class DraftListResponse(BaseModel):
    model_config = {"extra": "forbid"}

    drafts: list[DraftResponse]
    total: int


class DraftRunResponse(BaseModel):
    """Body of POST /draft/pending — what the draft stage did. Counts mirror
    `DraftRunResult` so the CLI reports the runner's outcome verbatim."""

    model_config = {"extra": "forbid"}

    flags_drafted: int
    drafts_created: int
    refusals: int
    citations_verified: int
