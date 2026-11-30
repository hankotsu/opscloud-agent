"""Validador JSON Schema mínimo y sin dependencias.

Cubre el subconjunto usado por los contratos de las tools (type, enum, required,
properties, additionalProperties, items, min/maxLength, minimum/maximum,
min/maxItems, pattern, format=date). Se mantiene sin dependencias para que el
paquete de Lambda sea liviano; tests/test_validator.py lo contrasta contra la
librería `jsonschema` para asegurar equivalencia en los casos usados.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

_TYPES = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "null": lambda v: v is None,
}


def _check_format(fmt: str, value: str) -> bool:
    if fmt == "date":
        try:
            date.fromisoformat(value)
            return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value))
        except ValueError:
            return False
    return True


def validate(instance: Any, schema: dict, path: str = "$") -> list[str]:
    """Devuelve la lista de errores (vacía si el documento es válido)."""
    errors: list[str] = []
    t = schema.get("type")
    if t is not None:
        types = t if isinstance(t, list) else [t]
        if not any(_TYPES[x](instance) for x in types):
            return [f"{path}: se esperaba tipo {t}"]
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: valor no permitido; opciones: {schema['enum']}")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: longitud mínima {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: longitud máxima {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: no cumple el patrón {schema['pattern']}")
        if "format" in schema and not _check_format(schema["format"], instance):
            errors.append(f"{path}: formato {schema['format']} inválido")
    if _TYPES["number"](instance):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: mínimo {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: máximo {schema['maximum']}")
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: mínimo {schema['minItems']} elementos")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: máximo {schema['maxItems']} elementos")
        if "items" in schema:
            for i, item in enumerate(instance):
                errors.extend(validate(item, schema["items"], f"{path}[{i}]"))
    if isinstance(instance, dict):
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path}: falta el campo obligatorio '{req}'")
        if schema.get("additionalProperties") is False:
            extra = sorted(set(instance) - set(props))
            if extra:
                errors.append(f"{path}: campos no permitidos {extra}")
        for k, sub in props.items():
            if k in instance:
                errors.extend(validate(instance[k], sub, f"{path}.{k}"))
    return errors
