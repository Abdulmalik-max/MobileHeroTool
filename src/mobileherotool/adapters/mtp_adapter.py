"""Supported MTP / Windows Portable Devices (WPD) discovery adapter."""

from __future__ import annotations

import shutil
from collections.abc import Callable

from mobileherotool.adapters.command_runner import CommandOutput, run_allowlisted_command
from mobileherotool.adapters.usb_adapter import _VID_PID_RE, _parse_pnputil_blocks
from mobileherotool.domain.models import DeviceEndpoint
from mobileherotool.domain.statuses import ConnectionTransport, DeviceMode


class MtpDiscoveryAdapter:
    """Discovers connected MTP / Windows Portable Devices via pnputil WPD class."""

    def __init__(
        self,
        *,
        command_runner: Callable[..., CommandOutput] = run_allowlisted_command,
    ) -> None:
        self._run = command_runner

    @property
    def transport(self) -> ConnectionTransport:
        return ConnectionTransport.MTP

    def scan(self) -> list[DeviceEndpoint]:
        """Enumerate connected WPD/MTP devices."""
        pnputil_exe = shutil.which("pnputil") or "pnputil.exe"
        res = self._run(
            pnputil_exe,
            ["/enum-devices", "/class", "WPD", "/connected"],
            timeout_seconds=10.0,
        )
        if res.returncode != 0:
            return []

        endpoints: list[DeviceEndpoint] = []
        for block in _parse_pnputil_blocks(res.stdout):
            instance_id = block.get("instance id", "")
            if not instance_id:
                continue
            vid_pid_match = _VID_PID_RE.search(instance_id)
            vid = vid_pid_match.group(1).upper() if vid_pid_match else None
            pid = vid_pid_match.group(2).upper() if vid_pid_match else None
            desc = block.get("device description") or "MTP Portable Device"
            status = block.get("status")
            endpoints.append(
                DeviceEndpoint(
                    endpoint_id=f"mtp:{instance_id}",
                    transport=ConnectionTransport.MTP,
                    serial_or_port=instance_id,
                    mode=DeviceMode.ANDROID_OS,
                    usb_vid=vid,
                    usb_pid=pid,
                    driver_status=status,
                    description=desc,
                    is_simulated=False,
                )
            )
        return endpoints
