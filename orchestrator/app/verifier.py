"""Verificación de cifras: toda cifra de la respuesta debe provenir de una tool (o de la pregunta).

Es el guardrail central del proyecto ("cifras verificadas"). Extrae los números
de la respuesta final y comprueba que cada uno aparezca —con tolerancia de
redondeo— en los resultados de las tools o en la pregunta del usuario.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

_MONTHS = r"(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre)"
_STRIP_PATTERNS = [
    r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?Z?)?\b",  # fechas ISO
    r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",  # fechas dd/mm/aaaa
    rf"\b\d{{1,2}}\s+de\s+{_MONTHS}(?:\s+(?:de|del)\s+\d{{4}})?",  # 30 de noviembre de 2026
    rf"\b{_MONTHS}\s+(?:de\s+|del\s+)?\d{{4}}",  # noviembre de 2026
    r"\b\d{1,2}:\d{2}(?::\d{2})?\b",  # horas
    r"(?m)^\s*\d+[.)]\s",  # marcadores de lista numerada
    r"(?m)^\s*\|\s*\d+\s*(?=\|)",  # columna de numeración de filas en tablas markdown (| 1 | ...)
    r"\b[A-Za-z]+[A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)+\b",  # identificadores: vm-erp-prod-01, TCK-1A2B
    r"\bP[1-4]\b",  # severidades
    r"\bRPO\b",
]
_NUM = re.compile(r"(?<![\w.,])[-+]?\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?(?![\w])|(?<![\w.,])[-+]?\d+(?:[.,]\d+)?(?![\w])")


def _candidates(token: str) -> set[float]:
    """Interpreta separadores ambiguos (1,234.5 / 1.234,5 / 1,234) y devuelve valores posibles."""
    t = token.lstrip("+")
    neg = t.startswith("-")
    t = t.lstrip("-")
    vals: set[float] = set()
    if "," in t and "." in t:
        dec = "," if t.rfind(",") > t.rfind(".") else "."
        th = "." if dec == "," else ","
        vals.add(float(t.replace(th, "").replace(dec, ".")))
    elif "," in t or "." in t:
        sep = "," if "," in t else "."
        parts = t.split(sep)
        if len(parts) == 2:
            vals.add(float(parts[0] + "." + parts[1]))  # decimal
        if all(len(p) == 3 for p in parts[1:]):
            vals.add(float("".join(parts)))  # separador de miles
    else:
        vals.add(float(t))
    return {-v if neg else v for v in vals}


def extract_numbers(text: str) -> list[tuple[str, set[float]]]:
    clean = text
    for p in _STRIP_PATTERNS:
        clean = re.sub(p, " ", clean, flags=re.IGNORECASE)
    clean = clean.replace("**", " ")
    return [(m.group(0), _candidates(m.group(0))) for m in _NUM.finditer(clean)]


def _walk(obj: Any) -> Iterable[float]:
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        yield float(obj)
    elif isinstance(obj, str):
        for _, cands in extract_numbers(obj):
            yield from cands
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _walk(v)


def source_numbers(tool_results: list[dict], question: str = "") -> set[float]:
    nums = set(_walk(tool_results))
    for _, cands in extract_numbers(question):
        nums |= cands
    return nums


def _matches(a: float, b: float) -> bool:
    return abs(a - b) <= 0.051 or (abs(b) >= 50 and abs(a - b) / abs(b) <= 0.005) or abs(abs(a) - abs(b)) <= 0.051


def verify(answer: str, tool_results: list[dict], question: str = "") -> dict:
    sources = source_numbers(tool_results, question)
    found = extract_numbers(answer)
    unverified = [tok for tok, cands in found if not any(_matches(c, s) for c in cands for s in sources)]
    return {"verified": not unverified, "numbers_in_answer": len(found), "unverified": unverified}


def contains_number(answer: str, expected: float) -> bool:
    return any(_matches(c, expected) for _, cands in extract_numbers(answer) for c in cands)
