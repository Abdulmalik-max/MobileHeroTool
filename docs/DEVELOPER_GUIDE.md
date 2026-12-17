# MobileHeroTool Developer Guide

## 1. Environment Setup (Windows 10/11 64-bit, Python 3.12+)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e . --no-deps
```

## 2. Architecture
See [docs/ARCHITECTURE.md](ARCHITECTURE.md) for the 14 independent layers, `Protocol` interfaces, and Mermaid workflow diagrams.
- All database schema changes use SQLAlchemy 2.0 ORM models and Alembic migrations (`alembic/versions/0001`–`0006`).
- All external tool invocations use `shell=False` and explicit argument allowlists (`adapters/command_runner.py`).
- All long-running UI tasks run off the Qt main thread via `QtWorkerRunner`.

## 3. Running Tests
```powershell
pytest
```

## 4. Building Windows Executable & Portable Release
```powershell
pyinstaller --noconfirm MobileHeroTool.spec
```
Output is generated in `dist/MobileHeroTool/MobileHeroTool.exe`. To build an installer, compile `build/installer.iss` with Inno Setup.
