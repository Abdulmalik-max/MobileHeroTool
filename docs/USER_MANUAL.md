# MobileHeroTool User Manual (v0.1.0)

## 1. Overview
MobileHeroTool is a Windows 10/11 (64-bit) desktop application for second-hand Android device recovery, evidence-based FRP & lock classification, Android/network diagnostics, encrypted backups, and offline firmware inspection.

## 2. Getting Started
- Launch `MobileHeroTool.exe` (or `python main.py` from source).
- The application launches cleanly with no phone connected (`No device connected`).
- User configuration, logs, encrypted vault, and SQLite database are stored automatically in standard Windows `AppData\Local\MobileHeroTool` directories.

## 3. Core Modules
- **Dashboard**: View runtime environment, database path, and scan connected devices (`Scan Devices`).
- **Used Device Recovery**: Create and track second-hand recovery cases, attach Fernet-encrypted purchase receipts, classify locks, and launch the bilingual **Previous Owner Recovery Wizard**.
- **FRP Diagnostics**: Run the 7-category **Lock Classification Engine** and export JSON/Markdown reports.
- **Device Information / Network Tools / Android Utilities**: Connect an authorized USB-debugging (ADB) device to inspect hardware, battery, storage, RAM, SIM, LTE, IMS, VoLTE, CSC, apps, settings, masked logcat, and perform user-confirmed restarts or file transfers.
- **Backup & Restore**: Create SHA-256-verified, Fernet-encrypted backups and compatibility-checked restoration plans.
- **Firmware Manager & Partition Inspector**: Inspect Android `.img`, XML, MediaTek Scatter, UNISOC PAC, and Samsung Odin `.tar`/`.tar.md5` packages offline, read-only, with protected-partition flagging and dry-run plans.
- **Reports**: Generate localized English or Arabic reports in PDF, HTML, TXT, and JSON formats.
- **Tutorials (Help Center)** & **Driver Manager**: Search official Google & OEM guides with tracked verification dates, and view Windows USB driver status and official driver download links.
- **Settings**: Switch between **Dark Navy & Blue** and **Light** themes and **English (LTR)** / **Arabic (RTL)** languages.

## 4. Security & Policy Notice
MobileHeroTool does **not** perform FRP bypasses, does **not** collect Google account passwords or verification codes, and never modifies IMEI, MEID, or subscriber identities.
