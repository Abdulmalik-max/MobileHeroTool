# MobileHeroTool Automated Test Report

**Date:** 2026-12-17  
**Environment:** Windows 64-bit, Python 3.14.8, PySide6 6.12.1, pytest 9.2.0, pytest-qt 4.5.0

## Summary
- **Total Tests Executed:** 170
- **Passed:** 170
- **Failed:** 0
- **Skipped:** 0
- **Duration:** 50.66s

## Coverage by Module
- Architecture & 14 Layer Boundaries: 16 tests (`test_architecture_layers.py`)
- Bootstrap, Config, DI, State, Logging, Environment, DB & Migrations: 17 tests
- Device Catalog (23 OEMs, CSV/JSON, SQLite Backup): 4 tests (`test_device_catalog.py`)
- Central Compatibility Engine & Orchestrator: 5 tests (`test_compatibility_engine.py`)
- Device Detection (ADB, Fastboot, USB, Serial, MTP, Simulated): 5 tests (`test_device_adapters.py`)
- Manufacturer Plugins (7 Groups, Enable/Disable, Fault Isolation): 4 tests (`test_manufacturer_plugins.py`)
- Used Device Recovery Center & Encrypted Vault: 2 tests (`test_recovery_center.py`)
- Lock Classification Engine (All 7 Categories & Reports): 10 tests (`test_lock_classification_engine.py`)
- Previous Owner Recovery Wizard (8 Scenarios × EN/AR, Secret Guard): 19 tests (`test_previous_owner_wizard.py`)
- Dynamic Manufacturer Knowledge Base (23 OEMs, Freshness, Search): 4 tests (`test_knowledge_base.py`)
- Enterprise Recovery & Mock EMM Connector: 2 tests (`test_enterprise_recovery.py`)
- Seller Communication (EN/AR Templates, Approval Gate, PDF): 9 tests (`test_seller_communication.py`)
- Pre-Purchase Inspector & 4-Point Recovery Verification: 3 tests (`test_verification_and_inspector.py`)
- Android Diagnostics & Utilities (Simulated, Real Host ADB, UI): 4 tests (`test_android_diagnostics_and_utilities.py`)
- Network Diagnostics & Write-Safety Gates: 2 tests (`test_network_diagnostics.py`)
- Backup & Restore (Encryption, SHA-256, QCN/EFS Gates, UI): 3 tests (`test_backup_and_restore.py`)
- Firmware Manager & Partition Inspector (5 Formats, Dry-Run, UI): 2 tests (`test_firmware_and_partitions.py`)
- Central Operation Engine (All 8 States & 5 Risk Levels): 1 test (`test_operation_engine.py`)
- UX, Unified Reporting (6 Types × 4 Formats × EN/AR) & Help Center: 50 tests (`test_ux_reporting_and_help_center.py`)
- Product Management (Licensing, Signed Updates, Driver Manager) & Production Audit: 5 tests (`test_product_management.py`, `test_production_audit.py`)
- Desktop Shell & MainWindow UI: 3 tests (`test_ui_main_window.py`)

> **Note:** Hardware-dependent tests use explicit simulated/mock transports (`is_simulated=True` / `is_mock=True`); real host `AdbAdapter.scan()` safety is verified separately without treating simulation as hardware validation.
