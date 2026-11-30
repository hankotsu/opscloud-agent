# ADR-005 · Tools sin dependencias externas (validador JSON Schema propio)

- **Estado:** Aceptado
- **Contexto:** `jsonschema` arrastra `rpds-py`, que es binario compilado en Rust. Eso obliga a empaquetar wheels
  `manylinux` por arquitectura y engorda el zip.
- **Decisión:** Usar un validador mínimo (`tools/common/validator.py`) que cubre el subconjunto de JSON Schema usado
  en los contratos. `tests/test_validator.py` lo contrasta caso a caso con `jsonschema` (Draft 2020-12).
- **Consecuencias:** El zip pesa unos 60 KB, sin capas, y el arranque en frío es corto. Además el mismo zip sirve
  para arm64 y x86. Si se usan nuevas palabras clave de JSON Schema, hay que extender el validador y su prueba.
