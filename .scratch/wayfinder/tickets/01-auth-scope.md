---
Status: closed
Labels: wayfinder:grilling
Assignee: tariq (session 2026-12-10)
Blocked-by:
---
# Auth approach for the API skeleton: single-user vs multi-tenant

## Question

For the first shippable skeleton, what is the auth model — a single-operator account
(one org, one admin user, simple token/key auth) or a multi-tenant design (orgs as
tenants from day one)? The skeleton needs *something* shippable at the milestone; the
choice also shapes the later-phase fog (web dashboard, email/Slack delivery, multi-org
support) recorded on the map. Decide now what the skeleton ships with, and state
explicitly what the later phases would have to change if multi-org arrives — the goal is
a decision, not a migration plan.

## Resolution

Resolved 2026-12-10 with Tariq (grilling session). Decision: **single-operator token
auth (option A)** with the CLI and API sharing one token story.

- **Auth model**: one org, one operator, bearer-token auth. No multi-tenancy machinery
  at the skeleton milestone.
- **Token shape and lifecycle**: static operator token in env/secrets (same credential
  pattern as the LLM key — one rule for all credentials), constant-time compared,
  resolved through a named *principal* seam (token → operator identity) so future
  tenancy or scope work swaps the resolution, never the request vocabulary. No token
  tables, no JWT, no expiry/revocation for the skeleton; rotation = regenerate and
  restart, documented in the README. `401` with the standard error body for auth
  failures; `403` reserved for scopes that don't exist yet.
- **Transport**: `Authorization: Bearer` (standard vocabulary, no custom headers); env
  var as the single source for CLI and API alike; TLS required in any deployment,
  stated plainly in the README's security model; token never logged.
- **Boundary**: default-deny — every route authenticated except an explicit public
  allowlist containing only `/health`. The auth dependency is applied once at the
  app/router level, never per-route.
- **Front door**: the API is the only path to Postgres. The CLI is a pure API client
  presenting the same bearer token (local dev points at `http://localhost:8000`).
  Postgres is reachable only by the API process and migrations.
- **Multi-org delta (stated, not built)**: if multi-org arrives, the principal seam
  grows from "token → *the* operator" to "token → an org + role"; `org_id` appears on
  tenant-scoped tables, filtered in the query layer. The request vocabulary, error
  shapes, default-deny boundary, single-front-door rule, and credential pattern are
  unchanged. Tenancy data model, per-org limits, and user management remain in the
  map's fog until the skeleton ships.
