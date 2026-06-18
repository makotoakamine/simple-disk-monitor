"""Tests for the alert module (no real audio playback)."""

from __future__ import annotations

import time
from pathlib import Path

from listener.alert import Alerter, synthesize_wav


def test_synthesize_wav_creates_file(tmp_path: Path):
    p = tmp_path / "beep.wav"
    synthesize_wav(p, duration=0.1)
    assert p.exists() and p.stat().st_size > 100


def test_alert_silent_below_threshold():
    a = Alerter(threshold=85.0, cooldown=0.0, enabled=True)
    # Force _aplay to None so _play returns False without spawning.
    a._aplay = None
    assert a.check(50.0) is False
    assert a._was_above is False


def test_alert_attempts_play_above_threshold_without_aplay(tmp_path: Path):
    a = Alerter(threshold=85.0, sound_path=tmp_path / "alert.wav",
                cooldown=0.0, enabled=True)
    a._aplay = None  # simulate missing aplay
    assert a.check(90.0) is False  # _play returns False because no aplay
    # But edge detection should still record we're above.
    assert a._was_above is True


def test_cooldown_blocks_replay(monkeypatch, tmp_path: Path):
    a = Alerter(threshold=85.0, sound_path=tmp_path / "alert.wav",
                cooldown=1000.0, enabled=True)
    # Provide a fake aplay so _play proceeds.
    a._aplay = "/bin/true"
    monkeypatch.setattr(
        "listener.alert.subprocess.run",
        lambda *a, **k: None,
    )
    # Edge: should play once.
    assert a.check(90.0) is True
    # Stays above but within cooldown: should not play.
    assert a.check(90.0) is False