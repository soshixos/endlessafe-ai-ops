#!/usr/bin/env python3
"""Retry with exponential backoff + fallback + alert log (stdlib only)."""
import time


class AlertLog:
    def __init__(self):
        self.alerts = []

    def alert(self, message, level="warning"):
        self.alerts.append({"level": level, "message": message})
        print(f"  [ALERT {level}] {message}")


def run_with_retry(fn, fallback_fn=None, alert_log=None, label="call",
                   max_attempts=3, base_delay=0.5):
    last_exc = None
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001 — retry wrapper by design
            last_exc = e
            if alert_log:
                alert_log.alert(f"{label} gagal percobaan {attempt}: {e}")
            if attempt < max_attempts:
                time.sleep(base_delay * (2 ** (attempt - 1)))
    if fallback_fn is not None:
        if alert_log:
            alert_log.alert(f"{label}: memakai fallback setelah {max_attempts} percobaan")
        return fallback_fn()
    raise last_exc
