"""Windows Driver Manager (read-only status & official OEM links only)."""

from __future__ import annotations

from pydantic import BaseModel

from mobileherotool.adapters.usb_adapter import WindowsUsbDiscoveryAdapter
from mobileherotool.domain.models import DeviceEndpoint


class OfficialDriverLink(BaseModel):
    """Official manufacturer/chipset USB driver download reference."""

    vendor: str
    driver_name: str
    official_url: str
    notes: str


OFFICIAL_DRIVER_LINKS: tuple[OfficialDriverLink, ...] = (
    OfficialDriverLink(
        vendor="Google",
        driver_name="Google USB Driver (ADB / Fastboot)",
        official_url="https://developer.android.com/studio/run/win-usb",
        notes="Official Android SDK USB driver for Pixel & AOSP devices.",
    ),
    OfficialDriverLink(
        vendor="Samsung",
        driver_name="Samsung Android USB Driver for Windows",
        official_url="https://developer.samsung.com/android-usb-driver",
        notes="Official Samsung MTP, ADB, and Download Mode driver.",
    ),
    OfficialDriverLink(
        vendor="Qualcomm",
        driver_name="Qualcomm USB / OEM Authorized Driver",
        official_url="https://developer.android.com/studio/run/oem-usb",
        notes="Obtain signed OEM drivers via official device manufacturer portals.",
    ),
    OfficialDriverLink(
        vendor="Motorola",
        driver_name="Motorola Device Manager",
        official_url="https://en-us.support.motorola.com/app/usb-drivers",
        notes="Official Motorola USB drivers.",
    ),
)


class DriverManagerService:
    """Inspects Windows USB driver status without silently installing unverified drivers."""

    def __init__(self, usb_adapter: WindowsUsbDiscoveryAdapter) -> None:
        self._usb = usb_adapter

    def list_connected_driver_statuses(self) -> list[DeviceEndpoint]:
        """Return connected USB endpoints with observed Windows driver status."""
        return self._usb.scan()

    def list_official_driver_links(self) -> list[OfficialDriverLink]:
        """Return official HTTPS driver download links (never silent/unverified installs)."""
        return list(OFFICIAL_DRIVER_LINKS)
