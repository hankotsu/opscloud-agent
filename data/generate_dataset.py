"""Genera el dataset 100 % sintético de una nube ficticia (Nimbus Andes S.A.C.).

No contiene datos de ningún cliente ni empleador. Es determinístico: misma semilla,
mismos archivos. Uso:

    python data/generate_dataset.py --seed 42 --out data/synthetic
"""

from __future__ import annotations

import argparse
import json
import random
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

COMPANY = "Nimbus Andes S.A.C. (ficticia)"
AS_OF = datetime(2026, 11, 30, 12, 0, 0, tzinfo=UTC)
PERIOD_START = date(2026, 9, 1)
PERIOD_END = date(2026, 11, 30)

APPS = {
    # app: (owner_team, cost_center, tiene_db, tiene_fs, tiene_lb)
    "facturacion": ("equipo-finanzas-ti", "CC-110", True, False, True),
    "portal-clientes": ("equipo-canales", "CC-120", True, False, True),
    "gis": ("equipo-geodatos", "CC-130", False, True, False),
    "erp": ("equipo-erp", "CC-140", True, False, False),
    "mesa-ayuda": ("equipo-soporte", "CC-150", False, False, False),
    "datalake": ("equipo-datos", "CC-160", False, True, False),
}
ENVS = ["PROD", "QA", "DEV"]
VM_COUNT = {"PROD": 2, "QA": 1, "DEV": 1}
REGION = {"PROD": "sa-region-1", "QA": "sa-region-1", "DEV": "sa-region-1"}
DR_REGION = "sa-region-2"

# Tarifas ILUSTRATIVAS (USD) solo para generar costos sintéticos coherentes.
RATE_OCPU_HOUR = 0.025
RATE_GB_RAM_HOUR = 0.0015
RATE_BLOCK_GB_MONTH = 0.0255
RATE_FS_GB_MONTH = 0.30
RATE_OBJ_GB_MONTH = 0.0255
RATE_DB_OCPU_HOUR = 0.34
RATE_LB_HOUR = 0.0113
RATE_NAT_DAY = 1.10

SERVICE_BY_TYPE = {
    "compute": "Compute",
    "boot_volume": "Block Storage",
    "block_volume": "Block Storage",
    "db_system": "Database",
    "file_system": "File Storage",
    "bucket": "Object Storage",
    "load_balancer": "Networking",
    "nat_gateway": "Networking",
}

BACKUP_POLICY = {"PROD": ("gold", 24, 30), "QA": ("silver", 72, 14), "DEV": ("bronze", 168, 7)}


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_inventory(rng: random.Random) -> list[dict]:
    items: list[dict] = []

    def add(**kw):
        kw.setdefault("region", REGION[kw["environment"]])
        kw.setdefault("state", "AVAILABLE")
        kw.setdefault("created_at", _iso(datetime(2026, 3, 15, tzinfo=UTC)))
        items.append(kw)

    for app, (owner, cc, has_db, has_fs, has_lb) in APPS.items():
        for env in ENVS:
            env_l = env.lower()
            tags = {"owner_team": owner, "cost_center": cc, "application": app}
            for n in range(1, VM_COUNT[env] + 1):
                vm_id = f"vm-{app}-{env_l}-{n:02d}"
                ocpus = {"PROD": 4, "QA": 2, "DEV": 1}[env]
                state = "STOPPED" if (env == "DEV" and app in {"gis", "mesa-ayuda"}) else "RUNNING"
                add(
                    resource_id=vm_id, type="compute", environment=env, application=app,
                    compartment=f"cmp-{env_l}-{app}", shape="VM.Standard.E5.Flex",
                    ocpus=ocpus, memory_gb=ocpus * 16, state=state, tags=dict(tags),
                )
                add(
                    resource_id=f"bv-{app}-{env_l}-{n:02d}-boot", type="boot_volume",
                    environment=env, application=app, compartment=f"cmp-{env_l}-{app}",
                    size_gb=100, attached_to=vm_id, tags=dict(tags),
                )
                if env == "PROD":
                    add(
                        resource_id=f"vol-{app}-{env_l}-{n:02d}-data", type="block_volume",
                        environment=env, application=app, compartment=f"cmp-{env_l}-{app}",
                        size_gb=rng.choice([256, 512, 1024]), attached_to=vm_id, tags=dict(tags),
                    )
            if has_db and env in {"PROD", "QA"}:
                add(
                    resource_id=f"db-{app}-{env_l}-01", type="db_system", environment=env,
                    application=app, compartment=f"cmp-{env_l}-{app}",
                    ocpus={"PROD": 4, "QA": 2}[env], storage_gb={"PROD": 1024, "QA": 256}[env],
                    tags=dict(tags),
                )
            if has_fs and env == "PROD":
                add(
                    resource_id=f"fs-{app}-{env_l}-01", type="file_system", environment=env,
                    application=app, compartment=f"cmp-{env_l}-{app}",
                    storage_gb=2000 if app == "gis" else 3500, tags=dict(tags),
                )
            if has_lb and env == "PROD":
                add(
                    resource_id=f"lb-{app}-{env_l}-01", type="load_balancer", environment=env,
                    application=app, compartment=f"cmp-{env_l}-{app}", tags=dict(tags),
                )
            if env == "PROD":
                add(
                    resource_id=f"bkt-{app}-{env_l}-docs", type="bucket", environment=env,
                    application=app, compartment=f"cmp-{env_l}-{app}",
                    storage_gb=rng.choice([150, 400, 900]), tags=dict(tags),
                )

    # Recursos especiales para preguntas interesantes
    add(
        resource_id="vm-datalake-prod-03", type="compute", environment="PROD", application="datalake",
        compartment="cmp-prod-datalake", shape="VM.Standard.E5.Flex", ocpus=8, memory_gb=128,
        state="RUNNING", created_at=_iso(datetime(2026, 11, 10, 15, 30, tzinfo=UTC)),
        tags={"owner_team": None, "cost_center": None, "application": "datalake"},
    )
    add(
        resource_id="bv-datalake-prod-03-boot", type="boot_volume", environment="PROD",
        application="datalake", compartment="cmp-prod-datalake", size_gb=200,
        attached_to="vm-datalake-prod-03",
        created_at=_iso(datetime(2026, 11, 10, 15, 30, tzinfo=UTC)),
        tags={"owner_team": None, "cost_center": None, "application": "datalake"},
    )
    add(
        resource_id="vol-erp-dev-99-clon", type="block_volume", environment="DEV", application="erp",
        compartment="cmp-dev-erp", size_gb=1024, attached_to=None,
        created_at=_iso(datetime(2026, 10, 2, tzinfo=UTC)),
        tags={"owner_team": "equipo-erp", "cost_center": None, "application": "erp"},
    )
    add(
        resource_id="db-erp-prod-01-dr", type="db_system", environment="PROD", application="erp",
        compartment="cmp-prod-erp", region=DR_REGION, ocpus=2, storage_gb=1024,
        tags={"owner_team": "equipo-erp", "cost_center": "CC-140", "application": "erp"},
    )
    add(
        resource_id="nat-shared-prod-01", type="nat_gateway", environment="PROD",
        application="red-compartida", compartment="cmp-prod-network",
        tags={"owner_team": "equipo-infra", "cost_center": "CC-100", "application": "red-compartida"},
    )
    return items


def build_backups(inventory: list[dict], rng: random.Random) -> list[dict]:
    backupable = {"boot_volume", "block_volume", "db_system", "file_system"}
    # Incumplimientos inyectados (id -> escenario)
    scenarios = {
        "vol-facturacion-prod-01-data": "failed",
        "db-portal-clientes-prod-01": "stale",
        "fs-gis-prod-01": "failed",
        "vol-datalake-prod-02-data": "stale",
        "bv-datalake-prod-03-boot": "no_policy",
        "db-erp-qa-01": "stale",
        "vol-erp-dev-99-clon": "no_policy",
        "bv-mesa-ayuda-dev-01-boot": "never",
    }
    out = []
    for r in inventory:
        if r["type"] not in backupable:
            continue
        policy, rpo, retention = BACKUP_POLICY[r["environment"]]
        scen = scenarios.get(r["resource_id"], "ok")
        size = r.get("size_gb") or r.get("storage_gb") or 100
        rec = {
            "resource_id": r["resource_id"],
            "resource_type": r["type"],
            "environment": r["environment"],
            "application": r["application"],
            "policy": policy,
            "rpo_hours": rpo,
            "retention_days": retention,
            "backup_size_gb": round(size * rng.uniform(0.35, 0.8), 1),
        }
        if scen == "ok":
            last = AS_OF - timedelta(hours=rng.randint(2, max(3, rpo - 4)))
            rec.update(last_status="SUCCEEDED", last_attempt_at=_iso(last), last_success_at=_iso(last))
        elif scen == "failed":
            last_ok = AS_OF - timedelta(hours=rpo + rng.randint(20, 40))
            rec.update(
                last_status="FAILED",
                last_attempt_at=_iso(AS_OF - timedelta(hours=rng.randint(2, 6))),
                last_success_at=_iso(last_ok),
                last_error="Timeout al crear snapshot del volumen",
            )
        elif scen == "stale":
            last_ok = AS_OF - timedelta(hours=rpo + rng.randint(30, 90))
            rec.update(last_status="SUCCEEDED", last_attempt_at=_iso(last_ok), last_success_at=_iso(last_ok))
        elif scen == "never":
            rec.update(
                last_status="FAILED",
                last_attempt_at=_iso(AS_OF - timedelta(hours=10)),
                last_success_at=None,
                last_error="Política asignada pero ningún respaldo exitoso",
            )
        elif scen == "no_policy":
            rec.update(policy="none", rpo_hours=None, retention_days=None, backup_size_gb=0.0,
                       last_status="NONE", last_attempt_at=None, last_success_at=None)
        out.append(rec)
    return out


def _daily_cost(r: dict, day: date, rng: random.Random) -> float:
    t = r["type"]
    created = datetime.strptime(r["created_at"], "%Y-%m-%dT%H:%M:%SZ").date()
    if day < created:
        return 0.0
    noise = rng.uniform(0.97, 1.03)
    if t == "compute":
        if r["state"] == "STOPPED":
            return 0.0
        return (r["ocpus"] * RATE_OCPU_HOUR + r["memory_gb"] * RATE_GB_RAM_HOUR) * 24 * noise
    if t in {"boot_volume", "block_volume"}:
        return r["size_gb"] * RATE_BLOCK_GB_MONTH / 30
    if t == "db_system":
        return (r["ocpus"] * RATE_DB_OCPU_HOUR * 24 + r["storage_gb"] * RATE_BLOCK_GB_MONTH / 30) * noise
    if t == "file_system":
        base = r["storage_gb"]
        days = (day - PERIOD_START).days
        if r["resource_id"] == "fs-gis-prod-01":
            spike_start = date(2026, 11, 21)
            if day < spike_start:
                gb = base * (1.002 ** days)
            else:
                gb = base * (1.002 ** (spike_start - PERIOD_START).days) * (1.06 ** ((day - spike_start).days + 1))
        else:
            gb = base * (1.001 ** days)
        return gb * RATE_FS_GB_MONTH / 30
    if t == "bucket":
        return r["storage_gb"] * RATE_OBJ_GB_MONTH / 30
    if t == "load_balancer":
        return RATE_LB_HOUR * 24 * noise
    if t == "nat_gateway":
        return RATE_NAT_DAY * noise
    return 0.0


def build_costs(inventory: list[dict], rng: random.Random) -> dict:
    cols = ["date", "resource_id", "service", "environment", "application", "cost_usd"]
    rows = []
    day = PERIOD_START
    while day <= PERIOD_END:
        for r in inventory:
            c = _daily_cost(r, day, rng)
            if c <= 0:
                continue
            rows.append([day.isoformat(), r["resource_id"], SERVICE_BY_TYPE[r["type"]],
                         r["environment"], r["application"], round(c, 4)])
        day += timedelta(days=1)
    return {"currency": "USD", "columns": cols, "rows": rows}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(Path(__file__).parent / "synthetic"))
    a = ap.parse_args()
    rng = random.Random(a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    inv = build_inventory(rng)
    bks = build_backups(inv, rng)
    costs = build_costs(inv, rng)
    meta = {
        "company": COMPANY,
        "synthetic": True,
        "seed": a.seed,
        "as_of": _iso(AS_OF),
        "as_of_date": AS_OF.date().isoformat(),
        "cost_coverage": {"start": PERIOD_START.isoformat(), "end": PERIOD_END.isoformat()},
        "counts": {"resources": len(inv), "backup_records": len(bks), "cost_rows": len(costs["rows"])},
    }
    (out / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "inventory.json").write_text(json.dumps(inv, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "backups.json").write_text(json.dumps(bks, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "costs.json").write_text(json.dumps(costs, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(meta["counts"]))


if __name__ == "__main__":
    main()
