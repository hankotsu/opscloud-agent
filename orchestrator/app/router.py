"""Router small-first: elige el tier del modelo por complejidad estimada de la consulta.

Heurística explicable (documentada en ADR-004). El escalamiento a `large`
también ocurre si la respuesta del modelo pequeño no pasa la verificación.
"""

from __future__ import annotations

import re

COMPLEX_MARKERS = [
    r"\bpor\s*qu[eé]\b", r"\bcompar", r"\banaliza", r"\bexplica", r"\bcausa", r"\btendencia",
    r"\brecomienda", r"\bplan\b", r"\bprioriza", r"\binvestiga", r"\by\s+luego\b", r"\badem[aá]s\b",
]


def complexity_score(question: str) -> int:
    q = question.lower()
    score = sum(1 for p in COMPLEX_MARKERS if re.search(p, q))
    score += 1 if len(q) > 220 else 0
    score += 1 if q.count("?") > 1 else 0
    return score


def choose_tier(question: str, threshold: int = 2) -> str:
    return "large" if complexity_score(question) >= threshold else "small"
