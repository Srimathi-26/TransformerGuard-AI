from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import smtplib
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any

import bcrypt
from fastapi import Cookie, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from config import get_settings
from database import get_db
from models import RevokedToken, User

logger = logging.getLogger(__name__)

bearer_scheme = HTTPBearer(auto_error=False)
SESSION_COOKIE_NAME = "tg_session"

# In-memory sliding-window rate limiter for login attempts
_LOGIN_ATTEMPTS: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT_MAX_ATTEMPTS = 10
_RATE_LIMIT_WINDOW_SEC = 300  # 5 minutes


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def validate_password_strength(password: str) -> None:
    """Enforce strong password rules for registration and password resets."""
    errors: list[str] = []
    if len(password) < 8:
        errors.append("at least 8 characters")
    if not re.search(r"[A-Z]", password):
        errors.append("one uppercase letter")
    if not re.search(r"[a-z]", password):
        errors.append("one lowercase letter")
    if not re.search(r"\d", password):
        errors.append("one digit")
    if errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Password must contain {', '.join(errors)}.",
        )


def hash_password(password: str) -> str:
    """Secure bcrypt password hashing."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12))
    return hashed.decode("utf-8")


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against bcrypt (or legacy PBKDF2-HMAC-SHA256) hash."""
    try:
        if stored_hash.startswith(("$2a$", "$2b$", "$2y$")):
            return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
        if stored_hash.startswith("pbkdf2_sha256$"):
            scheme, iterations_str, salt, expected_hex = stored_hash.split("$", 3)
            if scheme != "pbkdf2_sha256":
                return False
            iterations = int(iterations_str)
            derived = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations
            )
            return hmac.compare_digest(derived.hex(), expected_hex)
        return False
    except Exception:
        return False


def check_login_rate_limit(key: str) -> None:
    now = time.time()
    recent = [ts for ts in _LOGIN_ATTEMPTS[key] if now - ts < _RATE_LIMIT_WINDOW_SEC]
    _LOGIN_ATTEMPTS[key] = recent
    if len(recent) >= _RATE_LIMIT_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait 5 minutes before trying again.",
        )


def record_login_failure(key: str) -> None:
    _LOGIN_ATTEMPTS[key].append(time.time())


def clear_login_failures(key: str) -> None:
    _LOGIN_ATTEMPTS.pop(key, None)


def create_access_token(user: User, remember_me: bool = False) -> tuple[str, str, int]:
    """Create a signed HS256 JWT token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    minutes = (
        settings.remember_me_expire_minutes
        if remember_me
        else settings.access_token_expire_minutes
    )
    expires_delta = timedelta(minutes=minutes)
    exp = now + expires_delta
    jti = secrets.token_hex(16)

    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.full_name,
        "role": user.role,
        "jti": jti,
        "remember": remember_me,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    token = f"{header_b64}.{payload_b64}.{_b64url_encode(sig)}"
    return token, jti, int(expires_delta.total_seconds())


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed token")
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(
            settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64url_encode(expected_sig), sig_b64):
            raise ValueError("Invalid signature")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if payload.get("exp", 0) < int(datetime.now(timezone.utc).timestamp()):
            raise ValueError("Token expired")
        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired authentication token: {exc}",
        ) from exc


def extract_raw_token(
    credentials: HTTPAuthorizationCredentials | None,
    session_cookie: str | None,
) -> str | None:
    if credentials is not None and credentials.scheme.lower() == "bearer":
        return credentials.credentials
    if session_cookie:
        return session_cookie
    return None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> User:
    raw_token = extract_raw_token(credentials, session_cookie)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    payload = decode_access_token(raw_token)
    jti = payload.get("jti")
    if jti and db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been logged out. Please log in again.",
        )
    user_id = int(payload["sub"])
    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
        )
    return user


def hash_reset_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def send_password_reset_email(to_email: str, full_name: str, reset_link: str) -> None:
    """Send password reset email via configured SMTP settings."""
    settings = get_settings()
    settings.reload_env()
    if not settings.is_smtp_configured:
        raise RuntimeError(
            "Email delivery is unavailable because SMTP is not configured on the server. "
            "Please configure SMTP_HOST and SMTP_FROM_EMAIL in backend/.env."
        )

    msg = EmailMessage()
    msg["Subject"] = "TransformerGuard AI — Password Reset Request"
    msg["From"] = settings.smtp_from_email
    msg["To"] = to_email
    msg.set_content(
        f"Hello {full_name},\n\n"
        "We received a request to reset your TransformerGuard AI password.\n"
        f"Use the link below within 30 minutes to set a new password:\n\n{reset_link}\n\n"
        "If you did not request this reset, you can safely ignore this email.\n\n"
        "— TransformerGuard AI Security Team"
    )

    try:
        if settings.smtp_port == 465 and not settings.smtp_use_tls:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20) as server:
                if settings.smtp_username and settings.smtp_password:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as server:
                if settings.smtp_use_tls:
                    server.starttls()
                if settings.smtp_username and settings.smtp_password:
                    server.login(settings.smtp_username, settings.smtp_password)
                server.send_message(msg)
    except Exception as exc:
        logger.error("SMTP password reset delivery failed: %s", exc)
        raise RuntimeError(f"Failed to deliver reset email via SMTP: {exc}") from exc
