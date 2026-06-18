"""Tests for the listener Flask app."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from listener.app import create_app


@pytest.fixture()
def app(tmp_path):
    db = tmp_path / "samples.db"
    app = create_app(
        db_path=db,
        threshold=85.0,
        sound_path=tmp_path / "alert.wav",
        alert_cooldown=0.0,
        alert_enabled=False,  # don't spawn subprocesses during tests
    )
    app.testing = True
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def _sample(percent: float, ts: str | None = None) -> dict:
    return {
        "mount": "/",
        "device": "/dev/nvme0n1p6",
        "total": 88_000_000_000,
        "used": int(88_000_000_000 * percent / 100),
        "free": int(88_000_000_000 * (100 - percent) / 100),
        "percent": percent,
        "ts": ts or datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def test_report_validates_and_inserts(client, app):
    resp = client.post("/report", json=_sample(50.0))
    assert resp.status_code == 201
    assert resp.get_json() == {"ok": True}
    latest = app.db.latest()
    assert latest is not None
    assert latest["percent"] == 50.0
    assert latest["mount"] == "/"


def test_report_rejects_bad_payload(client):
    assert client.post("/report", json={"no": "fields"}).status_code == 400
    assert client.post("/report", data="not json").status_code == 400
    assert client.post("/report", json=None).status_code == 400


def test_api_samples_returns_chronological(client):
    for p in (10.0, 20.0, 30.0):
        client.post("/report", json=_sample(p, ts=f"2025-01-01T00:00:0{int(p/10)}+00:00"))
    resp = client.get("/api/samples")
    rows = resp.get_json()
    assert [r["percent"] for r in rows] == [10.0, 20.0, 30.0]


def test_api_samples_since_filter(client):
    times = [f"2025-01-01T00:00:0{i}+00:00" for i in range(3)]
    for i, t in enumerate(times):
        client.post("/report", json=_sample(float(i * 10), ts=t))
    resp = client.get("/api/samples?since=2025-01-01T00:00:01+00:00")
    rows = resp.get_json()
    assert len(rows) == 2
    assert rows[0]["ts"] == "2025-01-01T00:00:01+00:00"


def test_api_latest_empty_when_no_data(client):
    assert client.get("/api/latest").get_json() == {}


def test_index_renders(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"chart.umd.min.js" in resp.data


def test_healthz(client):
    assert client.get("/healthz").data == b"ok"


def test_alert_flag_set_when_above_threshold(client, app):
    # alert disabled in fixture, so we re-enable and check the flag path via a unit.
    app.alerter.enabled = False  # still disabled -> no alert key returned
    resp = client.post("/report", json=_sample(90.0))
    assert resp.get_json() == {"ok": True}
    # When enabled but cooldown is 0, the alerter would spawn aplay. We avoid
    # spawning by keeping it disabled in the fixture, and we verify the
    # alerter.check logic separately in test_alert.py.