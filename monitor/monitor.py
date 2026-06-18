"""Core sampling and reporting logic for the disk monitor."""

from __future__ import annotations

import json
import logging
import os
import signal
import socket
import time
from datetime import datetime, timezone
from typing import Optional
from urllib import error, request

log = logging.getLogger("diskmonitor.monitor")


def sample_disk(mount: str = "/", device: Optional[str] = None) -> dict:
    """Return a sample dict describing current usage of ``mount``."""
    st = os.statvfs(mount)
    block_size = st.f_frsize
    total = st.f_blocks * block_size
    free = st.f_bavail * block_size
    used = total - free
    percent = (used / total * 100) if total else 0.0
    return {
        "mount": mount,
        "device": device or mount,
        "total": int(total),
        "used": int(used),
        "free": int(free),
        "percent": round(percent, 2),
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def send_report(sample: dict, target: str, timeout: float = 5.0) -> bool:
    """POST a sample JSON to ``http://<target>/report``. Return True on success."""
    url = f"http://{target.rstrip('/')}/report"
    data = json.dumps(sample).encode("utf-8")
    req = request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (error.URLError, socket.timeout, OSError) as exc:
        log.warning("POST to %s failed: %s", url, exc)
        return False


def run(
    target: str,
    interval: int = 60,
    mount: str = "/",
    device: Optional[str] = None,
    once: bool = False,
) -> None:
    """Sample loop. Runs until interrupted or ``once`` is True."""
    stop = {"flag": False}

    def _handler(signum, frame):  # noqa: ARG001
        log.info("received signal %s, stopping", signum)
        stop["flag"] = True

    signal.signal(signal.SIGINT, _handler)
    signal.signal(signal.SIGTERM, _handler)

    log.info(
        "monitor starting: target=%s interval=%ss mount=%s device=%s",
        target, interval, mount, device or mount,
    )
    while not stop["flag"]:
        sample = sample_disk(mount=mount, device=device)
        log.debug("sample: %s", sample)
        send_report(sample, target)
        if once:
            break
        # Sleep in small increments so signals are responsive.
        slept = 0
        while slept < interval and not stop["flag"]:
            time.sleep(min(1, interval - slept))
            slept += 1
    log.info("monitor stopped")