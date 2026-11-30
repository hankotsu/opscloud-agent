"""Tool: get_cost_breakdown — costos agregados por periodo, con comparación opcional."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from tools.common import dataset
from tools.common.responses import ToolError, tool_handler
from tools.common.schemas import input_schema

NAME = "get_cost_breakdown"
MAX_DAYS = 92
GROUP_FIELD = {"service": "service", "environment": "environment", "application": "application",
               "resource": "resource_id"}


def _aggregate(start: date, end: date, event: dict) -> dict[str, float]:
    s, e = start.isoformat(), end.isoformat()
    field = GROUP_FIELD[event.get("group_by", "service")]
    acc: dict[str, float] = defaultdict(float)
    for row in dataset.costs():
        if not (s <= row["date"] <= e):
            continue
        if "service" in event and row["service"] != event["service"]:
            continue
        if "environment" in event and row["environment"] != event["environment"]:
            continue
        if "application" in event and row["application"] != event["application"]:
            continue
        if "resource_id" in event and row["resource_id"] != event["resource_id"]:
            continue
        acc[row[field]] += row["cost_usd"]
    return acc


def _pct(new: float, old: float) -> float | None:
    return round((new - old) / old * 100, 1) if old else None


@tool_handler(NAME, input_schema(NAME))
def handler(event: dict) -> dict:
    start, end = date.fromisoformat(event["start_date"]), date.fromisoformat(event["end_date"])
    cov = dataset.metadata()["cost_coverage"]
    cov_start, cov_end = date.fromisoformat(cov["start"]), date.fromisoformat(cov["end"])
    if start > end:
        raise ToolError("VALIDATION_ERROR", "start_date no puede ser posterior a end_date.")
    if start < cov_start or end > cov_end:
        raise ToolError("OUT_OF_RANGE",
                        f"Solo hay datos de costo entre {cov['start']} y {cov['end']}.",
                        {"coverage": cov})
    days = (end - start).days + 1
    if days > MAX_DAYS:
        raise ToolError("VALIDATION_ERROR", f"El periodo máximo es {MAX_DAYS} días.")
    if "resource_id" in event and event["resource_id"] not in dataset.inventory_by_id():
        raise ToolError("NOT_FOUND", f"No existe el recurso '{event['resource_id']}'.")

    cur = _aggregate(start, end, event)
    total = sum(cur.values())
    warnings: list[str] = []
    prev: dict[str, float] | None = None
    prev_total = None
    if event.get("compare_previous_period"):
        p_end = start - timedelta(days=1)
        p_start = p_end - timedelta(days=days - 1)
        if p_start < cov_start:
            warnings.append(f"PREVIOUS_PERIOD_OUT_OF_RANGE: no hay datos para {p_start}..{p_end}.")
        else:
            prev = _aggregate(p_start, p_end, event)
            prev_total = sum(prev.values())

    top_n = event.get("top_n", 10)
    ordered = sorted(cur.items(), key=lambda kv: kv[1], reverse=True)
    rows = []
    for key, val in ordered[:top_n]:
        row = {"key": key, "cost_usd": round(val, 2),
               "pct_of_total": round(val / total * 100, 1) if total else 0.0}
        if prev is not None:
            pv = prev.get(key, 0.0)
            row.update(previous_cost_usd=round(pv, 2), delta_usd=round(val - pv, 2), delta_pct=_pct(val, pv))
        rows.append(row)
    return {
        "period": {"start": start.isoformat(), "end": end.isoformat(), "days": days},
        "currency": "USD",
        "group_by": event.get("group_by", "service"),
        "filters": {k: event[k] for k in ("service", "environment", "application", "resource_id") if k in event},
        "total_usd": round(total, 2),
        "previous_total_usd": round(prev_total, 2) if prev_total is not None else None,
        "delta_usd": round(total - prev_total, 2) if prev_total is not None else None,
        "delta_pct": _pct(total, prev_total) if prev_total is not None else None,
        "truncated": len(ordered) > top_n,
        "warnings": warnings,
        "rows": rows,
    }
