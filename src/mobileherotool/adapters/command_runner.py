"""Safe subprocess execution helper enforcing shell=False and allowlisted args."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CommandOutput:
    """Result of an allowlisted subprocess invocation."""

    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False


ALLOWED_EXECUTABLES = frozenset({"adb", "adb.exe", "fastboot", "fastboot.exe", "pnputil", "pnputil.exe"})


def validate_executable_name(executable: str) -> str:
    """Validate that the executable basename is in ALLOWED_EXECUTABLES."""
    name = Path(executable).name.lower()
    if name not in ALLOWED_EXECUTABLES:
        raise ValueError(f"Executable '{executable}' is not in the security allowlist.")
    return executable


def run_allowlisted_command(
    executable: str,
    args: Sequence[str],
    *,
    timeout_seconds: float = 10.0,
) -> CommandOutput:
    """Run an allowlisted executable with shell=False and explicit argument list."""
    validate_executable_name(executable)
    for arg in args:
        if "\x00" in arg:
            raise ValueError("Null byte in command argument is forbidden.")

    cmd = [executable, *args]
    try:
        proc = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )
        return CommandOutput(
            returncode=proc.returncode,
            stdout=proc.stdout or "",
            stderr=proc.stderr or "",
            timed_out=False,
        )
    except subprocess.TimeoutExpired as exc:
        return CommandOutput(
            returncode=-1,
            stdout=(exc.stdout or "") if isinstance(exc.stdout, str) else "",
            stderr=f"Command timed out after {timeout_seconds}s",
            timed_out=True,
        )
    except OSError as exc:
        return CommandOutput(
            returncode=-1,
            stdout="",
            stderr=str(exc),
            timed_out=False,
        )
