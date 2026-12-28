# MTechify/backend/security.py
# ============================================
# MTechify Labs — Hardened Security Layer
# Bearer HMAC Tokens · Brute-Force Lockout · Rate Limiting · Input Sanitization
# ============================================

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from typing import Optional
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# Default password ONLY as emergency dev fallback — flagged loudly in security status
DEFAULT_DEV_PASSWORD = "mtechify2026"
TOKEN_TTL_SECONDS = 12 * 3600  # 12 hours

# Per-process random secret if ADMIN_TOKEN_SECRET not provided in env
_RUNTIME_SECRET = os.getenv("ADMIN_TOKEN_SECRET", "").strip() or secrets.token_hex(32)
_REVOKED_JTIS: dict[str, float] = {}

bearer_scheme = HTTPBearer(auto_error=False)


# ============================================
# CLIENT IP & REQUEST HELPERS
# ============================================
def get_client_ip(request: Request) -> str:
    """Extract real client IP safely behind reverse proxies (Render / Cloudflare)."""
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        ip = xff.split(",")[0].strip()
        if ip:
            return ip[:64]
    x_real = request.headers.get("x-real-ip", "").strip()
    if x_real:
        return x_real[:64]
    if request.client and request.client.host:
        return str(request.client.host)[:64]
    return "unknown"


# ============================================
# CORS ALLOWED ORIGINS
# ============================================
def get_allowed_origins() -> list[str]:
    """Build strict CORS allowlist from env + known MTechify production/dev origins."""
    defaults = [
        "https://mtechify-labs.netlify.app",
        "https://mtechifylabs.com",
        "https://www.mtechifylabs.com",
        "https://mtechify-labs.onrender.com",
        "http://127.0.0.1:8001",
        "http://localhost:8001",
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ]
    raw = os.getenv("ALLOWED_ORIGINS", "")
    extra = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    frontend_url = os.getenv("FRONTEND_URL", "").strip().rstrip("/")
    if frontend_url:
        extra.append(frontend_url)

    merged: list[str] = []
    for origin in defaults + extra:
        if origin and origin not in merged:
            merged.append(origin)
    return merged


# ============================================
# PASSWORD & BEARER TOKEN AUTH
# ============================================
def _get_configured_password() -> str:
    return os.getenv("ADMIN_PASSWORD", "").strip() or DEFAULT_DEV_PASSWORD


def is_using_default_password() -> bool:
    configured = _get_configured_password()
    return hmac.compare_digest(configured, DEFAULT_DEV_PASSWORD)


def _derive_signing_key() -> bytes:
    """Derive signing key bound to both runtime/env secret and current admin password."""
    material = f"{_RUNTIME_SECRET}:{_get_configured_password()}".encode("utf-8")
    return hashlib.sha256(material).digest()


def verify_admin_password(password: str) -> bool:
    """Constant-time admin password verification."""
    if not password or not isinstance(password, str):
        return False
    expected = hashlib.sha256(_get_configured_password().encode("utf-8")).digest()
    supplied = hashlib.sha256(password.encode("utf-8")).digest()
    return hmac.compare_digest(expected, supplied)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad = "=" * ((4 - len(data) % 4) % 4)
    return base64.urlsafe_b64decode(data + pad)


def issue_admin_token(ip_address: str = "unknown") -> tuple[str, int]:
    """Create a signed HMAC-SHA256 admin session token."""
    now = int(time.time())
    exp = now + TOKEN_TTL_SECONDS
    payload = {
        "sub": "mtechify_admin",
        "iat": now,
        "exp": exp,
        "jti": secrets.token_hex(12),
        "ip": ip_address[:64],
    }
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(_derive_signing_key(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    token = f"{payload_b64}.{_b64url_encode(sig)}"
    return token, TOKEN_TTL_SECONDS


def verify_admin_token(token: str) -> Optional[dict]:
    """Verify HMAC signature, expiration, and revocation list."""
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            _derive_signing_key(), payload_b64.encode("ascii"), hashlib.sha256
        ).digest()
        provided_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None

        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        now = time.time()
        if payload.get("sub") != "mtechify_admin":
            return None
        if float(payload.get("exp", 0)) < now:
            return None
        jti = payload.get("jti", "")
        if jti in _REVOKED_JTIS:
            return None
        return payload
    except Exception:
        return None


def revoke_admin_token(token: str) -> None:
    """Revoke a session token until its natural expiration."""
    payload = verify_admin_token(token)
    if payload and payload.get("jti"):
        _REVOKED_JTIS[payload["jti"]] = float(payload.get("exp", time.time() + TOKEN_TTL_SECONDS))
    # Prune expired revocations
    now = time.time()
    expired = [jti for jti, exp in _REVOKED_JTIS.items() if exp < now]
    for jti in expired:
        del _REVOKED_JTIS[jti]


def require_admin(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    """FastAPI dependency enforcing Bearer token auth on all admin routes."""
    token = credentials.credentials if credentials and credentials.scheme.lower() == "bearer" else ""
    if not token:
        token = request.headers.get("x-admin-token", "").strip()
    payload = verify_admin_token(token)
    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Authentication required or session expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


# ============================================
# BRUTE-FORCE LOGIN GUARD
# ============================================
class LoginGuard:
    """Locks out an IP for 15 minutes after 5 failed admin login attempts."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 900, lockout_seconds: int = 900):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.lockout_seconds = lockout_seconds
        self._failures: dict[str, list[float]] = {}
        self._locked_until: dict[str, float] = {}

    def check_locked(self, ip: str) -> int:
        """Return remaining lockout seconds (0 if not locked)."""
        now = time.time()
        until = self._locked_until.get(ip, 0.0)
        if until > now:
            return int(until - now) + 1
        if ip in self._locked_until:
            del self._locked_until[ip]
        return 0

    def record_failure(self, ip: str) -> int:
        """Record a failed attempt; returns remaining attempts before lockout."""
        now = time.time()
        recent = [t for t in self._failures.get(ip, []) if now - t < self.window_seconds]
        recent.append(now)
        self._failures[ip] = recent
        if len(recent) >= self.max_attempts:
            self._locked_until[ip] = now + self.lockout_seconds
            return 0
        return max(0, self.max_attempts - len(recent))

    def record_success(self, ip: str) -> None:
        self._failures.pop(ip, None)
        self._locked_until.pop(ip, None)

    def active_lockouts_count(self) -> int:
        now = time.time()
        return sum(1 for until in self._locked_until.values() if until > now)


login_guard = LoginGuard()


# ============================================
# RATE LIMITER (Per-Bucket Sliding Window)
# ============================================
class RateLimiter:
    """In-memory sliding-window rate limiter keyed by (bucket, ip)."""

    def __init__(self):
        self._requests: dict[str, list[float]] = {}

    def is_allowed(self, key: str, max_requests: int = 60, window_seconds: int = 60) -> bool:
        now = time.time()
        timestamps = [t for t in self._requests.get(key, []) if now - t < window_seconds]
        if len(timestamps) >= max_requests:
            self._requests[key] = timestamps
            return False
        timestamps.append(now)
        self._requests[key] = timestamps
        return True

    def cleanup(self, max_age: int = 600) -> None:
        now = time.time()
        stale = [k for k, ts in self._requests.items() if not ts or now - ts[-1] > max_age]
        for k in stale:
            del self._requests[k]


rate_limiter = RateLimiter()


# ============================================
# SANITIZATION HELPERS
# ============================================
def sanitize_text(value: str, max_length: int) -> str:
    """Strip HTML tags/control chars safely while keeping clean readable text."""
    if not value:
        return ""
    # Remove HTML tags and angle brackets, strip NUL/control chars except newline/tab
    cleaned = re.sub(r"<[^>]*>", "", str(value))
    cleaned = cleaned.replace("<", "").replace(">", "")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)
    return cleaned.strip()[:max_length]


def sanitize_phone(value: str) -> str:
    """Keep digits, plus, spaces, dashes (clean normalized phone)."""
    if not value:
        return ""
    cleaned = re.sub(r"[^0-9+\-\s]", "", str(value)).strip()
    return cleaned[:24]


def sanitize_url(value: str, max_length: int = 500) -> str:
    """Allow only safe http/https URLs (strictly rejects javascript:, data:, vbscript:, etc.)."""
    if not value:
        return ""
    raw = str(value).strip()[:max_length]
    if not raw or any(ch.isspace() for ch in raw):
        return ""
    # Reject any explicit non-http(s) scheme immediately
    scheme_match = re.match(r"^([a-zA-Z][a-zA-Z0-9+\-.]*):", raw)
    if scheme_match and scheme_match.group(1).lower() not in ("http", "https"):
        return ""
    if not re.match(r"^https?://", raw, re.IGNORECASE):
        raw = "https://" + raw.lstrip("/")
    parsed = urlparse(raw)
    if parsed.scheme.lower() not in ("http", "https") or "." not in (parsed.netloc or ""):
        return ""
    return raw[:max_length]


def sanitize_key(value: str, max_length: int = 50) -> str:
    """Allow only lowercase snake_case keys."""
    cleaned = re.sub(r"[^a-z0-9_]", "_", str(value or "").lower().strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned[:max_length]
