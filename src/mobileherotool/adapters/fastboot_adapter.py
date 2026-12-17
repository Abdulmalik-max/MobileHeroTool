"""Fastboot discovery and read-only bootloader diagnostic adapter."""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable, Sequence

from mobileherotool.adapters.command_runner import CommandOutput, run_allowlisted_command
from mobileherotool.domain.models import DeviceEndpoint, DeviceIdentity
from mobileherotool.domain.statuses import ConnectionTransport, DeviceMode

_GETVAR_LINE_RE = re.compile(r"^(?:\(bootloader\)\s*)?([a-zA-Z0-9_.\-]+):\s*(.*)$")
_ALLOWED_FASTBOOT_SUBCOMMANDS = frozenset({"devices", "getvar"})


class FastbootAdapter:
    """Discovers and inspects Android devices in Fastboot/Bootloader mode."""

    def __init__(
        self,
        *,
        executable_path: str | None = None,
        command_runner: Callable[..., CommandOutput] = run_allowlisted_command,
    ) -> None:
        self._explicit_exe = executable_path
        self._run = command_runner

    @property
    def transport(self) -> ConnectionTransport:
        return ConnectionTransport.FASTBOOT

    def detect_executable(self) -> str | None:
        """Locate fastboot executable on PATH or via configured path."""
        if self._explicit_exe:
            return self._explicit_exe
        return shutil.which("fastboot")

    def get_capabilities(self) -> dict[str, bool]:
        """Report supported Fastboot diagnostic capabilities."""
        available = self.detect_executable() is not None
        return {
            "executable_available": available,
            "device_discovery": available,
            "getvar_all": available,
            "bootloader_state_query": available,
        }

    def scan(self) -> list[DeviceEndpoint]:
        """Discover all connected Fastboot devices."""
        exe = self.detect_executable()
        if not exe:
            return []
        res = self._run(exe, ["devices"], timeout_seconds=8.0)
        if res.returncode != 0:
            return []

        endpoints: list[DeviceEndpoint] = []
        for line in res.stdout.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            parts = stripped.split()
            if len(parts) < 2:
                continue
            serial = parts[0]
            endpoints.append(
                DeviceEndpoint(
                    endpoint_id=f"fastboot:{serial}",
                    transport=ConnectionTransport.FASTBOOT,
                    serial_or_port=serial,
                    mode=DeviceMode.FASTBOOT_BOOTLOADER,
                    description="Fastboot Bootloader",
                    is_simulated=False,
                )
            )
        return endpoints

    def get_variables(self, serial: str) -> dict[str, str]:
        """Read Fastboot variables via `fastboot -s <serial> getvar all`."""
        exe = self.detect_executable()
        if not exe:
            return {}
        res = self._run(exe, ["-s", serial, "getvar", "all"], timeout_seconds=10.0)
        combined = "\n".join([res.stderr, res.stdout])
        variables: dict[str, str] = {}
        for line in combined.splitlines():
            m = _GETVAR_LINE_RE.match(line.strip())
            if m:
                key, val = m.group(1).strip(), m.group(2).strip()
                if key.lower() != "all":
                    variables[key] = val
        return variables

    def get_bootloader_state(self, serial: str) -> str:
        """Return 'unlocked', 'locked', or 'UNKNOWN' from verified Fastboot getvar."""
        variables = self.get_variables(serial)
        raw = variables.get("unlocked", "").strip().lower()
        if raw in {"yes", "true", "1"}:
            return "unlocked"
        if raw in {"no", "false", "0"}:
            return "locked"
        return "UNKNOWN"

    def identify(self, endpoint: DeviceEndpoint) -> DeviceIdentity:
        """Identify a Fastboot device from getvar variables."""
        variables = self.get_variables(endpoint.serial_or_port)
        return DeviceIdentity(
            device_id=endpoint.endpoint_id,
            model=variables.get("product", "Unknown"),
            codename=variables.get("product"),
            chipset=variables.get("platform"),
            transport=ConnectionTransport.FASTBOOT,
            mode=DeviceMode.FASTBOOT_BOOTLOADER,
        )

    def run_allowlisted_command(
        self,
        endpoint: DeviceEndpoint,
        args: Sequence[str],
        *,
        timeout_seconds: float = 15.0,
    ) -> str:
        """Execute an allowlisted read-only Fastboot command."""
        exe = self.detect_executable()
        if not exe:
            raise RuntimeError("Fastboot executable not found.")
        if not args or args[0] not in _ALLOWED_FASTBOOT_SUBCOMMANDS:
            raise ValueError(
                f"Fastboot subcommand '{args[0] if args else ''}' is not allowlisted."
            )
        res = self._run(
            exe,
            ["-s", endpoint.serial_or_port, *args],
            timeout_seconds=timeout_seconds,
        )
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or f"Fastboot failed with code {res.returncode}")
        return res.stderr or res.stdout
