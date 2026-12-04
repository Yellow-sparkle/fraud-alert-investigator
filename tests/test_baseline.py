import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from baseline_profile import load, profile, to_markdown  # noqa: E402


def found(result):
    return {(f["check"], f["column"]): f["count"] for f in result["findings"]}


def test_sample_file_findings():
    result = profile(load(ROOT / "samples" / "orders_sample.csv"))
    assert result["rows"] == 12
    assert found(result) == {
        ("duplicate_rows", None): 1,
        ("duplicate_ids", "order_id"): 1,
        ("inconsistent_spelling", "country"): 2,
        ("mixed_date_formats", "order_date"): 1,
        ("negative_values", "quantity"): 1,
        ("missing_values", "amount"): 1,
        ("non_numeric_values", "amount"): 1,
        ("outliers", "amount"): 1,
        ("constant_column", "currency"): 12,
    }


def test_clean_data_has_no_findings():
    frame = pd.DataFrame({"id": ["1", "2", "3"], "city": ["Oslo", "Rome", "Oslo"]})
    assert profile(frame)["findings"] == []


def test_repeating_foreign_key_is_not_flagged():
    frame = pd.DataFrame({"customer_id": ["1", "1", "2", "2"], "item": ["a", "b", "c", "d"]})
    assert profile(frame)["findings"] == []


def test_cell_content_cannot_break_the_report_table():
    frame = pd.DataFrame({"note": ["a|b\nc", "A|B c"]})
    report = to_markdown(profile(frame), "x.csv")
    rows = [line for line in report.splitlines() if "inconsistent_spelling" in line]
    assert len(rows) == 1
    assert "\\|" in rows[0]


def test_card_numbers_and_zip_codes_are_not_outliers():
    values = ["100", "101", "102", "103", "104", "999999999"]
    frame = pd.DataFrame({"cc_num": values, "zip": values})
    assert profile(frame)["findings"] == []
