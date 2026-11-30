"""Tool: get_inventory — consulta el inventario de recursos de la nube sintética."""

from __future__ import annotations

import difflib
from collections import Counter

from tools.common import dataset
from tools.common.responses import ToolError, tool_handler
from tools.common.schemas import input_schema

NAME = "get_inventory"
FIELDS = ("resource_id", "type", "environment", "application", "region", "state", "compartment",
          "shape", "ocpus", "memory_gb", "size_gb", "storage_gb", "attached_to", "created_at", "tags")


def _project(r: dict) -> dict:
    return {k: r[k] for k in FIELDS if k in r}


def _not_found(resource_id: str) -> ToolError:
    close = difflib.get_close_matches(resource_id, list(dataset.inventory_by_id()), n=3, cutoff=0.6)
    return ToolError("NOT_FOUND", f"No existe el recurso '{resource_id}' en el inventario.",
                     {"similar_ids": close})


@tool_handler(NAME, input_schema(NAME))
def handler(event: dict) -> dict:
    limit = event.get("limit", 25)
    if "resource_id" in event:
        r = dataset.inventory_by_id().get(event["resource_id"])
        if r is None:
            raise _not_found(event["resource_id"])
        matched = [r]
    else:
        matched = []
        for r in dataset.inventory():
            if "resource_type" in event and r["type"] != event["resource_type"]:
                continue
            if "environment" in event and r["environment"] != event["environment"]:
                continue
            if "application" in event and r["application"] != event["application"]:
                continue
            if "region" in event and r["region"] != event["region"]:
                continue
            if "state" in event and r.get("state") != event["state"]:
                continue
            if "missing_tag" in event and (r.get("tags") or {}).get(event["missing_tag"]):
                continue
            if event.get("unattached_only") and not (
                r["type"] in {"block_volume", "boot_volume"} and not r.get("attached_to")
            ):
                continue
            matched.append(r)
    items = [_project(r) for r in matched[:limit]]
    return {
        "total_matched": len(matched),
        "returned": len(items),
        "truncated": len(matched) > limit,
        "filters": {k: v for k, v in event.items() if k != "limit"},
        "count_by_type": dict(Counter(r["type"] for r in matched)),
        "items": items,
    }
