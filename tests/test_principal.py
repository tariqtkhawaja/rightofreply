"""Tests for the principal seam (token → operator identity).

Seam: `resolve_principal`/`authenticate_header` — constant-time comparison,
env-sourced token, shared error body on failure.
"""

from rightofreply.auth import Operator, authenticate_header, resolve_principal


class TestResolvePrincipal:
    def test_correct_token_resolves_operator(self, monkeypatch) -> None:
        monkeypatch.setenv("RIGHTOFREPLY_OPERATOR_TOKEN", "secret-token")
        assert resolve_principal("secret-token") == Operator(name="operator")

    def test_wrong_token_resolves_none(self, monkeypatch) -> None:
        monkeypatch.setenv("RIGHTOFREPLY_OPERATOR_TOKEN", "secret-token")
        assert resolve_principal("wrong-token") is None

    def test_empty_token_resolves_none(self, monkeypatch) -> None:
        monkeypatch.setenv("RIGHTOFREPLY_OPERATOR_TOKEN", "secret-token")
        assert resolve_principal("") is None

    def test_unset_env_resolves_none_even_for_empty_token(self, monkeypatch) -> None:
        monkeypatch.delenv("RIGHTOFREPLY_OPERATOR_TOKEN", raising=False)
        assert resolve_principal("") is None


class TestAuthenticateHeader:
    def test_valid_bearer_header_returns_operator(self, monkeypatch) -> None:
        monkeypatch.setenv("RIGHTOFREPLY_OPERATOR_TOKEN", "secret-token")
        result = authenticate_header("Bearer secret-token")
        assert result.authenticated
        assert result.operator == Operator(name="operator")

    def test_missing_header_returns_error_result(self, monkeypatch) -> None:
        monkeypatch.setenv("RIGHTOFREPLY_OPERATOR_TOKEN", "secret-token")
        result = authenticate_header(None)
        assert not result.authenticated
        assert result.error_body == {
            "error": {"code": "unauthorized", "message": "Authentication required."}
        }

    def test_non_bearer_scheme_returns_error_result(self, monkeypatch) -> None:
        monkeypatch.setenv("RIGHTOFREPLY_OPERATOR_TOKEN", "secret-token")
        assert authenticate_header("Basic abc") == authenticate_header(None)

    def test_wrong_token_returns_error_result(self, monkeypatch) -> None:
        monkeypatch.setenv("RIGHTOFREPLY_OPERATOR_TOKEN", "secret-token")
        assert authenticate_header("Bearer nope") == authenticate_header(None)
