"""Tests for Licensing, User Accounts, Signed Updates, and Driver Manager."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pytestqt.qtbot import QtBot

from mobileherotool.core.bootstrap import bootstrap_application
from mobileherotool.core.config import AppSettings
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.licensing.service import (
    DefaultLicenseManager,
    MockProductBackendService,
    hash_password,
    verify_password,
)
from mobileherotool.services.driver_manager import DriverManagerService
from mobileherotool.ui.main_window import MainWindow
from mobileherotool.updates.service import DefaultUpdateManager, SignedUpdateManifest


def test_scrypt_password_hashing_and_mock_backend_workflow() -> None:
    hashed = hash_password("StrongPass123!")
    assert hashed.startswith("scrypt$")
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass!", hashed) is False

    backend = MockProductBackendService()
    backend.seed_test_license("MHT-PRO-2026", tier="professional")

    session = backend.register_user("tech@repairshop.example", "StrongPass123!")
    assert session.is_mock is True

    with pytest.raises(MobileHeroError):
        backend.login("tech@repairshop.example", "WrongPass!")

    mgr = DefaultLicenseManager(backend=backend)
    mgr.login("tech@repairshop.example", "StrongPass123!")
    lic = mgr.activate("MHT-PRO-2026")
    assert lic.is_valid is True
    assert lic.tier == "professional"

    sub = backend.get_subscription(session.auth_token)
    assert sub.status == "ACTIVE"
    assert backend.register_device("hw-fp-001", session.auth_token) is True
    ticket = backend.submit_support_request("ADB Help", "Need info", session.auth_token)
    assert ticket.ticket_id.startswith("SUP-")

    # Insecure http:// backend must be rejected
    with pytest.raises(MobileHeroError):
        DefaultLicenseManager(backend_url="http://insecure.example.com")


def test_signed_update_verification_and_tamper_rejection(tmp_path: Path) -> None:
    priv = Ed25519PrivateKey.generate()
    pub_bytes = priv.public_key().public_bytes_raw()

    pkg = tmp_path / "MobileHeroTool-0.2.0.zip"
    pkg_bytes = b"PK\x03\x04valid-signed-update-payload"
    pkg.write_bytes(pkg_bytes)

    sig = priv.sign(pkg_bytes)
    manifest = SignedUpdateManifest(
        version="0.2.0",
        download_url="https://updates.mobileherotool.example/0.2.0.zip",
        sha256_hex=hashlib.sha256(pkg_bytes).hexdigest(),
        signature_hex=sig.hex(),
        release_notes="Security & diagnostic improvements.",
    )

    upd = DefaultUpdateManager(
        current_version="0.1.0",
        public_key_bytes=pub_bytes,
        latest_manifest=manifest,
    )
    info = upd.check_for_updates()
    assert info.update_available is True
    assert upd.verify_signed_package(pkg, manifest) is True

    # Tamper with package -> must fail verification
    pkg.write_bytes(b"TAMPERED_PAYLOAD")
    with pytest.raises(MobileHeroError):
        upd.verify_signed_package(pkg, manifest)


def test_driver_manager_and_local_dev_mode(
    qtbot: QtBot,
    isolated_settings: AppSettings,
) -> None:
    ctx = bootstrap_application(
        settings=isolated_settings,
        validate_env=True,
        run_migrations=True,
        console_logging=False,
    )
    lic = ctx.container.resolve(DefaultLicenseManager)
    assert lic.get_status().is_valid is True
    assert lic.get_status().tier == "community-dev"

    drv = ctx.container.resolve(DriverManagerService)
    links = drv.list_official_driver_links()
    assert len(links) >= 4
    assert all(l.official_url.startswith("https://") for l in links)

    window = MainWindow(ctx)
    qtbot.addWidget(window)
    window.show()
    window.sidebar.setCurrentRow(18)  # Driver Manager
    assert window._driver_page._links_table.rowCount() >= 4  # noqa: SLF001
    window.close()
