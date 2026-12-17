# MobileHeroTool

Professional Windows 10/11 64-bit desktop application for second-hand Android device recovery, evidence-based FRP diagnostics, Android servicing, and mobile device management.

## Requirements

- Windows 10 or Windows 11 (64-bit)
- Python 3.12+ (64-bit)

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

## Running the Application

```powershell
python main.py
```

To run a non-GUI startup/migration/shutdown verification:

```powershell
python main.py --headless-check
```

## Running Tests

```powershell
pytest
```

## Architecture (Milestone 1)

- `src/mobileherotool/core/`: Environment validation, Pydantic configuration (`platformdirs` Windows paths), rotating file logging with sensitive identifier masking, structured exceptions, DI container, application state manager, shutdown manager, and bootstrapper.
- `src/mobileherotool/db/`: SQLAlchemy 2.0 base models, SQLite session manager (WAL + foreign keys), and programmatic Alembic migrations (`alembic/`).
- `src/mobileherotool/domain/`: Domain status enums (`FeatureStatus`, `AppLifecycleState`, `DiagnosticOutcome`).
- `src/mobileherotool/ui/`: PySide6 desktop shell (`MainWindow`).
- `src/mobileherotool/adapters/`, `plugins/`, `services/`, `repositories/`, `recovery/`, `diagnostics/`, `backup/`, `firmware/`, `security/`, `reporting/`, `licensing/`, `updates/`: Independent modular layers and `Protocol` interfaces.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete 14-layer architecture, dependency rules, and Mermaid workflow diagrams, and [docs/FEATURE_STATUS.md](docs/FEATURE_STATUS.md) for current module readiness.
