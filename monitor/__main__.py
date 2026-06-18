"""CLI entry point for the disk monitor."""

from __future__ import annotations

import argparse
import logging
import sys

from .monitor import run


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="diskmonitor-monitor",
        description="Sample disk usage and POST reports to a listener.",
    )
    p.add_argument(
        "--target", required=True,
        help="Listener address as HOST:PORT (e.g. 192.168.1.50:8000).",
    )
    p.add_argument(
        "--interval", type=int, default=60,
        help="Seconds between samples (default: 60).",
    )
    p.add_argument(
        "--mount", default="/",
        help="Mount point to sample (default: '/').",
    )
    p.add_argument(
        "--device", default=None,
        help="Optional device label included in reports (defaults to mount).",
    )
    p.add_argument(
        "--once", action="store_true",
        help="Take a single sample and exit (useful for testing).",
    )
    p.add_argument("-v", "--verbose", action="store_true", help="Debug logging.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        run(
            target=args.target,
            interval=args.interval,
            mount=args.mount,
            device=args.device,
            once=args.once,
        )
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())