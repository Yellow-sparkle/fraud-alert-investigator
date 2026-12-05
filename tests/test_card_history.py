import sys
from pathlib import Path

import pytest

duckdb = pytest.importorskip("duckdb")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from build_database import build  # noqa: E402
from card_history import card_history  # noqa: E402

HEADER = "trans_num,trans_date_trans_time,cc_num,merchant,category,amt,is_fraud,first,lat,long,merch_lat,merch_long\n"
ROWS = """a,2020-01-01 10:00:00,111,fraud_Shop A,home,10.0,0,Ana,40,-90,40,-90
b,2020-01-02 23:00:00,111,fraud_Shop B,home,30.0,0,Ana,40,-90,41,-90
c,2020-01-03 12:00:00,111,fraud_Shop C,travel,100.0,1,Ana,40,-90,42,-90
d,2020-01-04 12:00:00,111,fraud_Shop D,travel,5000.0,1,Ana,40,-90,40,-90
e,2020-01-02 09:00:00,222,fraud_Shop E,home,999.0,0,Ben,30,-80,30,-80
"""


@pytest.fixture
def connection(tmp_path):
    source = tmp_path / "tx.csv"
    source.write_text(HEADER + ROWS)
    database = tmp_path / "tx.duckdb"
    build([source], database)
    with duckdb.connect(str(database), read_only=True) as opened:
        yield opened


def test_label_and_personal_columns_are_not_stored(connection):
    columns = [row[0] for row in connection.execute("DESCRIBE tx").fetchall()]
    assert columns == ["transaction_id", "time", "card_id", "merchant", "category", "amt",
                       "distance_km"]


def test_only_earlier_transactions_of_the_same_card_are_used(connection):
    result = card_history(connection, "c")
    summary = result["earlier_summary"]
    assert summary["earlier_transactions"] == 2
    assert summary["average_amount"] == 20.0
    assert summary["largest_amount"] == 30.0
    assert summary["amount_to_average"] == 5.0
    assert summary["night_share_pct"] == 50.0
    assert summary["count_previous_24h"] == 1
    assert [row["amount"] for row in result["recent_earlier"]] == [10.0, 30.0]
    assert result["under_review"]["merchant"] == "Shop C"


def test_first_transaction_has_no_history(connection):
    result = card_history(connection, "a")
    assert result["earlier_summary"]["earlier_transactions"] == 0
    assert result["earlier_summary"]["average_amount"] is None
    assert result["recent_earlier"] == []


def test_unknown_id_is_rejected(connection):
    with pytest.raises(ValueError):
        card_history(connection, "x' OR '1'='1")


def test_database_cannot_be_changed(connection):
    with pytest.raises(duckdb.Error):
        connection.execute("DELETE FROM tx")
