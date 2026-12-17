"""Root launcher for MobileHeroTool."""

from __future__ import annotations

import sys
from pathlib import Path


def _ensure_src_on_path() -> None:
    src_dir = Path(__file__).resolve().parent / "src"
    src_str = str(src_dir)
    if src_dir.exists() and src_str not in sys.path:
        sys.path.insert(0, src_str)


def main() -> int:
    """Bootstrap and run MobileHeroTool."""
    _ensure_src_on_path()
    from mobileherotool.main_entry import run

    return run(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
