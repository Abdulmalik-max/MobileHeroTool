"""Windows USB PnP discovery adapter with arrival/removal detection and driver status."""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from typing import Any

from serial.tools import list_ports

from mobileherotool.adapters.command_runner import CommandOutput, run_allowlisted_command
from mobileherotool.domain.models import DeviceEndpoint
from mobileherotool.domain.statuses import ConnectionTransport, DeviceMode

_VID_PID_RE = re.compile(r"VID_([0-9A-Fa-f]{4})&PID_([0-9A-Fa-f]{4})")
_COM_RE = re.compile(r"\((COM\d+)\)")


def _parse_pnputil_blocks(output: str) -> list[dict[str, str]]:
    """Parse pnputil /enum-devices output into key-value blocks."""
    blocks: list[dict[str, str]] = []
    current: dict[str, str] = {}
    for line in output.splitlines():
        stripped = line.strip()
        if not stripped:
            if current:
                blocks.append(current)
                current = {}
            continue
        if ":" in stripped:
            key, val = stripped.split(":", 1)
            current[key.strip().lower()] = val.strip()
    if current:
        blocks.append(current)
    return blocks


class WindowsUsbDiscoveryAdapter:
    """Discovers connected USB devices, VID/PID, COM ports, and driver status."""

    def __init__(
        self,
        *,
        command_runner: Callable[..., CommandOutput] = run_allowlisted_command,
        port_lister: Callable[[], list[Any]] = list_ports.comports,
    ) -> None:
        self._run = command_runner
        self._list_ports = port_lister
        self._last_ids: set[str] = set()

    @property
    def transport(self) -> ConnectionTransport:
        return ConnectionTransport.USB

    def _com_port_map(self) -> dict[tuple[str, str], str]:
        mapping: dict[tuple[str, str], str] = {}
        try:
            for port in self._list_ports():
                vid = getattr(port, "vid", None)
                pid = getattr(port, "pid", None)
                dev = getattr(port, "device", None)
                if isinstance(vid, int) and isinstance(pid, int) and dev:
                    mapping[(f"{vid:04X}", f"{pid:04X}")] = dev
        except Exception:
            pass
        return mapping

    def scan(self) -> list[DeviceEndpoint]:
        """Enumerate connected USB devices via pnputil (shell=False) + COM correlation."""
        pnputil_exe = shutil.which("pnputil") or "pnputil.exe"
        res = self._run(pnputil_exe, ["/enum-devices", "/connected"], timeout_seconds=10.0)
        if res.returncode != 0:
            return []

        com_map = self._com_port_map()
        endpoints: list[DeviceEndpoint] = []
        for block in _parse_pnputil_blocks(res.stdout):
            instance_id = block.get("instance id", "")
            if not instance_id.upper().startswith("USB\\"):
                continue
            vid_pid_match = _VID_PID_RE.search(instance_id)
            if not vid_pid_match:
                continue
            vid = vid_pid_match.group(1).upper()
            pid = vid_pid_match.group(2).upper()
            desc = block.get("device description") or f"USB Device {vid}:{pid}"
            status = block.get("status") or block.get("driver name")
            com_match = _COM_RE.search(desc)
            com_port = com_match.group(1) if com_match else com_map.get((vid, pid))

            endpoints.append(
                DeviceEndpoint(
                    endpoint_id=f"usb:{instance_id}",
                    transport=ConnectionTransport.USB,
                    serial_or_port=instance_id,
                    mode=DeviceMode.UNKNOWN,
                    usb_vid=vid,
                    usb_pid=pid,
                    com_port=com_port,
                    driver_status=status,
                    description=desc,
                    is_simulated=False,
                )
            )
        return endpoints

    def detect_changes(self) -> tuple[list[DeviceEndpoint], list[str]]:
        """Detect USB arrival and removal events since the last scan."""
        current = self.scan()
        current_ids = {ep.endpoint_id for ep in current}
        added = [ep for ep in current if ep.endpoint_id not in self._last_ids]
        removed = sorted(self._last_ids - current_ids)
        self._last_ids = current_ids
        return added, removed
