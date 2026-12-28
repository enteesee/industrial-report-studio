"""Chạy ứng dụng desktop Industrial Report Studio bằng `python -m app`."""

from __future__ import annotations

import sys


def main() -> int:
    from app.ui.desktop import run_desktop_app

    return run_desktop_app(sys.argv)


if __name__ == "__main__":
    raise SystemExit(main())
