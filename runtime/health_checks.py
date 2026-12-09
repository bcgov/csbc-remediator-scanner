"""Individual health checks. Each returns {"name", "status", "detail"}; none of them changes anything.

Statuses: healthy (checked now and fine), not_connected (exists but nothing uses it yet),
degraded (works partly or something is wrong), unknown (cannot be checked from here)."""

import os
from pathlib import Path

HEALTHY, NOT_CONNECTED, DEGRADED, UNKNOWN = "healthy", "not_connected", "degraded", "unknown"
WORST_FIRST = (DEGRADED, UNKNOWN, NOT_CONNECTED, HEALTHY)  # a layer shows its worst check
DOCKER_TIMEOUT_SECONDS = float(os.environ.get("CSBC_DOCKER_TIMEOUT_SECONDS", "3"))
RUNNING = "true"


def check(name, status, detail):
    return {"name": name, "status": status, "detail": detail}


def worst(statuses):
    present = set(statuses)  # statuses may be a generator: read it once
    return next((state for state in WORST_FIRST if state in present), UNKNOWN)


def engine_check(engine):
    alive = engine.thread is not None and engine.thread.is_alive()
    if engine.error:
        return check("Engine", DEGRADED, "stopped with an error")
    return check("Engine", HEALTHY if alive else DEGRADED, "running" if alive else "not running")


def database_check(store):
    try:
        return check("Database", HEALTHY, f"open, {sum(store.counts().values())} rows")
    except Exception:  # any storage fault is a degraded database, never a crash of the health page
        return check("Database", DEGRADED, "not readable")


def file_check(name, path):
    return check(name, HEALTHY if Path(path).is_file() else DEGRADED, "present" if Path(path).is_file() else "missing")


def binary_check(name, path, enforcing):
    if not Path(path).is_file():
        return check(name, DEGRADED, "binary not built")
    return check(name, HEALTHY if enforcing else DEGRADED, "built, enforcing" if enforcing else "built, observe only")
