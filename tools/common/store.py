"""Almacenamiento idempotente (DynamoDB en la nube, archivo JSON en local).

Operación central: `put_if_absent(key, item)` → (item_vigente, creado: bool).
En DynamoDB se implementa con un PutItem condicional (attribute_not_exists),
lo que hace que la idempotencia sea atómica aun con invocaciones concurrentes.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path


class LocalStore:
    _lock = threading.Lock()

    def __init__(self, path: str | None = None):
        self.path = Path(path or os.environ.get("OPSCLOUD_LOCAL_STORE", ".local_store.json"))

    def _read(self) -> dict:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8") or "{}")

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def get(self, key: str) -> dict | None:
        with self._lock:
            return self._read().get(key)

    def put_if_absent(self, key: str, item: dict) -> tuple[dict, bool]:
        with self._lock:
            data = self._read()
            if key in data:
                return data[key], False
            data[key] = item
            self._write(data)
            return item, True

    def update(self, key: str, fields: dict) -> dict:
        with self._lock:
            data = self._read()
            data[key] = {**data.get(key, {}), **fields}
            self._write(data)
            return data[key]


class DynamoStore:
    def __init__(self, table_name: str):
        import boto3  # disponible en el runtime de Lambda

        self.table = boto3.resource("dynamodb").Table(table_name)

    def get(self, key: str) -> dict | None:
        res = self.table.get_item(Key={"pk": key}, ConsistentRead=True)
        item = res.get("Item")
        if item:
            item.pop("pk", None)
        return item

    def put_if_absent(self, key: str, item: dict) -> tuple[dict, bool]:
        from botocore.exceptions import ClientError

        try:
            self.table.put_item(Item={"pk": key, **item}, ConditionExpression="attribute_not_exists(pk)")
            return item, True
        except ClientError as e:
            if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
                raise
            return self.get(key) or {}, False

    def update(self, key: str, fields: dict) -> dict:
        names = {f"#f{i}": k for i, k in enumerate(fields)}
        values = {f":v{i}": v for i, v in enumerate(fields.values())}
        expr = "SET " + ", ".join(f"#f{i} = :v{i}" for i in range(len(fields)))
        res = self.table.update_item(
            Key={"pk": key}, UpdateExpression=expr, ExpressionAttributeNames=names,
            ExpressionAttributeValues=values, ReturnValues="ALL_NEW",
        )
        attrs = res.get("Attributes", {})
        attrs.pop("pk", None)
        return attrs


_store = None


def get_store():
    global _store
    if _store is None:
        table = os.environ.get("TICKETS_TABLE")
        _store = DynamoStore(table) if table else LocalStore()
    return _store


def reset_store(store=None) -> None:
    """Para pruebas: inyecta un store o fuerza recrearlo desde variables de entorno."""
    global _store
    _store = store
