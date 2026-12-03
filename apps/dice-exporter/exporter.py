#!/usr/bin/env python3
"""Prometheus exporter for a JSON dice service."""

from __future__ import annotations

import json
import logging
import os
import signal
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlparse

from prometheus_client import REGISTRY, CollectorRegistry, Counter, Gauge, start_http_server

log = logging.getLogger("dice-exporter")

MAX_BODY = 64 * 1024
MAX_DICE = 100


class ConfigError(Exception):
    pass


class PayloadError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    url: str
    token: str
    scrape_interval: int
    request_timeout: int
    listen_port: int


def _require(env: Mapping[str, str], key: str) -> str:
    val = env.get(key, "").strip()
    if not val:
        raise ConfigError(f"Missing required env var: {key}")
    return val


def _int(env: Mapping[str, str], key: str, default: int, minimum: int = 1, maximum: int | None = None) -> int:
    raw = env.get(key, "").strip() or str(default)
    try:
        val = int(raw)
    except ValueError:
        raise ConfigError(f"{key} must be an integer") from None
    if val < minimum:
        raise ConfigError(f"{key} must be >= {minimum}")
    if maximum is not None and val > maximum:
        raise ConfigError(f"{key} must be <= {maximum}")
    return val


def _check_url(raw: str) -> None:
    try:
        parsed = urlparse(raw)
        host, _ = parsed.hostname, parsed.port
    except ValueError:
        raise ConfigError("DICE_URL must be a valid http or https URL") from None
    if parsed.scheme not in ("http", "https") or not host:
        raise ConfigError("DICE_URL must be a valid http or https URL")
    if "@" in parsed.netloc:
        raise ConfigError("DICE_URL must not contain credentials")


def load_config(env: Mapping[str, str]) -> Config:
    url = _require(env, "DICE_URL")
    token = _require(env, "DICE_TOKEN")
    _check_url(url)
    if not token.isprintable() or any(c.isspace() for c in token):
        raise ConfigError("DICE_TOKEN must not contain whitespace or control characters")
    return Config(
        url=url,
        token=token,
        scrape_interval=_int(env, "SCRAPE_INTERVAL", 30),
        request_timeout=_int(env, "REQUEST_TIMEOUT", 10),
        listen_port=_int(env, "LISTEN_PORT", 9108, maximum=65535),
    )


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # urllib would replay the Authorization header to wherever a redirect points
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def parse_dice(body: bytes) -> list[int]:
    try:
        data = json.loads(body)
    except ValueError:
        raise PayloadError("response is not valid JSON") from None
    dice = data.get("dice") if isinstance(data, dict) else None
    if not isinstance(dice, list) or not 1 <= len(dice) <= MAX_DICE:
        raise PayloadError(f"dice must be a list of 1 to {MAX_DICE} values")
    if any(type(v) is not int or not 1 <= v <= 6 for v in dice):
        raise PayloadError("dice values must be integers from 1 to 6")
    return dice


def fetch_dice(cfg: Config) -> list[int]:
    req = urllib.request.Request(
        cfg.url, headers={"Authorization": f"Bearer {cfg.token}", "Accept": "application/json"}
    )
    try:
        with _opener.open(req, timeout=cfg.request_timeout) as resp:
            body = resp.read(MAX_BODY + 1)
    except urllib.error.HTTPError as e:
        e.close()
        raise
    if len(body) > MAX_BODY:
        raise PayloadError("response too large")
    return parse_dice(body)


class Metrics:
    def __init__(self, registry: CollectorRegistry) -> None:
        self.last_roll = Gauge("dice_last_roll", "Value of each die in the last successful roll", ["die"], registry=registry)
        self.total = Gauge("dice_sum", "Sum of the last successful roll", registry=registry)
        self.rolls = Counter("dice_rolls_total", "Dice read from the service", registry=registry)
        self.errors = Gauge("dice_collect_errors", "1 if the last collection failed", registry=registry)
        self.up = Gauge("dice_up", "1 if the last collection succeeded", registry=registry)
        self.last_success = Gauge(
            "dice_last_success_timestamp_seconds", "Unix time of the last successful collection", registry=registry
        )
        self._count = 0
        self.errors.set(0)
        self.up.set(0)

    def record_success(self, dice: list[int]) -> None:
        for i, value in enumerate(dice):
            self.last_roll.labels(die=str(i)).set(value)
        for i in range(len(dice), self._count):
            self.last_roll.remove(str(i))
        self._count = len(dice)
        self.total.set(sum(dice))
        self.rolls.inc(len(dice))
        self.last_success.set(time.time())
        self.errors.set(0)
        self.up.set(1)

    def record_failure(self) -> None:
        self.errors.set(1)
        self.up.set(0)


def _reason(exc: Exception, cfg: Config) -> str:
    text = f"{type(exc).__name__}: {exc}".replace(cfg.token, "***")
    return " ".join(text.split())


def collect(cfg: Config, metrics: Metrics) -> None:
    try:
        dice = fetch_dice(cfg)
    except Exception as e:
        metrics.record_failure()
        log.error("Collection failed: %s", _reason(e, cfg))
    else:
        metrics.record_success(dice)
        log.info("Collection complete: %d dice", len(dice))


def scrape_loop(cfg: Config, metrics: Metrics, stop: threading.Event) -> None:
    while True:
        started = time.monotonic()
        collect(cfg, metrics)
        if stop.wait(max(0.0, cfg.scrape_interval - (time.monotonic() - started))):
            return


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        cfg = load_config(os.environ)
    except ConfigError as e:
        log.error("%s", e)
        return 2

    stop = threading.Event()
    # As PID 1 the kernel drops SIGTERM unless a handler is installed.
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())

    start_http_server(cfg.listen_port, registry=REGISTRY)
    threading.Thread(target=scrape_loop, args=(cfg, Metrics(REGISTRY), stop), daemon=True).start()
    log.info("Listening on :%d, scraping every %ds", cfg.listen_port, cfg.scrape_interval)
    stop.wait()
    log.info("Stopping")
    return 0


if __name__ == "__main__":
    sys.exit(main())
