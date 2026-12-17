# MobileHeroTool Feature Status

This document tracks the current implementation status of all MobileHeroTool modules using the project status taxonomy (`IMPLEMENTED`, `EXPERIMENTAL`, `NOT_AVAILABLE`, `UNSUPPORTED`).

| Feature / Module | Status | Notes |
|---|---|---|
| Core Platform, Bootstrap, DI, Config, Logging, Shutdown | `IMPLEMENTED` | `mobileherotool.core`, `platformdirs`, `RotatingFileHandler`, sensitive identifier masking |
| SQLite & Alembic Migrations | `IMPLEMENTED` | Migrations `0001` through `0005` (`app_settings`, `audit_logs`, catalog, recovery, enterprise, seller comm) |
| Desktop UI Shell (PySide6, Dark/Light Themes, EN/AR RTL) | `IMPLEMENTED` | 20-item sidebar, resizable workspace, bottom operation console, `QtWorkerRunner` |
| Android Device Database (11 Entities, 23 OEMs, CSV/JSON/Backup) | `IMPLEMENTED` | `DeviceCatalogService`, `SqlAlchemyDeviceCatalogRepository` |
| Central Compatibility Engine | `IMPLEMENTED` | `CompatibilityEngine` + `DefaultOperationOrchestrator` (9 validations, never infers from manufacturer alone) |
| Device Detection (ADB, Fastboot, USB, Serial, MTP + Simulated) | `IMPLEMENTED` | `shell=False` allowlisted runner, multi-device ADB, disconnection resilience |
| Manufacturer Plugin System (7 Groups + Fault-Isolated Registry) | `IMPLEMENTED` | `GenericAndroidPlugin` `IMPLEMENTED`; proprietary OEM/chipset plugins `NOT_AVAILABLE` until authorized interfaces |
| Used Device Recovery Center (Flagship) | `IMPLEMENTED` | `DefaultRecoveryWorkflowService`, `DocumentVault` (Fernet), `UsedDeviceRecoveryPage` |
| Lock Classification Engine & FRP Diagnostics Dashboard | `IMPLEMENTED` | 7 lock categories, `UNKNOWN` on insufficient evidence, `FrpDiagnosticsPage`, JSON/MD export |
| Previous Owner Recovery Wizard (EN/AR) | `IMPLEMENTED` | 8 scenarios, `PreviousOwnerWizard` (`QWizard`), password/OTP rejection |
| Dynamic Manufacturer Recovery Knowledge Base | `IMPLEMENTED` | `manufacturer_knowledge_base.json` (23 OEMs), Pydantic validation, EN/AR search, freshness check |
| Enterprise Device Recovery | `IMPLEMENTED` | `EnterpriseRecoveryService`, admin permission verification, `MockEMMConnector` (`is_mock=True`) |
| Used Phone Seller Communication | `IMPLEMENTED` | `SellerCommunicationService`, EN/AR templates, encrypted payment proof, approval gate, PDF export |
| Recovery Verification & Pre-Purchase Inspector | `IMPLEMENTED` | `PrePurchaseInspectorService`, `RecoveryVerificationService` (4-point gate), PDF/HTML/TXT/JSON export |
| Android & Network Diagnostics | `IMPLEMENTED` | `AndroidDiagnosticsService`, `DeviceInformationPage`, `NetworkToolsPage` (authorized ADB only) |
| Android Utilities (Apps, Files, Settings, Logcat, Restart) | `IMPLEMENTED` | `AndroidUtilitiesService`, `AndroidUtilitiesPage` (path-validated, confirmation-gated) |
| Backup & Restoration Management | `IMPLEMENTED` | `DefaultBackupManager`, `BackupRestorePage` (Fernet-encrypted, SHA-256 verified, compatibility-gated) |
| Firmware & Partition Inspection | `IMPLEMENTED` | `DefaultFirmwareInspector`, `FirmwareManagerPage`, `PartitionInspectorPage` (5 formats, SHA-256, dry-run) |
| Reporting Center (PDF, HTML, TXT, JSON in EN/AR) | `IMPLEMENTED` | `UnifiedReportService`, `ReportsPage` (6 report types x 4 formats) |
| Help Center & Official Documentation | `IMPLEMENTED` | `HelpCenterService`, `HelpCenterPage` (8 topics + tracked OEM KB dates) |
| Licensing & Update Management | `IMPLEMENTED` | `DefaultLicenseManager`, `MockProductBackendService`, `DefaultUpdateManager` (Ed25519 signed updates) |
| Windows Driver Manager | `IMPLEMENTED` | `DriverManagerService`, `DriverManagerPage` (PnP status + official HTTPS OEM links only) |
| FRP Bypass / Unauthorized Circumvention | `UNSUPPORTED` | Explicitly out of scope per security policy |
