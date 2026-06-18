"""Flask application factory for the disk monitor listener."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request

from .alert import Alerter
from .db import SampleDB

log = logging.getLogger("diskmonitor.listener")

REQUIRED_FIELDS = ("ts", "mount", "total", "used", "free", "percent")


def _validate_sample(payload: Any) -> dict | None:
    if not isinstance(payload, dict):
        return None
    for f in REQUIRED_FIELDS:
        if f not in payload:
            return None
    try:
        return {
            "ts": str(payload["ts"]),
            "mount": str(payload["mount"]),
            "device": str(payload.get("device", payload["mount"])),
            "total": int(payload["total"]),
            "used": int(payload["used"]),
            "free": int(payload["free"]),
            "percent": float(payload["percent"]),
        }
    except (TypeError, ValueError):
        return None


def create_app(
    db_path: str | Path = "listener/data/samples.db",
    threshold: float = 85.0,
    sound_path: str | Path | None = None,
    alert_cooldown: float = 30.0,
    alert_enabled: bool = True,
) -> Flask:
    here = Path(__file__).resolve().parent
    app = Flask(
        "diskmonitor.listener",
        static_folder=str(here / "static"),
        template_folder=str(here / "templates"),
    )
    app.config["MAX_CONTENT_LENGTH"] = 65536
    app.db = SampleDB(db_path)  # type: ignore[attr-defined]
    app.alerter = Alerter(  # type: ignore[attr-defined]
        threshold=threshold,
        sound_path=Path(sound_path) if sound_path else None,
        cooldown=alert_cooldown,
        enabled=alert_enabled,
    )

    @app.route("/", methods=["GET"])
    def index():
        latest = app.db.latest()  # type: ignore[attr-defined]
        return render_template(
            "index.html",
            threshold=app.alerter.threshold,  # type: ignore[attr-defined]
            latest=latest,
        )

    @app.route("/report", methods=["POST"])
    def report():
        payload = request.get_json(silent=True)
        sample = _validate_sample(payload)
        if sample is None:
            return jsonify({"error": "invalid payload"}), 400
        app.db.insert(sample)  # type: ignore[attr-defined]
        played = app.alerter.check(sample["percent"])  # type: ignore[attr-defined]
        status: dict[str, Any] = {"ok": True}
        if played:
            status["alert"] = True
        return jsonify(status), 201

    @app.route("/api/samples", methods=["GET"])
    def api_samples():
        since = request.args.get("since")
        limit = min(int(request.args.get("limit", 5000)), 20000)
        rows = app.db.since(since, limit=limit)  # type: ignore[attr-defined]
        return jsonify(rows)

    @app.route("/api/latest", methods=["GET"])
    def api_latest():
        return jsonify(app.db.latest() or {})  # type: ignore[attr-defined]

    @app.route("/healthz", methods=["GET"])
    def healthz():
        return "ok", 200

    return app