from orchestrator.app import verifier


def test_extracts_amounts_and_ignores_ids_dates_and_severities():
    nums = [t for t, _ in verifier.extract_numbers(
        "vm-erp-prod-01 costó USD 1,234.56 (12.5 %) el 2026-11-30, ticket TCK-42386341 P2, 30 de noviembre de 2026")]
    assert nums == ["1,234.56", "12.5"]


def test_ambiguous_separators():
    (_, c1), = verifier.extract_numbers("1.234,5")
    (_, c2), = verifier.extract_numbers("1,234")
    assert c1 == {1234.5} and c2 == {1.234, 1234.0}


def test_verify_accepts_rounding_and_rejects_invented():
    tools = [{"ok": True, "data": {"total_usd": 9741.54, "delta_pct": -3.7, "count": 13}}]
    assert verifier.verify("Total USD 9,741.5; bajó 3.7 %; 13 instancias", tools)["verified"]
    bad = verifier.verify("Total USD 9,900 y 14 instancias", tools)
    assert not bad["verified"] and set(bad["unverified"]) == {"9,900", "14"}


def test_numbers_from_question_and_tool_strings_are_valid_sources():
    tools = [{"data": {"summary": "último éxito hace 47.0 h, RPO 24 h"}}]
    assert verifier.verify("Hace 47 h; el RPO es 24 h; revisé los últimos 10 días", tools,
                           "en los últimos 10 días")["verified"]


def test_list_markers_are_ignored():
    assert verifier.verify("1. vm-a-01\n2. vm-b-02", [])["verified"]


def test_markdown_table_row_numbers_are_ignored():
    answer = "| # | Recurso | Horas |\n|---|---|---|\n| 1 | fs-gis-prod-01 | 47.0 |\n| 2 | db-x-01 | 88.0 |"
    assert verifier.verify(answer, [{"h": [47.0, 88.0]}])["verified"]
    assert not verifier.verify("| 1 | fs-gis-prod-01 | 99.0 |", [{"h": 47.0}])["verified"]
