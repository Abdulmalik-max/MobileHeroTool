"""Windows serial / COM port discovery adapter using PySerial."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from serial.tools import list_ports

from mobileherotool.domain.models import DeviceEndpoint
from mobileherotool.domain.statuses import ConnectionTransport, DeviceMode


class SerialPortAdapter:
    """Discovers Windows COM / serial ports via PySerial."""

    def __init__(
        self,
        *,
        port_lister: Callable[[], list[Any]] = list_ports.comports,
    ) -> None:
        self._list_ports = port_lister

    @property
    def transport(self) -> ConnectionTransport:
        return ConnectionTransport.SERIAL

    def scan(self) -> list[DeviceEndpoint]:
        """Enumerate active COM ports with VID/PID and description."""
        try:
            ports = self._list_ports()
        except Exception:
            return []

        endpoints: list[DeviceEndpoint] = []
        for port in ports:
            device_name = getattr(port, "device", None)
            if not device_name:
                continue
            vid_num = getattr(port, "vid", None)
            pid_num = getattr(port, "pid", None)
            vid_hex = f"{vid_num:04X}" if isinstance(vid_num, int) else None
            pid_hex = f"{pid_num:04X}" if isinstance(pid_num, int) else None
            desc = getattr(port, "description", None) or device_name
            endpoints.append(
                DeviceEndpoint(
                    endpoint_id=f"serial:{device_name}",
                    transport=ConnectionTransport.SERIAL,
                    serial_or_port=device_name,
                    mode=DeviceMode.UNKNOWN,
                    usb_vid=vid_hex,
                    usb_pid=pid_hex,
                    com_port=device_name,
                    description=desc,
                    is_simulated=False,
                )
            )
        return endpoints
