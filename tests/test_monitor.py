"""Tests for the monitor's sampling logic."""

from __future__ import annotations

from monitor.monitor import sample_disk


def test_sample_disk_returns_expected_fields():
    s = sample_disk(mount="/")
    for f in ("mount", "device", "total", "used", "free", "percent", "ts"):
        assert f in s
    assert s["total"] >= 0
    assert 0.0 <= s["percent"] <= 100.0
    # used + free should not exceed total (free is bavail, used = total - free).
    assert abs((s["used"] + s["free"]) - s["total"]) <= s["total"]


def test_sample_disk_device_label():
    s = sample_disk(mount="/", device="nvme0n1p6")
    assert s["device"] == "nvme0n1p6"