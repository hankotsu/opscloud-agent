from __future__ import annotations

import json
from functools import cache
from pathlib import Path

SCHEMA_DIR = Path(__file__).resolve().parents[1] / "schemas"


@cache
def load(name: str) -> dict:
    with open(SCHEMA_DIR / f"{name}.json", encoding="utf-8") as f:
        return json.load(f)


def input_schema(tool: str) -> dict:
    return load(f"{tool}.input")


def output_schema(tool: str) -> dict:
    return load(f"{tool}.output")
