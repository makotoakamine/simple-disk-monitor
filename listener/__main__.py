"""CLI entry point for the disk monitor listener."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .app import create_app


def build_parser() -> argparse.ArgumentParser:
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser(
        prog="diskmonitor-listener",
        description="Listen for disk-usage reports, alert and render a live plot.",
    )
    p.add_argument("--bind", default="0.0.0.0", help="Bind address (default: 0.0.0.0).")
    p.add_argument("--port", type=int, default=8000, help="Listen port (default: 8000).")
    p.add_argument("--threshold", type=float, default=85.0,
                   help="Usage percent at/above which the alert sounds (default: 85).")
    p.add_argument("--sound", default=str(here / "assets" / "alert.wav"),
                   help="Path to WAV file played by aplay on alert.")
    p.add_argument("--alert-cooldown", type=float, default=30.0,
                   help="Minimum seconds between sound plays while above threshold (default: 30).")
    p.add_argument("--no-sound", action="store_true", help="Disable sound alerts entirely.")
    p.add_argument("--db", default=str(here / "data" / "samples.db"),
                   help="Path to the SQLite database.")
    p.add_argument("-v", "--verbose", action="store_true", help="Debug logging.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    app = create_app(
        db_path=args.db,
        threshold=args.threshold,
        sound_path=args.sound,
        alert_cooldown=args.alert_cooldown,
        alert_enabled=not args.no_sound,
    )
    log = logging.getLogger("diskmonitor.listener")
    log.info("listening on %s:%s (threshold=%s%%)", args.bind, args.port, args.threshold)
    try:
        from waitress import serve  # type: ignore
        serve(app, host=args.bind, port=args.port, threads=8)
        return 0
    except ImportError:
        # No waitress available; fall back to the Werkzeug dev server.
        app.run(host=args.bind, port=args.port, threaded=True)
        return 0
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())