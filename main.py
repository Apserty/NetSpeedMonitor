"""Entry point for NetSpeed Monitor."""

from __future__ import annotations

import sys

from netspeed.app import run_app


if __name__ == "__main__":
    sys.exit(run_app())
