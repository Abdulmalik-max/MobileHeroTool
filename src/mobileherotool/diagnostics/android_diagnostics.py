"""Authorized Android Diagnostics and Utilities services."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field

from mobileherotool.adapters.interfaces import DeviceTransportAdapter
from mobileherotool.core.exceptions import MobileHeroError
from mobileherotool.core.logging_setup import mask_sensitive_text
from mobileherotool.domain.models import DeviceEndpoint, OperationResult
from mobileherotool.domain.statuses import DeviceMode, DiagnosticOutcome
from mobileherotool.repositories.audit_repository import SqlAlchemyAuditLogRepository

_GETPROP_RE = re.compile(r"^\[([^\]]+)\]:\s*\[(.*)\]\s*$")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class BatteryInfo(BaseModel):
    level_percent: int | None = None
    status: str = "UNKNOWN"
    health: str = "UNKNOWN"
    temperature_c: float | None = None


class StorageInfo(BaseModel):
    filesystem: str = "/data"
    size: str = "UNKNOWN"
    used: str = "UNKNOWN"
    available: str = "UNKNOWN"
    use_percent: str = "UNKNOWN"


class RamInfo(BaseModel):
    total_kb: int | None = None
    available_kb: int | None = None


class NetworkInfo(BaseModel):
    wifi_state: str = "UNKNOWN"
    ip_addresses: list[str] = Field(default_factory=list)
    operator: str = "UNKNOWN"
    sim_state: str = "UNKNOWN"


class AppPackageInfo(BaseModel):
    package_name: str
    apk_path: str = ""
    version_name: str = ""


class AndroidDeviceOverview(BaseModel):
    """Comprehensive authorized device information & diagnostic snapshot."""

    device_id: str
    serial_masked: str
    manufacturer: str = "Unknown"
    model: str = "Unknown"
    android_version: str = "Unknown"
    build_fingerprint: str = "Unknown"
    security_patch: str = "Unknown"
    kernel: str = "Unknown"
    baseband: str = "Unknown"
    hardware: str = "Unknown"
    locale: str = "Unknown"
    battery: BatteryInfo = Field(default_factory=BatteryInfo)
    storage: StorageInfo = Field(default_factory=StorageInfo)
    ram: RamInfo = Field(default_factory=RamInfo)
    network: NetworkInfo = Field(default_factory=NetworkInfo)
    outcome: DiagnosticOutcome = DiagnosticOutcome.UNKNOWN
    collected_at: datetime = Field(default_factory=_utc_now)


class AndroidDiagnosticsService:
    """Collects authorized read-only Android device, network, app, setting, and log diagnostics."""

    def __init__(
        self,
        transport_adapter: DeviceTransportAdapter,
        audit_repository: SqlAlchemyAuditLogRepository | None = None,
    ) -> None:
        self._adapter = transport_adapter
        self._audit = audit_repository

    def _ensure_authorized(self, endpoint: DeviceEndpoint) -> None:
        if endpoint.mode in {DeviceMode.UNAUTHORIZED, DeviceMode.OFFLINE}:
            raise MobileHeroError(
                f"Device '{endpoint.serial_or_port}' is {endpoint.mode.value}; authorize USB debugging first.",
                code="MHT_DEVICE_NOT_AUTHORIZED",
            )

    def _safe_shell(self, endpoint: DeviceEndpoint, args: list[str]) -> str:
        try:
            return self._adapter.run_allowlisted_command(endpoint, ["shell", *args])
        except Exception:
            return ""

    @staticmethod
    def _parse_getprop(raw: str) -> dict[str, str]:
        props: dict[str, str] = {}
        for line in raw.splitlines():
            m = _GETPROP_RE.match(line.strip())
            if m:
                props[m.group(1)] = m.group(2)
        return props

    def collect_overview(self, endpoint: DeviceEndpoint) -> AndroidDeviceOverview:
        """Collect device, OS, hardware, battery, storage, RAM, SIM, and network info."""
        masked_serial = mask_sensitive_text(endpoint.serial_or_port)
        if endpoint.mode in {DeviceMode.UNAUTHORIZED, DeviceMode.OFFLINE}:
            return AndroidDeviceOverview(
                device_id=endpoint.endpoint_id,
                serial_masked=masked_serial,
                outcome=DiagnosticOutcome.UNKNOWN,
            )

        props = self._parse_getprop(self._safe_shell(endpoint, ["getprop"]))
        kernel_raw = self._safe_shell(endpoint, ["uname", "-a"]).strip()
        if not kernel_raw:
            kernel_raw = self._safe_shell(endpoint, ["cat", "/proc/version"]).strip()

        battery = self._parse_battery(self._safe_shell(endpoint, ["dumpsys", "battery"]))
        storage = self._parse_storage(self._safe_shell(endpoint, ["df", "-h", "/data"]))
        ram = self._parse_ram(self._safe_shell(endpoint, ["cat", "/proc/meminfo"]))
        network = self.collect_network_info(endpoint, props=props)

        overview = AndroidDeviceOverview(
            device_id=endpoint.endpoint_id,
            serial_masked=masked_serial,
            manufacturer=props.get("ro.product.manufacturer", "Unknown"),
            model=props.get("ro.product.model", "Unknown"),
            android_version=props.get("ro.build.version.release", "Unknown"),
            build_fingerprint=props.get("ro.build.fingerprint", "Unknown"),
            security_patch=props.get("ro.build.version.security_patch", "Unknown"),
            kernel=kernel_raw or "Unknown",
            baseband=props.get("gsm.version.baseband", "Unknown"),
            hardware=props.get("ro.hardware") or props.get("ro.board.platform", "Unknown"),
            locale=props.get("persist.sys.locale") or props.get("ro.product.locale", "Unknown"),
            battery=battery,
            storage=storage,
            ram=ram,
            network=network,
            outcome=DiagnosticOutcome.VERIFIED if props else DiagnosticOutcome.UNKNOWN,
        )

        if self._audit is not None:
            self._audit.record(
                event_type="ANDROID_DIAGNOSTICS_OVERVIEW",
                actor="diagnostics",
                target=masked_serial,
                outcome=overview.outcome,
                details={"model": overview.model, "android": overview.android_version},
            )
        return overview

    def collect_network_info(
        self,
        endpoint: DeviceEndpoint,
        *,
        props: dict[str, str] | None = None,
    ) -> NetworkInfo:
        if props is None:
            props = self._parse_getprop(self._safe_shell(endpoint, ["getprop"]))
        wifi_raw = self._safe_shell(endpoint, ["dumpsys", "wifi"])
        ip_raw = self._safe_shell(endpoint, ["ip", "addr"])

        wifi_state = "ENABLED" if "Wi-Fi is enabled" in wifi_raw else (
            "DISABLED" if "Wi-Fi is disabled" in wifi_raw else "UNKNOWN"
        )
        ips = re.findall(r"\binet\s+(\d+\.\d+\.\d+\.\d+)", ip_raw)
        ips = [ip for ip in ips if not ip.startswith("127.")]

        return NetworkInfo(
            wifi_state=wifi_state,
            ip_addresses=ips,
            operator=props.get("gsm.operator.alpha") or props.get("gsm.sim.operator.alpha", "UNKNOWN"),
            sim_state=props.get("gsm.sim.state", "UNKNOWN"),
        )

    def list_installed_apps(self, endpoint: DeviceEndpoint) -> list[AppPackageInfo]:
        self._ensure_authorized(endpoint)
        raw = self._safe_shell(endpoint, ["pm", "list", "packages", "-f"])
        apps: list[AppPackageInfo] = []
        for line in raw.splitlines():
            stripped = line.strip()
            if not stripped.startswith("package:"):
                continue
            body = stripped[len("package:") :]
            if "=" in body:
                apk_path, pkg = body.rsplit("=", 1)
                apps.append(AppPackageInfo(package_name=pkg.strip(), apk_path=apk_path.strip()))
            else:
                apps.append(AppPackageInfo(package_name=body.strip()))
        return apps

    def get_app_info(self, endpoint: DeviceEndpoint, package_name: str) -> AppPackageInfo:
        self._ensure_authorized(endpoint)
        if not re.match(r"^[a-zA-Z0-9_.\-]+$", package_name):
            raise MobileHeroError("Invalid package name.", code="MHT_INVALID_PACKAGE")
        raw = self._safe_shell(endpoint, ["dumpsys", "package", package_name])
        ver_match = re.search(r"versionName=([^\s]+)", raw)
        return AppPackageInfo(
            package_name=package_name,
            version_name=ver_match.group(1) if ver_match else "",
        )

    def inspect_settings(
        self,
        endpoint: DeviceEndpoint,
        *,
        namespace: str = "system",
    ) -> dict[str, str]:
        self._ensure_authorized(endpoint)
        if namespace not in {"system", "secure", "global"}:
            raise MobileHeroError("Invalid settings namespace.", code="MHT_INVALID_NAMESPACE")
        raw = self._safe_shell(endpoint, ["settings", "list", namespace])
        settings: dict[str, str] = {}
        for line in raw.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                settings[k.strip()] = mask_sensitive_text(v.strip())
        return settings

    def collect_device_logs(
        self,
        endpoint: DeviceEndpoint,
        output_path: Path,
        *,
        lines: int = 200,
    ) -> Path:
        self._ensure_authorized(endpoint)
        target = output_path.expanduser().resolve()
        if target.exists() and target.is_dir():
            raise MobileHeroError(f"Expected file path, got directory '{target}'.")
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = self._adapter.run_allowlisted_command(
            endpoint,
            ["logcat", "-d", "-t", str(max(1, min(lines, 2000)))],
        )
        target.write_text(mask_sensitive_text(raw), encoding="utf-8")
        return target

    def export_diagnostic_report(
        self,
        overview: AndroidDeviceOverview,
        output_path: Path,
        *,
        fmt: str = "json",
    ) -> Path:
        target = output_path.expanduser().resolve()
        if target.exists() and target.is_dir():
            raise MobileHeroError(f"Expected file path, got directory '{target}'.")
        target.parent.mkdir(parents=True, exist_ok=True)

        if fmt == "md":
            md = "\n".join(
                [
                    "# MobileHeroTool Android Diagnostic Report",
                    f"- **Device:** {overview.manufacturer} {overview.model} ({overview.serial_masked})",
                    f"- **Android:** {overview.android_version} (Security Patch: {overview.security_patch})",
                    f"- **Fingerprint:** `{overview.build_fingerprint}`",
                    f"- **Kernel:** `{overview.kernel}`",
                    f"- **Baseband:** `{overview.baseband}` | **Hardware:** `{overview.hardware}`",
                    f"- **Battery:** {overview.battery.level_percent}% ({overview.battery.status})",
                    f"- **Storage:** {overview.storage.used}/{overview.storage.size} (Free: {overview.storage.available})",
                    f"- **RAM Total/Avail (kB):** {overview.ram.total_kb} / {overview.ram.available_kb}",
                    f"- **Network:** Wi-Fi={overview.network.wifi_state}, SIM={overview.network.sim_state}",
                ]
            )
            target.write_text(md, encoding="utf-8")
        else:
            target.write_text(
                json.dumps(overview.model_dump(mode="json"), indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        return target

    @staticmethod
    def _parse_battery(raw: str) -> BatteryInfo:
        level = re.search(r"level:\s*(\d+)", raw)
        temp = re.search(r"temperature:\s*(\d+)", raw)
        status = re.search(r"status:\s*(\d+)", raw)
        health = re.search(r"health:\s*(\d+)", raw)
        return BatteryInfo(
            level_percent=int(level.group(1)) if level else None,
            status=status.group(1) if status else "UNKNOWN",
            health=health.group(1) if health else "UNKNOWN",
            temperature_c=(int(temp.group(1)) / 10.0) if temp else None,
        )

    @staticmethod
    def _parse_storage(raw: str) -> StorageInfo:
        for line in raw.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 5:
                return StorageInfo(
                    filesystem=parts[0],
                    size=parts[1],
                    used=parts[2],
                    available=parts[3],
                    use_percent=parts[4],
                )
        return StorageInfo()

    @staticmethod
    def _parse_ram(raw: str) -> RamInfo:
        total = re.search(r"MemTotal:\s*(\d+)\s*kB", raw)
        avail = re.search(r"MemAvailable:\s*(\d+)\s*kB", raw)
        return RamInfo(
            total_kb=int(total.group(1)) if total else None,
            available_kb=int(avail.group(1)) if avail else None,
        )


class AndroidUtilitiesService:
    """Authorized Android utility operations (APK install, file push/pull, confirmed reboot)."""

    def __init__(
        self,
        transport_adapter: DeviceTransportAdapter,
        audit_repository: SqlAlchemyAuditLogRepository | None = None,
    ) -> None:
        self._adapter = transport_adapter
        self._audit = audit_repository

    def install_apk(
        self,
        endpoint: DeviceEndpoint,
        apk_path: Path,
        *,
        user_confirmed: bool,
    ) -> OperationResult:
        if not user_confirmed:
            raise MobileHeroError("APK installation requires user confirmation.", code="MHT_CONFIRM_REQUIRED")
        resolved = apk_path.expanduser().resolve()
        if not resolved.exists() or not resolved.is_file() or resolved.suffix.lower() != ".apk":
            raise MobileHeroError(f"Invalid APK file: '{resolved}'.", code="MHT_INVALID_APK")
        out = self._adapter.run_allowlisted_command(endpoint, ["install", str(resolved)])
        if self._audit is not None:
            self._audit.record(
                event_type="ANDROID_APK_INSTALLED",
                actor="user",
                target=mask_sensitive_text(endpoint.serial_or_port),
                outcome=DiagnosticOutcome.VERIFIED,
                details={"apk": resolved.name},
            )
        return OperationResult(
            operation_id="util.install_apk",
            outcome=DiagnosticOutcome.VERIFIED,
            message=out.strip() or f"Installed {resolved.name}",
        )

    def push_file(
        self,
        endpoint: DeviceEndpoint,
        local_path: Path,
        remote_path: str,
        *,
        user_confirmed: bool,
    ) -> OperationResult:
        if not user_confirmed:
            raise MobileHeroError("File push requires user confirmation.", code="MHT_CONFIRM_REQUIRED")
        src = local_path.expanduser().resolve()
        if not src.exists() or not src.is_file():
            raise MobileHeroError(f"Local file not found: '{src}'.", code="MHT_FILE_NOT_FOUND")
        if not remote_path.startswith("/sdcard/") and not remote_path.startswith("/data/local/tmp/"):
            raise MobileHeroError(
                "Remote push path must be under /sdcard/ or /data/local/tmp/.",
                code="MHT_UNSAFE_REMOTE_PATH",
            )
        out = self._adapter.run_allowlisted_command(endpoint, ["push", str(src), remote_path])
        return OperationResult(
            operation_id="util.push_file",
            outcome=DiagnosticOutcome.VERIFIED,
            message=out.strip() or f"Pushed {src.name} -> {remote_path}",
        )

    def pull_file(
        self,
        endpoint: DeviceEndpoint,
        remote_path: str,
        local_path: Path,
        *,
        user_confirmed: bool,
    ) -> OperationResult:
        if not user_confirmed:
            raise MobileHeroError("File pull requires user confirmation.", code="MHT_CONFIRM_REQUIRED")
        dst = local_path.expanduser().resolve()
        dst.parent.mkdir(parents=True, exist_ok=True)
        out = self._adapter.run_allowlisted_command(endpoint, ["pull", remote_path, str(dst)])
        return OperationResult(
            operation_id="util.pull_file",
            outcome=DiagnosticOutcome.VERIFIED,
            message=out.strip() or f"Pulled {remote_path} -> {dst.name}",
        )

    def restart_device(
        self,
        endpoint: DeviceEndpoint,
        *,
        mode: str = "system",
        user_confirmed: bool,
    ) -> OperationResult:
        if not user_confirmed:
            raise MobileHeroError(
                "Device restart requires explicit user confirmation.",
                code="MHT_CONFIRM_REQUIRED",
            )
        args = ["reboot"] if mode == "system" else ["reboot", mode]
        out = self._adapter.run_allowlisted_command(endpoint, args)
        if self._audit is not None:
            self._audit.record(
                event_type="ANDROID_DEVICE_RESTART",
                actor="user",
                target=mask_sensitive_text(endpoint.serial_or_port),
                outcome=DiagnosticOutcome.VERIFIED,
                details={"mode": mode},
            )
        return OperationResult(
            operation_id="util.restart_device",
            outcome=DiagnosticOutcome.VERIFIED,
            message=out.strip() or f"Restart command sent (mode={mode}).",
        )
