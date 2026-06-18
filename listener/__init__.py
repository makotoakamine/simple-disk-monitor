"""Disk monitor listener: receives reports, alerts, and renders a live plot."""

from .app import create_app

__all__ = ["create_app"]