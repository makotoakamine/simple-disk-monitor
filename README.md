# diskmonitor

A two-part disk-usage monitor with HTTP transport, sound alerts, and a live
usage-vs-time dashboard.

```
┌──────────────┐   POST /report (JSON)   ┌──────────────────────────────┐
│  monitor.py  │ ─────────────────────► │  listener.py (Flask)         │
│  (this host) │                         │  - SQLite persistence         │
│  samples df  │                         │  - aplay sound alert         │
└──────────────┘                         │  - Chart.js dashboard @ /    │
                                         └──────────────────────────────┘
```

## Components

- **`monitor`** — samples a mount point with `os.statvfs` and POSTs JSON to the
  listener. Tolerant of listener outages (logs and retries on next interval).
- **`listener`** — Flask app that stores samples in SQLite, plays a sound via
  `aplay` when usage crosses a configurable threshold (with cooldown), and
  serves a self-hosted Chart.js dashboard at `/`.

The listener is intended to run on a **different host** from the monitor; the
monitor points at it with `--target HOST:PORT`.

## Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) for dependency management
- `aplay` (alsa-utils) on the listener host for sound alerts
  (the listener synthesizes a fallback `alert.wav` on first alert if none is
  bundled)

## Quick start

```bash
# 1. Install deps (Flask, waitress, pytest)
uv sync

# 2. Start the listener (on the listener host)
uv run python -m listener --bind 0.0.0.0 --port 8000 --threshold 85

# 3. Start the monitor (on the monitored host), pointing at the listener
uv run python -m monitor --target LISTENER_HOST:8000 --interval 60 --mount /
```

Open `http://LISTENER_HOST:8000/` for the live dashboard.

## CLI reference

### `monitor`

```
uv run python -m monitor --target HOST:PORT [options]

  --target HOST:PORT      Listener address (required)
  --interval N            Seconds between samples (default: 60)
  --mount PATH            Mount point to sample (default: '/')
  --device NAME           Optional device label included in reports
  --once                  Take a single sample and exit
  -v, --verbose           Debug logging
```

### `listener`

```
uv run python -m listener [options]

  --bind ADDR             Bind address (default: 0.0.0.0)
  --port N                Listen port (default: 8000)
  --threshold P           Usage % at/above which alert sounds (default: 85)
  --sound PATH            WAV file played by aplay (default: assets/alert.wav)
  --alert-cooldown S       Min seconds between plays while above (default: 30)
  --no-sound              Disable sound alerts
  --db PATH               SQLite database path
  -v, --verbose           Debug logging
```

The listener uses **waitress** if available, otherwise falls back to the
Werkzeug dev server.

## HTTP API

| Method | Path                      | Description                                  |
|--------|---------------------------|----------------------------------------------|
| POST   | `/report`                 | Accept a sample (JSON body). `201` on success, `400` on invalid. |
| GET    | `/`                       | HTML dashboard (Chart.js, auto-refresh).     |
| GET    | `/api/samples?since=ISO&limit=N` | JSON array of samples (chronological). |
| GET    | `/api/latest`             | JSON of the most recent sample (or `{}`).   |
| GET    | `/healthz`                | `ok` — for load balancers / monitors.        |

### Sample JSON

```json
{
  "mount": "/",
  "device": "/dev/nvme0n1p6",
  "total": 88000000000,
  "used": 67000000000,
  "free": 12000000000,
  "percent": 85.0,
  "ts": "2026-06-18T15:32:21+00:00"
}
```

## Alert behavior

- The alert fires on the **edge** (first sample crossing the threshold), and
  re-fires while usage stays at/above the threshold subject to
  `--alert-cooldown` (default 30s).
- If `assets/alert.wav` is missing, the listener synthesizes a short sine-beep
  WAV automatically on first alert.
- Pass `--no-sound` to disable alerts entirely (useful for headless / CI use).

## Running as systemd services

Templates are in `deploy/`. Edit `ExecStart` in
`diskmonitor-monitor.service` to set your listener host, then:

```bash
sudo useradd -r -s /usr/sbin/nologin diskmonitor
sudo rsync -a . /opt/diskmonitor/
sudo cp deploy/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now diskmonitor-listener
sudo systemctl enable --now diskmonitor-monitor
```

Logs: `journalctl -u diskmonitor-listener -f` / `journalctl -u diskmonitor-monitor -f`.

## Development

```bash
uv sync                           # install dev deps (pytest)
uv run pytest -q                  # run tests
```

## Project layout

```
diskmonitor/
  pyproject.toml
  monitor/
    __init__.py
    __main__.py        CLI entry
    monitor.py         sampling + POST
  listener/
    __init__.py
    __main__.py        CLI entry
    app.py             Flask app factory
    db.py              SQLite store
    alert.py           aplay + WAV synth fallback
    static/            vendored Chart.js + date adapter (offline)
    templates/
      index.html       dashboard
    assets/            alert.wav (synthesized if absent)
    data/              samples.db (runtime)
  deploy/             systemd unit templates
  tests/              pytest suite
```