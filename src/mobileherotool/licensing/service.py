"""Licensing, user accounts, device registration, and support requests."""

from __future__ import annotations

import hashlib
import hmac
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field

from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.domain.models import LicenseStatus
from mobileherotool.domain.statuses import FeatureStatus


def hash_password(password: str) -> str:
    """Hash a password using scrypt with a random 16-byte salt."""
    if len(password) < 8:
        raise MobileHeroError("Password must be at least 8 characters.", code="MHT_WEAK_PASSWORD")
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored scrypt hash using constant-time comparison."""
    try:
        scheme, salt_hex, dk_hex = stored_hash.split("$", 2)
        if scheme != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(dk_hex)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


class UserSession(BaseModel):
    user_id: str
    email: str
    auth_token: str
    is_mock: bool = False


class SubscriptionInfo(BaseModel):
    tier: str = "community-dev"
    status: str = "ACTIVE_LOCAL_DEV"
    expires_at: datetime | None = None
    max_devices: int = 5


class SupportTicket(BaseModel):
    ticket_id: str
    subject: str
    status: str = "OPEN"
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


@runtime_checkable
class ProductBackendClient(Protocol):
    """Contract for the optional HTTPS FastAPI + PostgreSQL product backend."""

    def register_user(self, email: str, password: str) -> UserSession:
        ...

    def login(self, email: str, password: str) -> UserSession:
        ...

    def validate_license(self, license_key: str, auth_token: str) -> LicenseStatus:
        ...

    def get_subscription(self, auth_token: str) -> SubscriptionInfo:
        ...

    def register_device(self, device_fingerprint: str, auth_token: str) -> bool:
        ...

    def submit_support_request(self, subject: str, body: str, auth_token: str) -> SupportTicket:
        ...


class MockProductBackendService:
    """In-memory mock backend for development and offline testing (no embedded secrets)."""

    def __init__(self) -> None:
        self._users: dict[str, tuple[str, str]] = {}  # email -> (user_id, password_hash)
        self._tokens: dict[str, str] = {}  # token -> email
        self._licenses: dict[str, tuple[str, datetime]] = {}
        self._registered_devices: dict[str, set[str]] = {}
        self._tickets: list[SupportTicket] = []

    def seed_test_license(self, license_key: str, *, tier: str = "professional") -> None:
        self._licenses[license_key] = (tier, datetime.now(timezone.utc) + timedelta(days=365))

    def register_user(self, email: str, password: str) -> UserSession:
        norm = email.strip().lower()
        if norm in self._users:
            raise MobileHeroError("User already registered.", code="MHT_USER_EXISTS")
        uid = str(uuid.uuid4())
        self._users[norm] = (uid, hash_password(password))
        token = f"mht-mock-{uuid.uuid4().hex}"
        self._tokens[token] = norm
        return UserSession(user_id=uid, email=norm, auth_token=token, is_mock=True)

    def login(self, email: str, password: str) -> UserSession:
        norm = email.strip().lower()
        rec = self._users.get(norm)
        if rec is None or not verify_password(password, rec[1]):
            raise MobileHeroError("Invalid email or password.", code="MHT_AUTH_FAILED")
        token = f"mht-mock-{uuid.uuid4().hex}"
        self._tokens[token] = norm
        return UserSession(user_id=rec[0], email=norm, auth_token=token, is_mock=True)

    def _require_email(self, auth_token: str) -> str:
        email = self._tokens.get(auth_token)
        if not email:
            raise MobileHeroError("Authentication required.", code="MHT_AUTH_REQUIRED")
        return email

    def validate_license(self, license_key: str, auth_token: str) -> LicenseStatus:
        self._require_email(auth_token)
        entry = self._licenses.get(license_key.strip())
        if entry is None:
            return LicenseStatus(is_valid=False, tier="community-dev", status=FeatureStatus.IMPLEMENTED)
        tier, expires = entry
        return LicenseStatus(
            is_valid=expires > datetime.now(timezone.utc),
            tier=tier,
            expires_at=expires,
            status=FeatureStatus.IMPLEMENTED,
        )

    def get_subscription(self, auth_token: str) -> SubscriptionInfo:
        self._require_email(auth_token)
        return SubscriptionInfo(
            tier="professional",
            status="ACTIVE",
            expires_at=datetime.now(timezone.utc) + timedelta(days=365),
            max_devices=25,
        )

    def register_device(self, device_fingerprint: str, auth_token: str) -> bool:
        email = self._require_email(auth_token)
        self._registered_devices.setdefault(email, set()).add(device_fingerprint)
        return True

    def submit_support_request(self, subject: str, body: str, auth_token: str) -> SupportTicket:
        del body
        self._require_email(auth_token)
        ticket = SupportTicket(ticket_id=f"SUP-{uuid.uuid4().hex[:6].upper()}", subject=subject.strip())
        self._tickets.append(ticket)
        return ticket


class DefaultLicenseManager:
    """Manages licensing and optional backend authentication with local-dev fallback."""

    def __init__(
        self,
        *,
        backend: ProductBackendClient | None = None,
        backend_url: str | None = None,
    ) -> None:
        if backend_url and not backend_url.startswith("https://"):
            raise MobileHeroError(
                "Remote product backend URL must use HTTPS.",
                code="MHT_INSECURE_BACKEND_URL",
            )
        self._backend = backend
        self._session: UserSession | None = None
        self._status = LicenseStatus(
            is_valid=True,
            tier="community-dev",
            status=FeatureStatus.IMPLEMENTED,
        )

    def get_status(self) -> LicenseStatus:
        return self._status

    def login(self, email: str, password: str) -> UserSession:
        if self._backend is None:
            raise MobileHeroError("No product backend configured.", code="MHT_BACKEND_NOT_CONFIGURED")
        self._session = self._backend.login(email, password)
        return self._session

    def activate(self, license_key: str) -> LicenseStatus:
        if self._backend is None or self._session is None:
            raise MobileHeroError(
                "Server-side license validation requires an authenticated backend session.",
                code="MHT_AUTH_REQUIRED",
            )
        self._status = self._backend.validate_license(license_key, self._session.auth_token)
        return self._status
