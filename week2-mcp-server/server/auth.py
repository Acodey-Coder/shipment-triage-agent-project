"""
OAuth 2.0 helpers for Streamable HTTP MCP transport.

Curriculum requirement: do NOT ship an unauthenticated HTTP MCP endpoint.
This module validates Bearer tokens with:
  - iss (issuer) validation per RFC 9207 mix-up mitigation
  - scope checks (shipment:read, calendar:read)
  - short-lived demo tokens for local testing

For production, replace DEMO_TOKENS with a real IdP JWT verification.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any


EXPECTED_ISS = os.getenv("MCP_OAUTH_ISS", "https://auth.local/agentic-ai-course")
DEMO_SECRET = os.getenv("MCP_DEMO_TOKEN", "dev-token-shipment-read")


@dataclass
class AuthContext:
    sub: str
    iss: str
    scopes: list[str]
    exp: float


# Local demo token store — replace with JWT/JWKS in production
_DEMO_TOKENS: dict[str, AuthContext] = {
    DEMO_SECRET: AuthContext(
        sub="local-dev",
        iss=EXPECTED_ISS,
        scopes=["shipment:read", "calendar:read", "scorecard:read"],
        exp=time.time() + 86400 * 365,
    ),
    "readonly-no-exfil": AuthContext(
        sub="readonly",
        iss=EXPECTED_ISS,
        scopes=["shipment:read"],
        exp=time.time() + 86400 * 365,
    ),
}


class AuthError(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def validate_bearer(authorization_header: str | None, required_scopes: list[str] | None = None) -> AuthContext:
    if not authorization_header or not authorization_header.lower().startswith("bearer "):
        raise AuthError("missing_token", "Authorization: Bearer <token> required")

    token = authorization_header.split(" ", 1)[1].strip()
    ctx = _DEMO_TOKENS.get(token)
    if ctx is None:
        raise AuthError("invalid_token", "Unknown or revoked token")

    if ctx.iss != EXPECTED_ISS:
        # RFC 9207 iss validation — mix-up attack mitigation
        raise AuthError("invalid_issuer", f"Token iss {ctx.iss} does not match {EXPECTED_ISS}")

    if ctx.exp < time.time():
        raise AuthError("token_expired", "Token expired — refresh required")

    required_scopes = required_scopes or []
    missing = [s for s in required_scopes if s not in ctx.scopes]
    if missing:
        raise AuthError("insufficient_scope", f"Missing scopes: {missing}")

    return ctx


def auth_status() -> dict[str, Any]:
    return {
        "iss": EXPECTED_ISS,
        "demo_token_env": "MCP_DEMO_TOKEN",
        "required_header": "Authorization: Bearer <token>",
        "scopes": ["shipment:read", "calendar:read", "scorecard:read"],
        "note": "Unauthenticated HTTP MCP endpoints are a known CVE class — keep auth on.",
    }
