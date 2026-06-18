"""Sound alert using aplay. Synthesises a fallback WAV if none is bundled."""

from __future__ import annotations

import logging
import math
import shutil
import struct
import subprocess
import threading
import time
import wave
from pathlib import Path
from typing import Optional

log = logging.getLogger("diskmonitor.alert")

DEFAULT_SOUND = Path(__file__).resolve().parent / "assets" / "alert.wav"


def synthesize_wav(path: Path, duration: float = 0.6, freq: float = 880.0,
                   rate: int = 22050) -> None:
    """Generate a short sine-beep WAV at ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n = int(duration * rate)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        amp = 0.4 * 32767
        frames = bytearray()
        for i in range(n):
            t = i / rate
            # Envelope: attack/decay to avoid clicks.
            env = min(1.0, t / 0.02, (duration - t) / 0.02)
            env = max(0.0, env)
            val = int(amp * env * math.sin(2 * math.pi * freq * t))
            frames += struct.pack("<h", val)
        w.writeframes(bytes(frames))


class Alerter:
    """Plays a sound when usage exceeds a threshold, with cooldown."""

    def __init__(
        self,
        threshold: float = 85.0,
        sound_path: Optional[Path] = None,
        cooldown: float = 30.0,
        enabled: bool = True,
    ) -> None:
        self.threshold = float(threshold)
        self.sound_path = Path(sound_path) if sound_path else DEFAULT_SOUND
        self.cooldown = float(cooldown)
        self.enabled = enabled
        self._last_play = 0.0
        self._lock = threading.Lock()
        self._was_above = False  # for edge detection
        self._aplay = shutil.which("aplay")

    def _ensure_sound(self) -> bool:
        if self.sound_path.exists():
            return True
        try:
            synthesize_wav(self.sound_path)
            log.info("synthesized fallback alert sound at %s", self.sound_path)
            return True
        except OSError as exc:
            log.warning("could not synthesize fallback sound: %s", exc)
            return False

    def check(self, percent: float) -> bool:
        """Inspect a sample. Play sound on threshold crossing or while above
        subject to cooldown. Returns True if a sound was played."""
        if not self.enabled:
            return False
        if percent < self.threshold:
            self._was_above = False
            return False
        # At or above threshold.
        now = time.monotonic()
        is_edge = not self._was_above
        self._was_above = True
        if not is_edge and (now - self._last_play) < self.cooldown:
            return False
        return self._play()

    def _play(self) -> bool:
        if not self._aplay:
            log.warning("aplay not found in PATH; cannot play alert sound")
            return False
        if not self._ensure_sound():
            return False
        self._last_play = time.monotonic()
        # Non-blocking: run aplay in a daemon thread.
        threading.Thread(
            target=self._run_aplay, name="diskmonitor-aplay", daemon=True
        ).start()
        return True

    def _run_aplay(self) -> None:
        aplay = self._aplay
        if not aplay:
            return
        try:
            subprocess.run(
                [aplay, "-q", str(self.sound_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            log.warning("aplay failed: %s", exc)