"""Principal seam (ticket 01): token → operator identity.

Single rule: the static operator token lives in env/secrets, is compared in
constant time, and is resolved through this module so future tenancy work
swaps the resolution, never the request vocabulary.
"""

from __future__ import annotations

import hmac
import os
from dataclasses import dataclass
from typing import Any

from rightofreply.errors import error_response

AUTH_ERROR = error_response("unauthorized", "Authentication required.")


@dataclass(frozen=True)
class Operator:
    """The resolved principal. Grows org/role only if multi-tenancy ever lands."""

    name: str


def _operator_token() -> str:
    return os.environ.get("RIGHTOFREPLY_OPERATOR_TOKEN", "")


def resolve_principal(token: str) -> Operator | None:
    """Constant-time token check → the operator, or None. Never raises."""
    expected = _operator_token()
    if not expected or not hmac.compare_digest(token.encode(), expected.encode()):
        return None
    return Operator(name="operator")


def authenticate_header(authorization: str | None) -> Operator | dict[str, Any]:
    """`Authorization` header value → the operator, or the 401 error body.

    Constant-time comparison; never raises. Pure function so the app
    boundary and any future route-level use share one vocabulary.
    """
    if authorization is None or not authorization.startswith("Bearer "):
        return AUTH_ERROR
    principal = resolve_principal(authorization.removeprefix("Bearer "))
    if principal is None:
        return AUTH_ERROR
    return principal
