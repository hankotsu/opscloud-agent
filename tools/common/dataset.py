"""Acceso de solo lectura al dataset sintético (cacheado por proceso / contenedor Lambda)."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path


def data_dir() -> Path:
    env = os.environ.get("OPSCLOUD_DATA_DIR")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "data" / "synthetic"


def _load(name: str):
    with open(data_dir() / name, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def metadata() -> dict:
    return _load("metadata.json")


@lru_cache(maxsize=1)
def inventory() -> list[dict]:
    return _load("inventory.json")


@lru_cache(maxsize=1)
def inventory_by_id() -> dict[str, dict]:
    return {r["resource_id"]: r for r in inventory()}


@lru_cache(maxsize=1)
def backups_by_id() -> dict[str, dict]:
    return {b["resource_id"]: b for b in _load("backups.json")}


@lru_cache(maxsize=1)
def costs() -> list[dict]:
    raw = _load("costs.json")
    cols = raw["columns"]
    return [dict(zip(cols, row, strict=True)) for row in raw["rows"]]


def as_of_dt() -> datetime:
    return datetime.strptime(metadata()["as_of"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def clear_cache() -> None:
    for fn in (metadata, inventory, inventory_by_id, backups_by_id, costs):
        fn.cache_clear()
