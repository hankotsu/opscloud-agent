"""Empaqueta tools/ + data/synthetic/ en build/lambda_tools.zip con timestamps fijos.

Timestamps y orden fijos → mismo hash si el código no cambia → Terraform no
redespliega las Lambdas innecesariamente.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "lambda_tools.zip"
FIXED = (2026, 1, 1, 0, 0, 0)


def files() -> list[Path]:
    out = [p for p in (ROOT / "tools").rglob("*") if p.is_file() and p.suffix in {".py", ".json"}
           and "__pycache__" not in p.parts]
    out += sorted((ROOT / "data" / "synthetic").glob("*.json"))
    return sorted(out)


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files():
            info = zipfile.ZipInfo(str(f.relative_to(ROOT)), FIXED)
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())
    print(f"{OUT} ({OUT.stat().st_size / 1024:.0f} KB, {len(files())} archivos)")


if __name__ == "__main__":
    main()
