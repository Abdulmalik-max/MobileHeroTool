"""Documented EMM integration interface and development MockEMMConnector."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field

from mobileherotool.core.exceptions import MobileHeroError

_FORBIDDEN_BYPASS_ACTIONS = frozenset({"bypass", "circumvent", "frp_bypass", "strip_frp"})


class EMMAuthToken(BaseModel):
    """Official EMM OAuth2 / service-account authentication token metadata."""

    provider: str
    access_token: str = Field(min_length=8)
    token_type: str = "Bearer"
    scopes: list[str] = Field(default_factory=list)


class EMMDeviceStatus(BaseModel):
    """Documented EMM device enrollment status."""

    asset_tag: str
    enrolled: bool
    policy_name: str = ""
    emm_reference: str = ""
    is_mock: bool = False


class EMMActionResult(BaseModel):
    """Result of an authorized EMM administrative action."""

    success: bool
    action: str
    emm_reference: str
    message: str
    is_mock: bool = False


@runtime_checkable
class EMMConnector(Protocol):
    """Contract for documented Enterprise Mobility Management (EMM) APIs."""

    @property
    def provider_name(self) -> str:
        """Name of the EMM provider (e.g., AndroidManagementAPI, Intune)."""
        ...

    def get_device_enrollment(self, asset_tag: str, auth: EMMAuthToken) -> EMMDeviceStatus:
        """Query enrollment status using official EMM authentication."""
        ...

    def release_managed_device(
        self,
        asset_tag: str,
        auth: EMMAuthToken,
        *,
        reason: str,
    ) -> EMMActionResult:
        """Execute an authorized EMM device release/unassign action."""
        ...


class MockEMMConnector:
    """Development mock EMM connector (flagged is_mock=True)."""

    def __init__(self, *, provider_name: str = "MockAndroidManagementAPI") -> None:
        self._provider_name = provider_name
        self._enrolled: dict[str, str] = {}

    @property
    def provider_name(self) -> str:
        return self._provider_name

    def seed_mock_device(self, asset_tag: str, *, policy_name: str = "Corp-Standard") -> None:
        self._enrolled[asset_tag] = policy_name

    @staticmethod
    def _validate_auth(auth: EMMAuthToken) -> None:
        if auth.token_type != "Bearer" or not auth.access_token.strip():
            raise MobileHeroError(
                "Official Bearer authentication token is required for EMM APIs.",
                code="MHT_EMM_AUTH_REQUIRED",
            )

    def get_device_enrollment(self, asset_tag: str, auth: EMMAuthToken) -> EMMDeviceStatus:
        self._validate_auth(auth)
        policy = self._enrolled.get(asset_tag)
        return EMMDeviceStatus(
            asset_tag=asset_tag,
            enrolled=policy is not None,
            policy_name=policy or "",
            emm_reference=f"mock-emm://{asset_tag}",
            is_mock=True,
        )

    def release_managed_device(
        self,
        asset_tag: str,
        auth: EMMAuthToken,
        *,
        reason: str,
    ) -> EMMActionResult:
        self._validate_auth(auth)
        lowered = reason.lower()
        if any(bad in lowered for bad in _FORBIDDEN_BYPASS_ACTIONS):
            raise MobileHeroError(
                "EMM integrations must never be used to circumvent security or Google verification.",
                code="MHT_ENTERPRISE_POLICY_VIOLATION",
            )
        self._enrolled.pop(asset_tag, None)
        return EMMActionResult(
            success=True,
            action="RELEASE_MANAGED_DEVICE",
            emm_reference=f"mock-release://{asset_tag}",
            message=f"[MOCK EMM] Released device '{asset_tag}' via documented EMM workflow.",
            is_mock=True,
        )
