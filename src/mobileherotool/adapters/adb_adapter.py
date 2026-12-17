"""ADB discovery and read-only diagnostic transport adapter."""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable, Sequence

from mobileherotool.adapters.command_runner import CommandOutput, run_allowlisted_command
from mobileherotool.domain.models import DeviceEndpoint, DeviceIdentity
from mobileherotool.domain.statuses import ConnectionTransport, DeviceMode

_GETPROP_LINE_RE = re.compile(r"^\[([^\]]+)\]:\s*\[(.*)\]\s*$")
_ALLOWED_ADB_SUBCOMMANDS = frozenset(
    {"devices", "version", "get-state", "shell", "install", "push", "pull", "reboot", "logcat"}
)
_ALLOWED_SHELL_BINARIES = frozenset(
    {"getprop", "uname", "cat", "dumpsys", "df", "pm", "settings", "ip", "content"}
)
_ALLOWED_CAT_PATHS = frozenset({"/proc/version", "/proc/meminfo"})
_ALLOWED_REBOOT_MODES = frozenset({"", "bootloader", "recovery"})


class AdbAdapter:
    """Discovers and inspects Android devices over ADB without shell=True."""

    def __init__(
        self,
        *,
        executable_path: str | None = None,
        command_runner: Callable[..., CommandOutput] = run_allowlisted_command,
    ) -> None:
        self._explicit_exe = executable_path
        self._run = command_runner
        self._last_serials: set[str] = set()

    @property
    def transport(self) -> ConnectionTransport:
        return ConnectionTransport.ADB

    def detect_executable(self) -> str | None:
        """Locate the adb executable on PATH or via configured path."""
        if self._explicit_exe:
            return self._explicit_exe
        return shutil.which("adb")

    def check_version(self) -> str | None:
        """Return ADB version string if adb is available, else None."""
        exe = self.detect_executable()
        if not exe:
            return None
        res = self._run(exe, ["version"], timeout_seconds=5.0)
        if res.returncode != 0 or not res.stdout.strip():
            return None
        return res.stdout.strip().splitlines()[0].strip()

    @staticmethod
    def _map_state_to_mode(state: str) -> DeviceMode:
        mapping = {
            "device": DeviceMode.ANDROID_OS,
            "unauthorized": DeviceMode.UNAUTHORIZED,
            "offline": DeviceMode.OFFLINE,
            "recovery": DeviceMode.RECOVERY,
            "sideload": DeviceMode.RECOVERY,
        }
        return mapping.get(state.strip().lower(), DeviceMode.UNKNOWN)

    def scan(self) -> list[DeviceEndpoint]:
        """Discover all attached ADB devices (authorized, unauthorized, offline)."""
        exe = self.detect_executable()
        if not exe:
            self._last_serials = set()
            return []

        res = self._run(exe, ["devices", "-l"], timeout_seconds=8.0)
        if res.returncode != 0:
            self._last_serials = set()
            return []

        endpoints: list[DeviceEndpoint] = []
        for line in res.stdout.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("List of devices"):
                continue
            parts = stripped.split()
            if len(parts) < 2:
                continue
            serial = parts[0]
            state = parts[1]
            mode = self._map_state_to_mode(state)
            desc = " ".join(parts[2:]) if len(parts) > 2 else f"ADB ({state})"
            endpoints.append(
                DeviceEndpoint(
                    endpoint_id=f"adb:{serial}",
                    transport=ConnectionTransport.ADB,
                    serial_or_port=serial,
                    mode=mode,
                    description=desc,
                    is_simulated=False,
                )
            )
        return endpoints

    def detect_changes(self) -> tuple[list[DeviceEndpoint], list[str]]:
        """Scan ADB devices and return (newly_connected, disconnected_serials)."""
        current = self.scan()
        current_serials = {ep.serial_or_port for ep in current}
        added = [ep for ep in current if ep.serial_or_port not in self._last_serials]
        removed = sorted(self._last_serials - current_serials)
        self._last_serials = current_serials
        return added, removed

    def read_properties(self, serial: str) -> dict[str, str]:
        """Read Android system properties via `adb -s <serial> shell getprop`."""
        exe = self.detect_executable()
        if not exe:
            return {}
        res = self._run(exe, ["-s", serial, "shell", "getprop"], timeout_seconds=10.0)
        if res.returncode != 0:
            return {}
        props: dict[str, str] = {}
        for line in res.stdout.splitlines():
            m = _GETPROP_LINE_RE.match(line.strip())
            if m:
                props[m.group(1)] = m.group(2)
        return props

    def identify(self, endpoint: DeviceEndpoint) -> DeviceIdentity:
        """Identify an ADB device from read-only getprop values."""
        if endpoint.mode in {DeviceMode.UNAUTHORIZED, DeviceMode.OFFLINE}:
            return DeviceIdentity(
                device_id=endpoint.endpoint_id,
                transport=ConnectionTransport.ADB,
                mode=endpoint.mode,
            )

        props = self.read_properties(endpoint.serial_or_port)
        if not props:
            return DeviceIdentity(
                device_id=endpoint.endpoint_id,
                transport=ConnectionTransport.ADB,
                mode=endpoint.mode,
            )

        return DeviceIdentity(
            device_id=endpoint.endpoint_id,
            manufacturer=props.get("ro.product.manufacturer", "Unknown"),
            brand=props.get("ro.product.brand", "Unknown"),
            model=props.get("ro.product.model", "Unknown"),
            codename=props.get("ro.product.device"),
            android_version=props.get("ro.build.version.release"),
            security_patch=props.get("ro.build.version.security_patch"),
            build_fingerprint=props.get("ro.build.fingerprint"),
            chipset=props.get("ro.board.platform") or props.get("ro.hardware"),
            transport=ConnectionTransport.ADB,
            mode=endpoint.mode,
        )

    def run_allowlisted_command(
        self,
        endpoint: DeviceEndpoint,
        args: Sequence[str],
        *,
        timeout_seconds: float = 15.0,
    ) -> str:
        """Execute an allowlisted ADB command for the endpoint."""
        exe = self.detect_executable()
        if not exe:
            raise RuntimeError("ADB executable not found.")
        if not args or args[0] not in _ALLOWED_ADB_SUBCOMMANDS:
            raise ValueError(f"ADB subcommand '{args[0] if args else ''}' is not allowlisted.")

        sub = args[0]
        if sub == "shell":
            if len(args) < 2 or args[1] not in _ALLOWED_SHELL_BINARIES:
                raise ValueError(
                    f"Shell command '{args[1] if len(args) > 1 else ''}' is not allowlisted."
                )
            if args[1] == "cat" and (len(args) < 3 or args[2] not in _ALLOWED_CAT_PATHS):
                raise ValueError("Only /proc/version and /proc/meminfo are allowlisted for cat.")
            if args[1] == "pm" and (len(args) < 3 or args[2] != "list"):
                raise ValueError("Only 'pm list' is allowlisted for pm.")
            if args[1] == "settings" and (len(args) < 3 or args[2] not in {"list", "get"}):
                raise ValueError("Only 'settings list' and 'settings get' are allowlisted.")
            if args[1] == "content" and (
                len(args) < 5
                or args[2] != "query"
                or args[3] != "--uri"
                or args[4] != "content://telephony/carriers"
            ):
                raise ValueError(
                    "Only read-only 'content query --uri content://telephony/carriers' is allowlisted."
                )
        elif sub == "reboot":
            mode = args[1] if len(args) > 1 else ""
            if mode not in _ALLOWED_REBOOT_MODES:
                raise ValueError(f"Reboot mode '{mode}' is not allowlisted.")

        res = self._run(
            exe,
            ["-s", endpoint.serial_or_port, *args],
            timeout_seconds=timeout_seconds,
        )
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or f"ADB failed with code {res.returncode}")
        return res.stdout
