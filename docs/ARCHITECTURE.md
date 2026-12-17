# MobileHeroTool Architecture

MobileHeroTool is a modular Windows 10/11 (64-bit) Python 3.12+ desktop application built with PySide6, SQLAlchemy 2.0, SQLite, Alembic, and Pydantic. It is organized into **14 independent layers** plus a shared `core/` bootstrap & infrastructure layer, communicating through `typing.Protocol` interfaces and `domain` Pydantic models to prevent circular imports.

## 1. Layer Map & Dependency Rules

| # | Layer | Package | Primary Responsibility | Depends On |
|---|-------|---------|------------------------|------------|
| 1 | Presentation | `mobileherotool.ui` | PySide6 windows, widgets, background worker dispatch | `domain`, `core`, `services` (via Protocol) |
| 2 | Application Services | `mobileherotool.services` | Orchestrates discovery, identification, compatibility, operations | `domain`, `adapters`, `plugins`, `security`, `repositories` (via Protocol) |
| 3 | Domain Models | `mobileherotool.domain` | Pure Pydantic models & status enums (`FeatureStatus`, `DiagnosticOutcome`, etc.) | Standard library, `pydantic` only |
| 4 | Database Repositories | `mobileherotool.repositories` | Persistence contracts & SQLAlchemy implementations (`db/`) | `domain`, `db` |
| 5 | Device Communication | `mobileherotool.adapters` | ADB, Fastboot, USB, Serial discovery and allowlisted commands | `domain`, `security` (via Protocol) |
| 6 | Manufacturer Plugins | `mobileherotool.plugins` | Independent OEM plugins and `PluginRegistry` | `domain` |
| 7 | Recovery Workflows | `mobileherotool.recovery` | Used Device Recovery Center, FRP diagnostics, ownership workflows | `domain`, `repositories`, `security` (via Protocol) |
| 8 | Android Diagnostics | `mobileherotool.diagnostics` | Read-only Android OS & network health checks | `domain`, `adapters` (via Protocol) |
| 9 | Backup Management | `mobileherotool.backup` | Encrypted backup creation, verification, confirmed restoration | `domain`, `security` (via Protocol) |
| 10 | Firmware Inspection | `mobileherotool.firmware` | Read-only firmware package & partition table inspection | `domain`, `security` (via Protocol) |
| 11 | Security | `mobileherotool.security` | Path validation, command allowlists, masking, confirmation gates, audit | `domain`, `repositories` (via Protocol) |
| 12 | Reporting | `mobileherotool.reporting` | Diagnostic and recovery case report export (EN/AR) | `domain`, `security` (via Protocol) |
| 13 | Licensing | `mobileherotool.licensing` | License validation and entitlement state | `domain` |
| 14 | Updates | `mobileherotool.updates` | Signed update manifest checks over HTTPS | `domain` |

> **Dependency Rule:** `domain` has zero internal dependencies on any other MobileHeroTool package. All other layers depend on `domain` and communicate across layer boundaries via `Protocol` interfaces wired by `core.container.ServiceContainer`.

```mermaid
flowchart TD
    UI["1. Presentation (ui)"] --> SVC["2. Application Services (services)"]
    UI --> CORE["Core Bootstrap & DI (core)"]
    SVC --> DOM["3. Domain Models (domain)"]
    SVC --> ADP["5. Device Communication (adapters)"]
    SVC --> PLG["6. Manufacturer Plugins (plugins)"]
    SVC --> REC["7. Recovery Workflows (recovery)"]
    SVC --> DIAG["8. Android Diagnostics (diagnostics)"]
    SVC --> BKP["9. Backup Management (backup)"]
    SVC --> FW["10. Firmware Inspection (firmware)"]
    SVC --> SEC["11. Security (security)"]
    SVC --> REP["12. Reporting (reporting)"]
    SVC --> REPO["4. Database Repositories (repositories)"]
    REPO --> DB["SQLite & Alembic (db)"]
    CORE --> LIC["13. Licensing (licensing)"]
    CORE --> UPD["14. Updates (updates)"]
    ADP --> DOM
    PLG --> DOM
    REC --> DOM
    DIAG --> DOM
    BKP --> DOM
    FW --> DOM
    SEC --> DOM
    REP --> DOM
    REPO --> DOM
    LIC --> DOM
    UPD --> DOM
```

---

## 2. Core Workflows

### 2.1 Application Startup

`main.py` delegates to `mobileherotool.main_entry.run()`, which invokes `bootstrap_application()`. The application launches cleanly even with zero connected phones.

```mermaid
sequenceDiagram
    participant Entry as "main.py / main_entry"
    participant Env as "EnvironmentValidator"
    participant Cfg as "ConfigManager"
    participant Log as "LoggingSetup"
    participant DB as "Alembic & DatabaseManager"
    participant DI as "ServiceContainer"
    participant State as "AppStateManager"
    participant UI as "MainWindow (PySide6)"

    Entry->>Env: validate_environment()
    Env-->>Entry: EnvironmentReport (Python 3.12+, Win64, deps)
    Entry->>Cfg: ensure_directories() (platformdirs)
    Entry->>Log: setup_logging() + global excepthooks
    Entry->>DB: upgrade_database("head") + health_check()
    DB-->>Entry: SQLite ready + APP_STARTUP audit log
    Entry->>DI: register core singletons
    Entry->>State: transition_to(READY)
    Entry->>UI: MainWindow(context).show()
```

### 2.2 Device Discovery

Long-running scans run off the Qt UI thread via `WorkerRunner`. Each `DeviceDiscoveryAdapter` (ADB, Fastboot, USB, Serial) scans passively and returns `DeviceEndpoint` objects without modifying device state.

```mermaid
flowchart LR
    UI["MainWindow"] -->|submit| WR["WorkerRunner (Background Thread)"]
    WR --> DS["DeviceService.discover_endpoints()"]
    DS --> ADB["ADB Discovery Adapter"]
    DS --> FB["Fastboot Discovery Adapter"]
    DS --> USB["USB Discovery Adapter"]
    DS --> SER["Serial Discovery Adapter"]
    ADB --> EP["List of DeviceEndpoint"]
    FB --> EP
    USB --> EP
    SER --> EP
    EP -->|Qt signal| UI
```

### 2.3 Device Identification

Once an endpoint is discovered, `DeviceService.identify_device(endpoint)` selects the matching `DeviceTransportAdapter` and runs read-only, allowlisted property queries (e.g., `getprop` over ADB or `getvar` over Fastboot). If the interface is unauthorized or inaccessible, it reports `DeviceMode.UNAUTHORIZED` or `Unknown` rather than guessing.

### 2.4 Compatibility Checking

Before any operation runs, `DeviceService.check_compatibility(device, operation_id)`:
1. Resolves the matching `ManufacturerPlugin` from `PluginRegistry.resolve_for_device(device)`.
2. Calls `plugin.check_operation_compatibility(device, operation_id)`.
3. Returns `CompatibilityResult` (`COMPATIBLE`, `INCOMPATIBLE`, `REQUIRES_CONFIRMATION`, or `UNKNOWN`).

### 2.5 Operation Execution

```mermaid
sequenceDiagram
    participant UI as "Presentation (ui)"
    participant Orch as "OperationOrchestrator"
    participant Sec as "SecurityPolicyService"
    participant Compat as "DeviceService"
    participant Adp as "DeviceTransportAdapter"
    participant Audit as "AuditLogger"

    UI->>Orch: execute(OperationRequest)
    Orch->>Sec: require_operation_confirmation(request)
    Orch->>Compat: check_compatibility(device, operation_id)
    alt Incompatible or Unconfirmed
        Orch->>Audit: log_event(outcome=NOT_APPLICABLE / ERROR)
        Orch-->>UI: OperationResult (blocked)
    else Compatible & Confirmed
        Orch->>Adp: run_allowlisted_command(endpoint, args)
        Adp-->>Orch: raw output
        Orch->>Audit: log_event(outcome=VERIFIED)
        Orch-->>UI: OperationResult (VERIFIED)
    end
```

### 2.6 FRP Recovery Case Lifecycle

MobileHeroTool implements **evidence-based FRP diagnostics and authorized recovery workflows only** (no bypass exploits, no password collection). If diagnostic interfaces are inaccessible, `FRPDiagnosticEngine` reports `DiagnosticOutcome.UNKNOWN`.

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> OWNERSHIP_PENDING: "Request ownership proof"
    OWNERSHIP_PENDING --> OWNERSHIP_VERIFIED: "Proof verified"
    OWNERSHIP_PENDING --> CLOSED_UNRESOLVED: "Proof rejected / abandoned"
    OWNERSHIP_VERIFIED --> GUIDANCE_IN_PROGRESS: "Google / Previous-Owner / Enterprise steps"
    GUIDANCE_IN_PROGRESS --> OEM_ESCALATED: "Authorized OEM workflow required"
    GUIDANCE_IN_PROGRESS --> RESOLVED_VERIFIED: "Device access verified"
    OEM_ESCALATED --> RESOLVED_VERIFIED: "OEM resolution verified"
    OEM_ESCALATED --> CLOSED_UNRESOLVED: "Unresolved"
    RESOLVED_VERIFIED --> [*]
    CLOSED_UNRESOLVED --> [*]
```

### 2.7 Plugin Loading

`PluginRegistry.load_plugins()` discovers manufacturer plugins in `mobileherotool.plugins`, validates each `PluginDescriptor` (manufacturer name, version, `FeatureStatus`), and registers them by manufacturer/model matcher. Unsupported or incomplete plugins remain marked `NOT_AVAILABLE` or `UNSUPPORTED`.

### 2.8 Error Handling

- Domain and infrastructure errors inherit from `MobileHeroError` (`EnvironmentValidationError`, `ConfigurationError`, `DatabaseError`, `MigrationError`, `DependencyResolutionError`, `ShutdownError`), each carrying a structured `code` and `details` dict.
- Uncaught exceptions on the main thread or background threads are captured by `install_global_exception_handlers()` (`sys.excepthook`, `threading.excepthook`) and logged with sensitive data masked.
- `ShutdownManager` runs cleanup hooks in LIFO order, isolates hook exceptions so remaining cleanup (DB disposal, log flush) always completes, and transitions `AppStateManager` to `STOPPED`.

### 2.9 Security Boundaries

- **No `shell=True`:** All external tool invocations use explicit argument lists validated by `SecurityPolicyService.validate_command_args()`.
- **Path Validation:** `SecurityPolicyService.validate_safe_path()` resolves paths and blocks directory traversal or writes to protected system directories.
- **Sensitive Data Masking:** `SensitiveDataFilter` masks IMEIs, serial numbers, tokens, and passwords in logs; Google account passwords are never collected or stored.
- **Confirmation Gates:** Destructive operations require `OperationRiskLevel.DESTRUCTIVE` + `user_confirmed=True` and are never auto-retried.
- **Encrypted Backups & Audit Trail:** Backups use `cryptography` encryption, and security-relevant actions are recorded in `audit_logs`.
